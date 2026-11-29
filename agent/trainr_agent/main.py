"""The live patient: a LiveKit agent dispatched into each Session's room (docs/adr/0009).

Per student turn: ElevenLabs realtime speech-to-text → LiveKit's end-of-turn model → controller (TypeSafe Jev
labels, then code decides what may be revealed) → Claude on Bedrock → ElevenLabs text-to-speech, lip-synced by a
Simli avatar when the case names a face. Every turn is posted to the API so the grader knows what was asked and said.

For speed (docs/research/11-voice-latency.md) the reply starts when the student stops speaking, on the words heard so
far, and before the controller's labels for them arrive; it is released only if the final words and labels give the
same plan, so a locked fact still never reaches the reply model early. Some replies open with a cached breath or sigh.
With PATIENT_PREGEN=1 a reply made in advance for exactly the final plan is spoken instead (trainr_agent/pregen.py).
With PATIENT_FILLERS=1 a case's own recorded breaths and words fill the wait instead of the onset clips
(trainr_agent/fillers.py).

Run: python -m livekit.agents start trainr_agent/main.py
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import logging
import os
import re
import time
from collections.abc import AsyncIterable, AsyncIterator, Callable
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
from typesafe_sdk import AsyncTypeSafeClient

from trainr_agent import avatar as figure  # `avatar` in entrypoint is the Simli session
from trainr_agent import controller, fillers, pregen, voice
from trainr_agent.tics import Tics
from trainr_agent.timing import Preflight, first_sound, words

log = logging.getLogger("trainr.agent")
CASES = Path(__file__).resolve().parents[2] / "scenarios" / "cases"
GENERATED = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data" / "app")) / "cases"  # published by the case generator
API = os.environ.get("API_URL", "http://localhost:8000")
TOKEN = os.environ.get("INTERNAL_TOKEN", "")
REPLY_MODEL = os.environ.get("PATIENT_MODEL", "us.anthropic.claude-haiku-5-5")
REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
THINKING = {"type": "disabled"} if "haiku" in REPLY_MODEL else {"type": "between_tools"}  # Sonnet 5.5 rejects "disabled"
TTS_MODEL = "eleven_v4_turbo"  # fastest first audio and takes [sighs]-style tags
DIFFICULTY = os.environ.get("PATIENT_DIFFICULTY", "normal")  # controller.DIFFICULTY when the dispatch names none
assert DIFFICULTY in controller.DIFFICULTY, f"PATIENT_DIFFICULTY must be one of {sorted(controller.DIFFICULTY)}"
DECISIONS_TIMEOUT = 2.5  # past this the patient answers on the previous state rather than keep the student waiting
CUT_IN = 1.0  # a reply talked over within its first second: the patient cut in, so the student is not held to it
TAG = re.compile(r"\[[^\]]*\]\s*")
LEAD_TAG = re.compile(r"\s*(\[[a-z ]+\])")  # a voice tag opening a reply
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
    voice_plan: voice.Plan | None = None  # the findings' voice tags (trainr_agent/voice.py); None keeps today's voice
    sounds: fillers.Fillers | None = None  # a breath or "well..." when a turn is confirmed (fillers.py), set by entrypoint
    replies = 0
    drill: asyncio.Task | None = None  # a Drill's opening line and time limit (entrypoint)

    def __init__(self, case: dict, post, difficulty: str = DIFFICULTY, resume: dict | None = None) -> None:
        self.case, self.post = case, post
        # a Drill starts from its Moment's state, which carries the Interview's difficulty
        self.state = controller.State.from_dict(resume["state"]) if resume else controller.State(difficulty=difficulty)
        self.begun = asyncio.Event()
        self.interrupted = False  # the student talked over the patient's last reply
        self.cut: str | None = None  # what they heard of it, when they cut it off
        self.last_patient = resume["opening"] if resume else ""  # the Decisions prompt quotes it
        # a Drill's opening line is posted with the cue and the facts it carried the first time
        self.committed: tuple[str | None, controller.Guidance, dict] | None = (
            (None, controller.Guidance("", resume["cue"], resume["revealed"]), {}) if resume else None)
        if resume:
            self.replies = resume["replies"]  # keeps the rhythm of the voice tags
        self.words = Preflight()  # the student's words this turn
        self.clips: dict[str, list[rtc.AudioFrame]] = {}  # onset tag → cached frames in the case voice
        self.stopped_at: float | None = None  # when VAD last ended the student's speech
        self.eot: dict = {}  # timings of the last end-of-turn prediction
        self.traces: list[dict] = []  # how the latest replies were started: when, on a guessed plan or not
        # the SDK drops idle connections after 30 s and a reconnect costs a turn (docs/research/11 §11), so keep them
        # 120 s; the "Hello." call at calibration opens the one every turn reuses
        self._decisions = AsyncTypeSafeClient(http_client=httpx2.AsyncClient(
            limits=httpx2.Limits(max_connections=1000, max_keepalive_connections=100, keepalive_expiry=120)))
        self._labels: dict[str, asyncio.Task] = {}
        self._latest: tuple[float, dict] | None = None  # the newest labels to arrive this turn
        self._plans: dict[tuple[str, bool], asyncio.Task] = {}
        self._turn: tuple[str, asyncio.Task] | None = None  # the committed user message's id and its plan
        self._tasks: set[asyncio.Task] = set()
        self._stt_events: asyncio.Queue | None = None
        self._lang = LanguageCode("en")
        self.cue_tags = voice.cue_tags(case)  # Cue id -> the tag opening the reply that carries it (trainr_agent/voice.py)
        self.reply_tag: str | None = None  # the Cue tag of the reply llm_node is generating
        self.reply_cue: str | None = None  # and that Cue's id
        self.send: Callable[[dict], object] | None = None  # a message to the page's figure, set by entrypoint
        self.moments: figure.Moments | None = None  # one-off behaviours on the figure, set with `send` (avatar.py)
        self.faces = bool(case.get("patient_agent", {}).get("avatar_frames"))  # the photo figure: Jev picks reactions
        # Cues whose line the figure acts out as the words start (avatar.py: CUE_MOMENTS): an irritated or angry moment
        self.cue_moments = {c["id"]: figure.CUE_MOMENTS[c["emotion"]] for c in case.get("cues", [])
                            if c.get("emotion") in figure.CUE_MOMENTS}
        history = llm.ChatContext.empty()
        for role, text in (resume or {}).get("history", []):  # a Drill (server/trainr_server/drills.py): the patient
            history.add_message(role=role, content=text)  # as it was at one Moment of an earlier Interview
        super().__init__(instructions=controller.instructions(case, self.state), chat_ctx=history)

    async def _decide(self, key: str, text: str) -> dict:
        t0 = time.perf_counter()
        try:
            questions = controller.questions() | ({"reaction": figure.REACTION} if self.faces else {})
            d = await asyncio.wait_for(self._decisions.system_one(
                model=controller.MODEL, questions=questions, state=controller.situation(self.last_patient, text)),
                timeout=DECISIONS_TIMEOUT)
            labels = {k: round(a.noul, 3) for k, a in d.nouls.items()}
            reaction = figure.probs(d.choices.get("reaction")) if self.faces else None
            if key in self._labels and (self._latest is None or t0 > self._latest[0]):  # this turn's, and newer
                self._latest = (t0, labels)
        except Exception as e:  # a slow or failed call must not stall the conversation, nor hide a direct risk question
            log.warning("jev failed: %r", e)
            labels, reaction = controller.fallback_labels(text), None
        return {"labels": labels, "reaction": reaction, "decisions_ms": round((time.perf_counter() - t0) * 1000)}

    def labels(self, text: str) -> asyncio.Task:
        """Jev labels per wording: a partial transcript with the same words as the final one shares its call."""
        key = words(text)
        if key not in self._labels:
            self._labels[key] = asyncio.create_task(self._decide(key, text))
        return self._labels[key]

    def plan(self, text: str) -> asyncio.Task:
        """The controller step for this transcript, computed once: preemptive and final generations share it."""
        key = (text, self.interrupted, self.cut)
        if key not in self._plans:
            self._plans[key] = asyncio.create_task(self._plan(text, self.labels(text), self.interrupted, self.cut))
        return self._plans[key]

    async def _plan(self, text: str, labels: asyncio.Task, interrupted: bool, cut: str | None):
        got = await labels
        st = copy.deepcopy(self.state)
        return st, controller.step(self.case, st, got["labels"], text, interrupted, cut), got

    def _guess(self, text: str):
        """The plan on the newest labels this turn, to start the reply on while the final ones are on their way."""
        if self._latest is None:
            return None
        st = copy.deepcopy(self.state)
        return st, controller.step(self.case, st, self._latest[1], text, self.interrupted, self.cut)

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
        if self.sounds:  # before anything waits: the sound fills the gap until the reply
            self.sounds.turn_confirmed(self.case, self.state, self.committed, self.labels(text), text)
        plan = self.plan(text)
        self._turn, self.interrupted, self.cut = (new_message.id, plan), False, None
        self._plans.clear()
        self._labels.clear()
        self._latest = None
        # not awaited: the reply awaits the plan itself, so a breath or sigh can open it before the labels are in
        t = asyncio.create_task(self._commit(text, plan, dict(new_message.metrics or {}), time.time()))
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)

    async def _commit(self, text: str, plan: asyncio.Task, m: dict, at: float) -> None:
        st, guidance, got = await plan
        before, self.state, self.committed = self.state.openness, st, (text, guidance, got)
        if self.send and (msg := figure.on_step(self.case, before, st)):
            self.send(msg)  # the face changes with the patient's openness, before the reply's words (avatar.py)
        if self.moments and not self._speaking():  # how the turn landed, before he answers; once he speaks, too late
            self.moments(figure.reaction(got.get("reaction"), got["labels"], st.openness), st.turn, "reaction")
        metrics = {"decisions_ms": got["decisions_ms"], "labels_wait_s": round(time.time() - at, 3), **self.eot,
                   **{k: v for k, v in m.items() if k.endswith("delay")}}
        if self.moments and (shown := self.moments.take(st.turn)):
            metrics["avatar"] = shown  # what the face showed in answer to this turn, for graders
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
            st, guidance, got = await final
            trace["plan"] = time.time()
            self.reply_tag = self.cue_tags.get(guidance.cue)  # read by tts_node at the reply's words (voice.py)
            self.reply_cue = guidance.cue
            prompt = controller.instructions(self.case, st)
            made = (p := getattr(self, "_pregen", None)) and p.match(prompt, guidance.text, chat_ctx, got["labels"], text)
            if made and early:  # made in advance for exactly this plan and history: no need for the one started now
                await early.cancel()
                early = None
            if made:
                trace["guess"] = "pregen"
            elif early and (guess[1].text, controller.instructions(self.case, guess[0])) != (guidance.text, prompt):
                await early.cancel()  # the final words or labels changed the plan: start again on it
                early = None
                trace["guess"] = "redone"
            if guidance.onset and (tag := ONSETS[guidance.onset]) in self.clips:
                yield tag + " "
                yield FlushSentinel()  # its own segment, so the clip plays at once (tts_node)
            async for chunk in _chunks(made.chunks) if made else early or self._reply(chat_ctx, st, guidance, tools,
                                                                                     model_settings):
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
        tics = Tics()  # the model's "honestly" comes out before the voice and the transcript
        async for chunk in Agent.default.llm_node(self, ctx, tools, model_settings):
            content = chunk if isinstance(chunk, str) else (chunk.delta.content if chunk.delta else None)
            if content is None:
                yield chunk
            elif text := tics.feed(content):
                yield text
        if text := tics.end():
            yield text

    def _take_reply_tag(self) -> str | None:
        tag, self.reply_tag = self.reply_tag, None  # taken once, so no later reply reuses it
        cue, self.reply_cue = self.reply_cue, None
        if tag:
            log.info("cue tag %s opens reply %d", tag, self.replies)
        if self.moments and cue:
            if name := self.cue_moments.get(cue):  # an irritated or angry line: the face flares as the words start
                self.moments(name, self.state.turn, f"cue {cue}", "voice_start", gated=False)
            else:  # he looks down, or fights tears, once he has said something hard (avatar.py: after_line)
                self.moments(figure.after_line(self.case, cue), self.state.turn, f"after {cue}", "voice_end", gated=False)
        return tag

    def _speaking(self) -> bool:
        with suppress(Exception):  # no session yet
            return self.session.agent_state == "speaking"
        return False

    def _sound(self, sound: str) -> None:
        """The face that goes with a sound the patient makes, as its voice starts (avatar.py: SOUNDS)."""
        if self.moments:
            self.moments(figure.for_sound(sound), self.state.turn, sound, "voice_start", gated=False)

    async def _tags_to_face(self, text: AsyncIterable[str]) -> AsyncIterator[str]:
        """The words for the TTS, unchanged; a voice tag that opens them shows on the face as the voice starts.
        A tag later in the reply would need word timings to land on time, so it shows nothing yet."""
        head = ""
        async for chunk in text:
            if head is not None:
                head += chunk
                if (m := LEAD_TAG.match(head)) or len(head.strip()) > 24 or "]" in head:
                    head = None
                    if m:
                        self._sound(m.group(1))
            yield chunk

    async def tts_node(self, text, model_settings):
        """An onset clip plays as its own segment; the words that follow get only the voice tags the case's findings
        allow and, on a reply that carries a Cue with an emotion, that emotion's tag (trainr_agent/voice.py)."""
        chunks = aiter(text)
        first = await anext(chunks, None)
        if (clip := self.clips.get((first or "").strip())) is not None:  # the onset segment llm_node opened
            self._sound(first.strip())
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
            shaped = voice.shape_stream(rest(), self.voice_plan, self.replies, cue=self._take_reply_tag)
            if self.moments:
                shaped = self._tags_to_face(shaped)
            if self.sounds:  # after a filler clip, no second sigh and no second "well"
                shaped = self.sounds.after_clip(shaped)
            self.replies += 1
            heard = False
            async for frame in Agent.default.tts_node(self, shaped, model_settings):
                if self.sounds and not heard:
                    heard = True
                    await self.sounds.reply_audio()  # a filler clip is heard to its end first
                yield frame


async def _chunks(chunks: list[str]):
    for c in chunks:
        yield c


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


def difficulty_of(meta: dict) -> str:
    """The difficulty the Student picked (the API sends it with the dispatch); else PATIENT_DIFFICULTY."""
    picked = meta.get("difficulty") or DIFFICULTY
    if picked not in controller.DIFFICULTY:
        log.warning("unknown difficulty %r, playing %s", picked, DIFFICULTY)
        return DIFFICULTY
    return picked


def case_file(case_id: str) -> Path:
    """The repo's case, else a published generated one. The API checked the id when it created the session."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", case_id):
        raise ValueError(f"bad case id {case_id!r}")
    p = CASES / f"{case_id}.yaml"
    return p if p.is_file() else GENERATED / f"{case_id}.yaml"


@server.rtc_session(agent_name=os.environ.get("AGENT_NAME", "trainr-patient"))
async def entrypoint(ctx: JobContext) -> None:
    meta = json.loads(ctx.job.metadata or "{}")
    sid, case = meta["session_id"], yaml.safe_load(case_file(meta["case_id"]).read_text())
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

    resume = meta.get("resume")
    patient = Patient(case, post, difficulty_of(meta), resume)
    log.info("session %s: case %s at %s", sid, meta["case_id"], patient.state.difficulty)
    # None unless PATIENT_FILLERS=1 and the case has clips; the picks share the labels' warm Jev connection
    patient.sounds = sounds = fillers.load(meta["case_id"], client=patient._decisions)
    bedrock = _OneClient(REGION)
    pg = pregen.of(patient, lambda: _llm(bedrock))  # None unless PATIENT_PREGEN=1
    voice_id = case["patient_agent"]["voice_id"]
    patient.voice_plan = voice.plan(case)
    tts = elevenlabs.TTS(voice_id=voice_id, model=TTS_MODEL, api_key=os.environ["ELEVENLABS_API_KEY"],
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
                       # interruption needs 3 transcribed words over 1.5 s: with echo cancellation off, room noise and
                       # breathing cut the patient mid-reply, and adaptive detection falls back to plain VAD on error;
                       # BVC on the agent's input (session.start) filters most of that noise first
                       "endpointing": {"min_delay": 0.7, "max_delay": 3.0},
                       "interruption": {"mode": "adaptive", "min_duration": 1.5, "min_words": 3},
                       "preemptive_generation": {"enabled": True, "max_retries": 5, "max_speech_duration": 30.0}},
        user_away_timeout=None,
    )
    if sounds:
        sounds.attach(session, patient.begun.is_set)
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
        # The cue's line did not come: talked over first, or the model left it out. It is owed, and the record does not
        # count it as said (live runs 2026-11-29: 5 of 31 cues were left out of replies nobody interrupted).
        unsaid = bool(guidance and guidance.cue and not controller.line_spoken(patient.case, guidance.cue, text))
        if unsaid:
            controller.cut_off(patient.state, guidance.cue)
        if item.interrupted and text:
            patient.cut = text  # the next reply must not lean on the words they did not hear
        if start and last_user_stop[0]:
            m["response_delay_s"] = round(start - last_user_stop[0], 3)  # to the first sound
            if said:
                m["content_delay_s"] = round(said - last_user_stop[0], 3)  # to the first word
            # the reply that played: when it started, got its plan and its first token, after the student stopped
            if tr := next((t for t in reversed(patient.traces) if t["at"] < start), None):
                m["reply"] = {"guess": tr["guess"], **{f"{k}_s": round(tr[k] - last_user_stop[0], 3)
                                                       for k in ("at", "plan", "token") if k in tr}}
        patient.last_patient = text
        m["pregen"] = (pg.outcome or "miss") if pg else "off"
        if patient.moments and (shown := patient.moments.take(patient.state.turn)):
            m["avatar"] = shown  # what the face showed with this reply, for graders
        # a reply cut off during its onset clip said nothing: kept for the record, but not as an Utterance
        post("turns", {"speaker": "patient", "text": text, "played_text": text, "t_start": start if said else None,
                       "t_end": stop, "interrupted": bool(item.interrupted),
                       "cues": [guidance.cue] if guidance and guidance.cue and not unsaid else [],
                       "revealed": guidance.revealed if guidance else [], "metrics": m})
        if pg:  # candidates for the next turn, made on this state and history
            pg.outcome = None
            pg.after_reply(patient.state, patient.chat_ctx, interrupted=bool(item.interrupted))

    @ctx.room.on("data_received")
    def _data(pkt: rtc.DataPacket) -> None:
        if pkt.topic != "trainr":
            return
        if pkt.data.decode() == "begin" and not patient.begun.is_set():
            patient.begun.set()
            if msg := figure.at_start(case, patient.state):
                _to_figure(msg)  # an easy or hard start shows from the first moment
            post("agent", {"begin_received": time.time()}, method="PUT")

    async def _close() -> None:
        post("agent", {"state": patient.state.to_dict()}, method="PUT")
        if pending:
            await asyncio.wait(pending, timeout=5)
        await http.close()
        await bedrock.aclose()
        await patient._decisions.aclose()

    ctx.add_shutdown_callback(_close)
    await ctx.connect()

    def _to_figure(msg: dict) -> None:  # topic trainr.avatar: read by the page's photo figure, nothing else
        task = asyncio.create_task(ctx.room.local_participant.publish_data(json.dumps(msg), reliable=True, topic=figure.TOPIC))
        patient._tasks.add(task)
        task.add_done_callback(patient._tasks.discard)

    patient.send = _to_figure
    if patient.faces:
        patient.moments = figure.Moments(_to_figure, time.monotonic)
    if sounds:
        await sounds.start(ctx.room)
    tts.prewarm()
    warm = [asyncio.create_task(_warm_voice(http, voice_id)), patient.labels("Hello."), asyncio.create_task(_warm_llm(bedrock))]
    # with fillers the case's clips fill the gap, so no onset clip is made: a reply never opens with a second sound
    clips = asyncio.create_task(_clips(tts) if not sounds else asyncio.sleep(0, {}))
    face = os.environ.get("SIMLI_FACE_ID") or case["patient_agent"].get("avatar_face_id")
    if os.environ.get("SIMLI_API_KEY") and face:
        try:
            avatar = simli.AvatarSession(simli_config=simli.SimliConfig(
                api_key=os.environ["SIMLI_API_KEY"], face_id=face, max_session_length=1800, max_idle_time=600))
            await avatar.start(session, room=ctx.room)
        except Exception as e:  # the page shows a portrait when no video arrives
            log.warning("avatar failed, continuing with voice only: %r", e)
    # the student's mic arrives raw (docs/adr/0007): BVC cleans only what the agent hears, so the local recording
    # stays raw, and also removes voices other than the nearest one (a TV, people in the corridor)
    await session.start(agent=patient, room=ctx.room, room_options=room_io.RoomOptions(
        audio_input=room_io.AudioInputOptions(noise_cancellation=noise_cancellation.BVC())))
    if resume:
        async def _drill() -> None:
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(patient.begun.wait(), 60)  # "begin": the page can play the patient
                # said in full: speech before its end would step the state, or count as talking over a known line;
                # in the Cue's tone, as llm_node would have opened it
                patient.reply_tag = patient.cue_tags.get(resume["cue"])
                await session.say(resume["opening"], allow_interruptions=False)
                await asyncio.sleep(resume["max_seconds"] + 30)  # the page ends a Drill; this ends a forgotten one
            await ctx.delete_room()
            ctx.shutdown(reason="drill over")

        patient.drill = asyncio.create_task(_drill())  # a task: a running entrypoint would delay shutdown by 15 s

    def _played(e) -> None:
        starts.append(e.created_at)
        del starts[:-20]

    session.output.audio.on("playback_started", _played)
    patient.clips = await clips
    await asyncio.gather(*warm, return_exceptions=True)
