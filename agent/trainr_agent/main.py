"""The live patient: a LiveKit agent dispatched into each Session's room (docs/adr/0009).

Per student turn: ElevenLabs realtime speech-to-text → LiveKit's end-of-turn model → controller (OpenAI Decisions
labels, then code decides what may be revealed) → Claude on Bedrock → ElevenLabs text-to-speech, lip-synced by a
Simli avatar when the case names a face. Every turn is posted to the API so the grader knows what was asked and said.

For speed (docs/research/11-voice-latency.md) the reply starts when the student stops speaking, on the words heard so
far, and before the controller's labels for them arrive; it is released only if the final words and labels give the
same plan, so a locked fact still never reaches the reply model early. Some replies open with a cached breath or sigh.

Run: python -m livekit.agents start trainr_agent/main.py
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import os
import re
import time
from contextlib import suppress
from dataclasses import replace
from pathlib import Path

import aiohttp
import httpx2
import numpy as np
import yaml
from aiobotocore.config import AioConfig
from aiobotocore.session import AioSession
from livekit import rtc
from livekit.agents import (Agent, AgentServer, AgentSession, FlushSentinel, JobContext, JobProcess, LanguageCode,
                            StopResponse, inference, llm, room_io, stt)
from livekit.agents.voice.generation import update_instructions
from livekit.plugins import aws, elevenlabs, noise_cancellation, silero, simli
from openai import AsyncOpenAI, DefaultAsyncHttpx2Client

from trainr_agent import controller
from trainr_agent.timing import Preflight, first_sound, words

log = logging.getLogger("trainr.agent")
CASES = Path(__file__).resolve().parents[2] / "scenarios" / "cases"
API = os.environ.get("API_URL", "http://localhost:8000")
TOKEN = os.environ.get("INTERNAL_TOKEN", "")
REPLY_MODEL = os.environ.get("PATIENT_MODEL", "us.anthropic.claude-haiku-5-5")
REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
THINKING = {"type": "disabled"} if "haiku" in REPLY_MODEL else {"type": "between_tools"}  # Sonnet 5.5 rejects "disabled"
TTS_MODEL = "eleven_v4_turbo"  # fastest first audio and takes [sighs]-style tags
DECISIONS_TIMEOUT = 2.5  # past this the patient answers on the previous state rather than keep the student waiting
# The student's microphone arrives raw (docs/adr/0007), so room noise reached the VAD and cut the patient off. The
# agent now hears it through noise cancellation (only the agent: the local recording stays raw), and LiveKit's
# adaptive model tells talking over the patient from noise. On its first error (a 429 once the self-hosted 40k
# requests a month are spent, or any failed call) LiveKit drops to plain VAD for the rest of the Interview; the
# patient then stops only for 0.8 s of speech the STT turns into two words. That gate is not the default because
# Scribe's first partial comes about 1 s after speech starts: in the noise probe a real cut-in stopped the patient
# after 0.5-0.6 s with the adaptive model and 1.6-1.9 s with the gate.
INTERRUPTION = {"mode": "adaptive"}
VAD_FALLBACK_GATE = {"min_duration": 0.8, "min_words": 2}


class _OnVadFallback(logging.Filter):
    """Calls back when LiveKit logs that adaptive interruption fell back to VAD: 1.9 emits no event for it. The
    message is logged at INFO, the worker's default level for `start`."""

    def __init__(self, callback) -> None:
        super().__init__()
        self.callback = callback

    def filter(self, record: logging.LogRecord) -> bool:
        if record.getMessage().startswith("adaptive interruption disabled"):
            self.callback(getattr(record, "error", None))
        return True


CUT_IN = 1.0  # a reply talked over within its first second: the patient cut in, so the student is not held to it
TAG = re.compile(r"\[[^\]]*\]\s*")
ONSETS = {"inhale": "[inhales]", "sigh": "[sighs]"}  # controller onset → the tag the transcript shows for the clip
KEYTERMS = ["anhedonia", "antidepressant", "sertraline", "citalopram", "fluoxetine", "suicidal", "self-harm",
            "Samaritans", "redundancy", "insomnia", "CBT", "GP"]
_STOPPED, _END = object(), object()


def setup(proc: JobProcess) -> None:
    # the least LiveKit's end-of-turn model accepts; the model, not the silence, decides when the turn ends
    proc.userdata["vad"] = silero.VAD.load(min_silence_duration=0.25)


server = AgentServer(setup_fnc=setup, num_idle_processes=1)  # each warm process holds ~0.5 GB of models


class _OneClient(AioSession):
    """aws.LLM opens a new bedrock-runtime client for every reply (plugin 1.9, llm.py:340), so every reply paid a new
    TCP and TLS handshake (≈0.33 s from Germany). This session hands it one client for the whole Interview."""

    def __init__(self, region: str) -> None:
        super().__init__()
        self.set_config_variable("region", region)
        self._ctx = self._client = None
        self._lock = asyncio.Lock()

    def create_client(self, *args, **kwargs):
        return _Borrowed(self, args, kwargs)

    async def aclose(self) -> None:
        if self._ctx is not None:
            await self._ctx.__aexit__(None, None, None)
            self._ctx = self._client = None


class _Borrowed:
    def __init__(self, owner: _OneClient, args: tuple, kwargs: dict) -> None:
        self.owner, self.args, self.kwargs = owner, args, kwargs

    async def __aenter__(self):
        o = self.owner
        async with o._lock:
            if o._client is None:
                keep = AioConfig(connector_args={"keepalive_timeout": 120})  # aiobotocore's default drops it after 12 s
                cfg = self.kwargs.get("config")
                o._ctx = AioSession.create_client(o, *self.args, **{**self.kwargs, "config": keep.merge(cfg) if cfg else keep})
                o._client = await o._ctx.__aenter__()
        return o._client

    async def __aexit__(self, *exc) -> None:
        return None


class _Ahead:
    """Runs a reply ahead into a buffer, so it can be released once the plan it was started on is confirmed."""

    def __init__(self, gen) -> None:
        self._q: asyncio.Queue = asyncio.Queue()
        self._task = asyncio.create_task(self._pump(gen))

    async def _pump(self, gen) -> None:
        try:
            async for x in gen:
                self._q.put_nowait(x)
        finally:
            self._q.put_nowait(_END)

    async def __aiter__(self):
        while (x := await self._q.get()) is not _END:
            yield x
        await self._task  # surfaces the reply's error

    async def cancel(self) -> None:
        self._task.cancel()
        with suppress(Exception, asyncio.CancelledError):
            await self._task


class Patient(Agent):
    def __init__(self, case: dict, post) -> None:
        self.case, self.post = case, post
        self.state = controller.State()
        self.begun = asyncio.Event()
        self.interrupted = False  # the student talked over the patient's last reply
        self.last_patient = ""
        self.committed: tuple[str, controller.Guidance, dict] | None = None
        self.words = Preflight()  # the student's words this turn
        self.clips: dict[str, list[rtc.AudioFrame]] = {}  # onset tag → cached frames in the case voice
        self.stopped_at: float | None = None  # when VAD last ended the student's speech
        self.eot: dict = {}  # timings of the last end-of-turn prediction
        self.traces: list[dict] = []  # how the latest replies were started: when, on a guessed plan or not
        # openai drops idle connections after 5 s, so most turns reconnected (docs/research/11 §11); the "Hello." call at
        # calibration now opens the one every turn reuses
        self._decisions = AsyncOpenAI(http_client=DefaultAsyncHttpx2Client(
            limits=httpx2.Limits(max_connections=1000, max_keepalive_connections=100, keepalive_expiry=120)))
        self._labels: dict[str, asyncio.Task] = {}
        self._latest: tuple[float, dict] | None = None  # the newest labels to arrive this turn
        self._plans: dict[tuple[str, bool], asyncio.Task] = {}
        self._turn: tuple[str, asyncio.Task] | None = None  # the committed user message's id and its plan
        self._tasks: set[asyncio.Task] = set()
        self._stt_events: asyncio.Queue | None = None
        self._lang = LanguageCode("en")
        super().__init__(instructions=controller.instructions(case, self.state))

    async def _decide(self, key: str, text: str) -> dict:
        t0 = time.perf_counter()
        try:
            d = await asyncio.wait_for(self._decisions.decisions.create(
                model="gpt-6-luna", questions=controller.questions(),
                input=f'Psychiatric consultation. The patient last said: "{self.last_patient}"\nThe student now says: "{text}"'),
                timeout=DECISIONS_TIMEOUT)
            labels = {a.name: round(a.probability, 3) for a in d.answers if a.type == "predicate"}
            if key in self._labels and (self._latest is None or t0 > self._latest[0]):  # this turn's, and newer
                self._latest = (t0, labels)
        except Exception as e:  # a slow or failed call must not stall the conversation, nor hide a direct risk question
            log.warning("decisions failed: %r", e)
            labels = controller.fallback_labels(text)
        return {"labels": labels, "decisions_ms": round((time.perf_counter() - t0) * 1000)}

    def labels(self, text: str) -> asyncio.Task:
        """Decisions labels per wording: a partial transcript with the same words as the final one shares its call."""
        key = words(text)
        if key not in self._labels:
            self._labels[key] = asyncio.create_task(self._decide(key, text))
        return self._labels[key]

    def plan(self, text: str) -> asyncio.Task:
        """The controller step for this transcript, computed once: preemptive and final generations share it."""
        key = (text, self.interrupted)
        if key not in self._plans:
            self._plans[key] = asyncio.create_task(self._plan(text, self.labels(text), self.interrupted))
        return self._plans[key]

    async def _plan(self, text: str, labels: asyncio.Task, interrupted: bool):
        got = await labels
        st = copy.deepcopy(self.state)
        return st, controller.step(self.case, st, got["labels"], text, interrupted), got

    def _guess(self, text: str):
        """The plan on the newest labels this turn, to start the reply on while the final ones are on their way."""
        if self._latest is None:
            return None
        st = copy.deepcopy(self.state)
        return st, controller.step(self.case, st, self._latest[1], text, self.interrupted)

    def speech_ended(self) -> None:
        self.stopped_at = time.time()
        if self._stt_events is not None:
            self._stt_events.put_nowait(_STOPPED)
        if self.begun.is_set() and (text := self.words.so_far()):
            self.labels(text)  # the last words have no label yet when the final comes too soon after them

    async def on_user_turn_completed(self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage) -> None:
        self.words.reset()
        if not self.begun.is_set():
            raise StopResponse()  # calibration is still running: the interview has not begun
        text = new_message.text_content or ""
        plan = self.plan(text)
        self._turn, self.interrupted = (new_message.id, plan), False
        self._plans.clear()
        self._labels.clear()
        self._latest = None
        # not awaited: the reply awaits the plan itself, so a breath or sigh can open it before the labels are in
        t = asyncio.create_task(self._commit(text, plan, dict(new_message.metrics or {}), time.time()))
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)

    async def _commit(self, text: str, plan: asyncio.Task, m: dict, at: float) -> None:
        st, guidance, got = await plan
        self.state, self.committed = st, (text, guidance, got)
        metrics = {"decisions_ms": got["decisions_ms"], "labels_wait_s": round(time.time() - at, 3), **self.eot,
                   **{k: v for k, v in m.items() if k.endswith("delay")}}
        if self.stopped_at and m.get("stopped_speaking_at"):
            metrics["vad_end_delay"] = round(self.stopped_at - m["stopped_speaking_at"], 3)
        self.post("turns", {"speaker": "student", "text": text, "t_start": m.get("started_speaking_at"),
                            "t_end": m.get("stopped_speaking_at"), "labels": got["labels"], "metrics": metrics})
        self.post("agent", {"state": self.state.to_dict()}, method="PUT")

    async def stt_node(self, audio, model_settings):
        """ElevenLabs' events, plus a preflight transcript of the words so far once the student stops speaking, so
        LiveKit starts the reply then rather than when the final transcript comes (docs/research/11 §2 B)."""
        events: asyncio.Queue = asyncio.Queue()
        self._stt_events = events

        async def pump() -> None:
            try:
                async for ev in Agent.default.stt_node(self, audio, model_settings):
                    events.put_nowait(ev)
            finally:
                events.put_nowait(None)

        task = asyncio.create_task(pump())
        try:
            while (ev := await events.get()) is not None:
                if ev is _STOPPED:
                    offer = self.words.stop()
                elif ev.type == stt.SpeechEventType.INTERIM_TRANSCRIPT and ev.alternatives:
                    yield ev
                    self._lang = ev.alternatives[0].language
                    offer = self.words.on_interim(ev.alternatives[0].text)
                else:
                    if ev.type == stt.SpeechEventType.FINAL_TRANSCRIPT and ev.alternatives:
                        alt = ev.alternatives[0]
                        if (said := self.words.on_final(alt.text)) != alt.text:
                            ev = replace(ev, alternatives=[replace(alt, text=said), *ev.alternatives[1:]])
                    yield ev
                    continue
                if offer and self.begun.is_set():
                    yield stt.SpeechEvent(type=stt.SpeechEventType.PREFLIGHT_TRANSCRIPT,
                                          alternatives=[stt.SpeechData(language=self._lang, text=offer)])
            await task
        finally:
            task.cancel()

    async def llm_node(self, chat_ctx: llm.ChatContext, tools, model_settings):
        user = next((i for i in reversed(chat_ctx.items) if getattr(i, "role", None) == "user"), None)
        text = (user.text_content or "") if user else ""
        # the committed turn keeps the plan it was committed with; a preemptive one plans its own words
        final = self._turn[1] if user and self._turn and self._turn[0] == user.id else self.plan(text)
        guess = None if final.done() else self._guess(text)
        early = _Ahead(self._reply(chat_ctx, *guess, tools, model_settings)) if guess else None
        trace = {"at": time.time(), "guess": "kept" if guess else "none"}  # how this reply was started (step 0)
        self.traces = [*self.traces[-9:], trace]
        try:
            st, guidance, _ = await final
            trace["plan"] = time.time()
            if early and (guess[1].text, controller.instructions(self.case, guess[0])) != (
                    guidance.text, controller.instructions(self.case, st)):
                await early.cancel()  # the final words or labels changed the plan: start again on it
                early = None
                trace["guess"] = "redone"
            if guidance.onset and (tag := ONSETS[guidance.onset]) in self.clips:
                yield tag + " "
                yield FlushSentinel()  # its own segment, so the clip plays at once (tts_node)
            async for chunk in early or self._reply(chat_ctx, st, guidance, tools, model_settings):
                trace.setdefault("token", time.time())
                yield chunk
        finally:
            if early:
                await early.cancel()

    async def _reply(self, chat_ctx: llm.ChatContext, st: controller.State, guidance: controller.Guidance, tools,
                     model_settings):
        ctx = chat_ctx.copy()
        update_instructions(ctx, instructions=controller.instructions(self.case, st), add_if_missing=True)
        ctx.add_message(role="system", content=guidance.text)  # sent as the last turn, ending with the hard facts
        async for chunk in Agent.default.llm_node(self, ctx, tools, model_settings):
            yield chunk

    async def tts_node(self, text, model_settings):
        chunks = aiter(text)
        first = await anext(chunks, None)
        if (clip := self.clips.get((first or "").strip())) is not None:  # the onset segment llm_node opened
            for frame in clip:
                yield frame
            first = await anext(chunks, None)
            while first is not None and not first.strip():
                first = await anext(chunks, None)
            if first is None:
                return

        async def rest():
            yield first
            async for c in chunks:
                yield c

        if first is not None:
            async for frame in Agent.default.tts_node(self, rest(), model_settings):
                yield frame


def _llm(session: AioSession) -> aws.LLM:
    return aws.LLM(model=REPLY_MODEL, max_output_tokens=300, cache_system=True, session=session,
                   additional_request_fields={"thinking": THINKING})


async def _warm_llm(session: AioSession) -> None:
    """Open the Bedrock connection during calibration, so the first reply does not pay for it."""
    try:
        async with session.create_client("bedrock-runtime") as c:
            await c.converse(modelId=REPLY_MODEL, messages=[{"role": "user", "content": [{"text": "Hi"}]}],
                             inferenceConfig={"maxTokens": 1}, additionalModelRequestFields={"thinking": THINKING})
    except Exception as e:
        log.warning("Bedrock warm-up failed: %r", e)


async def _warm_voice(http: aiohttp.ClientSession, voice_id: str) -> None:
    """ElevenLabs answers a cold voice/model pair ~10 s late once; spend that during calibration."""
    try:
        async with http.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/stream?output_format=mp3_22050_32",
                             headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                             json={"text": "Okay.", "model_id": TTS_MODEL}) as r:
            await r.read()
    except Exception as e:
        log.warning("voice warm-up failed: %r", e)


async def _clips(tts: elevenlabs.TTS) -> dict[str, list[rtc.AudioFrame]]:
    """A breath and a sigh in the case voice, rendered once: an onset clip then plays with no synthesis delay."""
    out = {}
    for tag in ONSETS.values():
        try:
            frames = [ev.frame async for ev in tts.synthesize(f"{tag} ...")]  # a tag alone is rejected as empty text
            rate = frames[0].sample_rate
            x = first_sound(np.concatenate([np.frombuffer(f.data, dtype=np.int16) for f in frames]), rate)
            n = rate // 50  # 20 ms frames
            out[tag] = [rtc.AudioFrame(x[i:i + n].tobytes(), rate, 1, len(x[i:i + n])) for i in range(0, len(x), n)]
        except Exception as e:  # without the clip the reply simply starts with words
            log.warning("onset clip %s failed: %r", tag, e)
    return out


@server.rtc_session(agent_name=os.environ.get("AGENT_NAME", "trainr-patient"))
async def entrypoint(ctx: JobContext) -> None:
    meta = json.loads(ctx.job.metadata or "{}")
    sid, case = meta["session_id"], yaml.safe_load((CASES / f"{meta['case_id']}.yaml").read_text())
    http = aiohttp.ClientSession(headers={"X-Internal-Token": TOKEN})
    pending: set[asyncio.Task] = set()

    async def _send(path: str, body: dict, method: str) -> None:
        try:
            async with http.request(method, f"{API}/api/internal/sessions/{sid}/{path}", json=body) as r:
                if r.status >= 300:
                    log.warning("API %s %s: %s %s", method, path, r.status, await r.text())
        except Exception as e:
            log.warning("API %s %s failed: %r", method, path, e)

    def post(path: str, body: dict, method: str = "POST") -> None:
        t = asyncio.create_task(_send(path, body, method))
        pending.add(t)
        t.add_done_callback(pending.discard)

    patient = Patient(case, post)
    voice = case["patient_agent"]["voice_id"]
    bedrock = _OneClient(REGION)
    tts = elevenlabs.TTS(voice_id=voice, model=TTS_MODEL, api_key=os.environ["ELEVENLABS_API_KEY"],
                         encoding="pcm_24000")  # MP3 decoding put ~60 ms before the first audible sound
    session = AgentSession(
        # ElevenLabs commits on its own short silence, so the final no longer waits for LiveKit's flush
        stt=elevenlabs.STT(model="scribe_v2_realtime", api_key=os.environ["ELEVENLABS_API_KEY"], language_code="en",
                           tag_audio_events=False, keyterms=KEYTERMS, commit_strategy="vad",
                           server_vad={"vad_silence_threshold_secs": 0.25}),
        llm=_llm(bedrock), tts=tts, vad=ctx.proc.userdata["vad"],
        # v1 runs on LiveKit's servers: the local model is ~6x slower inside Docker on a Mac, so never fall back to it
        # min_delay outlasts the pause between two sentences of one turn (0.46-0.56 s in the smoke test's voice): the
        # final now comes ~0.55 s after speech, so a shorter floor ended turns mid-way at the first full stop
        turn_handling={"turn_detection": inference.TurnDetector(version="v1", local_fallback=False),
                       "endpointing": {"min_delay": 0.7, "max_delay": 3.0}, "interruption": INTERRUPTION,
                       "preemptive_generation": {"enabled": True, "max_retries": 5, "max_speech_duration": 30.0}},
        user_away_timeout=None,
    )
    last_user_stop: list[float | None] = [None]
    early = {"words": 0, "at": 0.0}
    starts: list[float] = []  # playback starts: the second one in a reply is where an onset clip gives way to words

    @session.on("user_input_transcribed")
    def _partial(ev) -> None:
        # label the words so far while the student is still talking, so the labels are ready when they stop
        text = patient.words.so_far()
        n = len(text.split())
        if ev.is_final:
            early.update(words=0, at=0.0)
        elif patient.begun.is_set() and n >= 3 and (n - early["words"] >= 2 or time.time() - early["at"] > 0.4):
            early.update(words=n, at=time.time())
            patient.labels(text)

    @session.on("user_state_changed")
    def _user(ev) -> None:
        if ev.new_state == "speaking":
            patient.words.started()
        elif ev.old_state == "speaking":
            patient.speech_ended()

    @session.on("metrics_collected")
    def _metrics(ev) -> None:
        if getattr(ev.metrics, "type", None) == "eot_inference_metrics":
            patient.eot = {"eot_detection_delay": round(ev.metrics.detection_delay, 3),
                           "eot_prediction_s": round(ev.metrics.prediction_duration, 3)}

    @session.on("conversation_item_added")
    def _item(ev) -> None:
        item = ev.item
        if getattr(item, "role", None) == "user":
            last_user_stop[0] = (item.metrics or {}).get("stopped_speaking_at")
        if getattr(item, "role", None) != "assistant":
            return
        raw = (item.text_content or "").lstrip()
        text = TAG.sub("", raw).strip()
        m = dict(item.metrics or {})
        start, stop = m.get("started_speaking_at"), m.get("stopped_speaking_at")
        said = start  # when the patient's words began
        onset = next((k for k, tag in ONSETS.items() if raw.startswith(tag)), None) if start else None
        second = next((t for t in starts if start + 0.05 < t <= (stop or start)), None) if onset else None
        if onset and (second or not text):  # our clip opened the reply as its own segment, then came the words
            said = second if text else None
            m.update(onset=onset, content_s=round(said - start, 3) if said else None)
        guidance = patient.committed[1] if patient.committed else None
        if item.interrupted and said and stop and stop - said >= CUT_IN:
            patient.interrupted = True
        if start and last_user_stop[0]:
            m["response_delay_s"] = round(start - last_user_stop[0], 3)  # to the first sound
            if said:
                m["content_delay_s"] = round(said - last_user_stop[0], 3)  # to the first word
            # the reply that played: when it started, got its plan and its first token, after the student stopped
            if tr := next((t for t in reversed(patient.traces) if t["at"] < start), None):
                m["reply"] = {"guess": tr["guess"], **{f"{k}_s": round(tr[k] - last_user_stop[0], 3)
                                                       for k in ("at", "plan", "token") if k in tr}}
        patient.last_patient = text
        # a reply cut off during its onset clip said nothing: kept for the record, but not as an Utterance
        post("turns", {"speaker": "patient", "text": text, "played_text": text, "t_start": start if said else None,
                       "t_end": stop, "interrupted": bool(item.interrupted),
                       "cues": [guidance.cue] if guidance and guidance.cue else [],
                       "revealed": guidance.revealed if guidance else [], "metrics": m})

    @ctx.room.on("data_received")
    def _data(pkt: rtc.DataPacket) -> None:
        if pkt.topic != "trainr":
            return
        if pkt.data.decode() == "begin" and not patient.begun.is_set():
            patient.begun.set()
            post("agent", {"begin_received": time.time()}, method="PUT")

    async def _close() -> None:
        post("agent", {"state": patient.state.to_dict()}, method="PUT")
        if pending:
            await asyncio.wait(pending, timeout=5)
        await http.close()
        await bedrock.aclose()
        await patient._decisions.close()

    def _vad_fallback(error) -> None:
        # session.options.interruption is read on every overlap, so the gate takes effect at once
        session.options.interruption.update(VAD_FALLBACK_GATE)
        log.warning("adaptive interruption lost (%s): interruptions now need %s", error, VAD_FALLBACK_GATE)
        post("agent", {"interruption_fallback": {"at": time.time(), "error": str(error)}}, method="PUT")

    fallback = _OnVadFallback(_vad_fallback)
    logging.getLogger("livekit.agents").addFilter(fallback)

    async def _unhook() -> None:
        logging.getLogger("livekit.agents").removeFilter(fallback)

    ctx.add_shutdown_callback(_close)
    ctx.add_shutdown_callback(_unhook)
    await ctx.connect()
    tts.prewarm()
    warm = [asyncio.create_task(_warm_voice(http, voice)), patient.labels("Hello."), asyncio.create_task(_warm_llm(bedrock))]
    clips = asyncio.create_task(_clips(tts))
    face = os.environ.get("SIMLI_FACE_ID") or case["patient_agent"].get("avatar_face_id")
    if os.environ.get("SIMLI_API_KEY") and face:
        try:
            avatar = simli.AvatarSession(simli_config=simli.SimliConfig(
                api_key=os.environ["SIMLI_API_KEY"], face_id=face, max_session_length=1800, max_idle_time=600))
            await avatar.start(session, room=ctx.room)
        except Exception as e:  # the page shows a portrait when no video arrives
            log.warning("avatar failed, continuing with voice only: %r", e)
    # BVC also removes voices other than the nearest one (a TV, people in the corridor)
    await session.start(agent=patient, room=ctx.room, room_options=room_io.RoomOptions(
        audio_input=room_io.AudioInputOptions(noise_cancellation=noise_cancellation.BVC())))

    def _played(e) -> None:
        starts.append(e.created_at)
        del starts[:-20]

    session.output.audio.on("playback_started", _played)
    patient.clips = await clips
    await asyncio.gather(*warm, return_exceptions=True)
