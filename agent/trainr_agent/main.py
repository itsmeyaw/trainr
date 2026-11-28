"""The live patient: a LiveKit agent dispatched into each Session's room (docs/adr/0009).

Per student turn: ElevenLabs realtime speech-to-text → LiveKit's end-of-turn model → controller (OpenAI Decisions
labels, then code decides what may be revealed) → Claude on Bedrock → ElevenLabs text-to-speech, lip-synced by a
Simli avatar when the case names a face. Every turn is posted to the API so the grader knows what was asked and said.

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
from pathlib import Path

import aiohttp
import yaml
from aiobotocore.config import AioConfig
from aiobotocore.session import AioSession
from livekit import rtc
from livekit.agents import Agent, AgentServer, AgentSession, JobContext, JobProcess, StopResponse, inference, llm, stt
from livekit.agents.voice.generation import update_instructions
from livekit.plugins import aws, elevenlabs, silero, simli
from openai import AsyncOpenAI

from trainr_agent import controller, pregen

log = logging.getLogger("trainr.agent")
CASES = Path(__file__).resolve().parents[2] / "scenarios" / "cases"
API = os.environ.get("API_URL", "http://localhost:8000")
TOKEN = os.environ.get("INTERNAL_TOKEN", "")
REPLY_MODEL = os.environ.get("PATIENT_MODEL", "us.anthropic.claude-haiku-5-5")
TTS_MODEL = "eleven_v4_turbo"  # fastest first audio and takes [sighs]-style tags
DECISIONS_TIMEOUT = 0.7  # past this the patient answers on the previous state rather than keep the student waiting
TAG = re.compile(r"\[[^\]]*\]\s*")
KEYTERMS = ["anhedonia", "antidepressant", "sertraline", "citalopram", "fluoxetine", "suicidal", "self-harm",
            "Samaritans", "redundancy", "insomnia", "CBT", "GP"]


def setup(proc: JobProcess) -> None:
    proc.userdata["vad"] = silero.VAD.load(min_silence_duration=0.25)  # the end-of-turn model guards against cutting in


server = AgentServer(setup_fnc=setup, num_idle_processes=1)  # each warm process holds ~0.5 GB of models


class Patient(Agent):
    def __init__(self, case: dict, post) -> None:
        self.case, self.post = case, post
        self.state = controller.State()
        self.begun = asyncio.Event()
        self.interrupted = False  # the student talked over the patient's last reply
        self.last_patient = ""
        self.committed: tuple[str, controller.Guidance, dict] | None = None
        self._decisions = AsyncOpenAI()
        self._labels: dict[str, asyncio.Task] = {}
        self._plans: dict[tuple[str, bool], tuple[controller.State, controller.Guidance, dict]] = {}
        self._stt_events: asyncio.Queue | None = None
        self._partial: stt.SpeechData | None = None  # the latest partial transcript not yet committed
        super().__init__(instructions=controller.instructions(case, self.state))

    async def _decide(self, text: str) -> dict:
        t0 = time.perf_counter()
        try:
            d = await asyncio.wait_for(self._decisions.decisions.create(
                model="gpt-6-luna", questions=controller.questions(),
                input=f'Psychiatric consultation. The patient last said: "{self.last_patient}"\nThe student now says: "{text}"'),
                timeout=DECISIONS_TIMEOUT)
            labels = {a.name: round(a.probability, 3) for a in d.answers if a.type == "predicate"}
        except Exception as e:  # a slow or failed call must not stall the conversation, nor hide a direct risk question
            log.warning("decisions failed: %r", e)
            labels = controller.fallback_labels(text)
        return {"labels": labels, "decisions_ms": round((time.perf_counter() - t0) * 1000)}

    def labels(self, text: str) -> asyncio.Task:
        """Decisions labels per wording: a partial transcript with the same words as the final one shares its call."""
        key = " ".join(re.findall(r"[a-z0-9']+", text.lower()))
        if key not in self._labels:
            self._labels[key] = asyncio.create_task(self._decide(text))
        return self._labels[key]

    async def plan(self, text: str) -> tuple[controller.State, controller.Guidance, dict]:
        """The controller step for this transcript, computed once: preemptive and final generations share it."""
        key = (text, self.interrupted)
        if key not in self._plans:
            got = await self.labels(text)
            st = copy.deepcopy(self.state)
            self._plans[key] = (st, controller.step(self.case, st, got["labels"], text, self.interrupted), got)
        return self._plans[key]

    def speech_ended(self) -> None:
        """The student stopped: label the latest partial now and hand it to the framework as a preflight transcript, so
        the reply starts ~0.2 s before ElevenLabs commits. A final transcript with other text replaces that reply."""
        if not (self.begun.is_set() and self._partial and self._stt_events):
            return
        self.labels(self._partial.text)
        self._stt_events.put_nowait(stt.SpeechEvent(type=stt.SpeechEventType.PREFLIGHT_TRANSCRIPT, alternatives=[self._partial]))
        self._partial = None

    async def stt_node(self, audio, model_settings):
        self._stt_events = events = asyncio.Queue()

        async def pump() -> None:
            try:
                async for ev in Agent.default.stt_node(self, audio, model_settings):
                    events.put_nowait(ev)
            finally:
                events.put_nowait(None)

        task = asyncio.create_task(pump())
        try:
            while (ev := await events.get()) is not None:
                if ev.type == stt.SpeechEventType.INTERIM_TRANSCRIPT and ev.alternatives and ev.alternatives[0].text:
                    self._partial = ev.alternatives[0]
                elif ev.type == stt.SpeechEventType.FINAL_TRANSCRIPT:
                    self._partial = None
                yield ev
            await task  # re-raises an STT failure
        finally:
            task.cancel()

    async def on_user_turn_completed(self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage) -> None:
        if not self.begun.is_set():
            raise StopResponse()  # calibration is still running: the interview has not begun
        text = new_message.text_content or ""
        st, guidance, got = await self.plan(text)
        self.state, self.committed, self.interrupted = st, (text, guidance, got), False
        self._plans.clear()
        self._labels.clear()
        m = new_message.metrics or {}
        self.post("turns", {"speaker": "student", "text": text, "t_start": m.get("started_speaking_at"),
                            "t_end": m.get("stopped_speaking_at"), "labels": got["labels"],
                            "metrics": {"decisions_ms": got["decisions_ms"], **{k: v for k, v in m.items() if k.endswith("delay")}}})
        self.post("agent", {"state": self.state.to_dict()}, method="PUT")

    async def llm_node(self, chat_ctx: llm.ChatContext, tools, model_settings):
        text = next((i.text_content or "" for i in reversed(chat_ctx.items) if getattr(i, "role", None) == "user"), "")
        if self.committed and self.committed[0] == text:
            st, guidance, got = self.state, *self.committed[1:]
        else:  # preemptive generation: the turn is not confirmed yet, so plan without committing
            st, guidance, got = await self.plan(text)
        ctx, prompt = chat_ctx.copy(), controller.instructions(self.case, st)
        update_instructions(ctx, instructions=prompt, add_if_missing=True)
        ctx.add_message(role="system", content=guidance.text)  # sent as the last turn, ending with the hard facts
        if (p := pregen.of(self, _llm)) and (hit := p.match(prompt, guidance.text, chat_ctx, got["labels"], text)):
            for piece in hit.chunks:  # made for exactly this plan and history before the student spoke
                yield piece
            return
        async for chunk in Agent.default.llm_node(self, ctx, tools, model_settings):
            yield chunk


class _KeptOpen(AioSession):
    """livekit-plugins-aws opens a Bedrock client, and so a new TLS connection, for every reply (~0.25 s). This session
    hands it one client kept open for the whole process, with connections kept alive across the gap between turns."""

    _client = None
    _lock: asyncio.Lock | None = None

    def create_client(self, *args, **kwargs):
        session = self

        class _Shared:
            async def __aenter__(self):
                session._lock = session._lock or asyncio.Lock()
                async with session._lock:
                    if session._client is None:
                        cfg = AioConfig(connector_args={"keepalive_timeout": 120})
                        kwargs["config"] = cfg.merge(kwargs["config"]) if kwargs.get("config") else cfg
                        session._client = await AioSession.create_client(session, *args, **kwargs).__aenter__()
                return session._client

            async def __aexit__(self, *exc) -> None:
                return None

        return _Shared()


BEDROCK = _KeptOpen()
BEDROCK.set_config_variable("region", "us-east-1")


def _llm() -> aws.LLM:
    thinking = {"type": "disabled"} if "haiku" in REPLY_MODEL else {"type": "between_tools"}  # Sonnet 5.5 rejects "disabled"
    return aws.LLM(model=REPLY_MODEL, max_output_tokens=300, cache_system=True, session=BEDROCK,
                   additional_request_fields={"thinking": thinking})


async def _warm_llm() -> None:
    """Open the kept Bedrock connection during calibration, so the first reply does not pay for it."""
    try:
        async with BEDROCK.create_client("bedrock-runtime") as client:
            await client.converse(modelId=REPLY_MODEL, messages=[{"role": "user", "content": [{"text": "Hi"}]}],
                                  inferenceConfig={"maxTokens": 1})
    except Exception as e:
        log.warning("bedrock warm-up failed: %r", e)


async def _warm_voice(http: aiohttp.ClientSession, voice_id: str) -> None:
    """ElevenLabs answers a cold voice/model pair ~10 s late once; spend that during calibration."""
    try:
        async with http.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/stream?output_format=mp3_22050_32",
                             headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                             json={"text": "Okay.", "model_id": TTS_MODEL}) as r:
            await r.read()
    except Exception as e:
        log.warning("voice warm-up failed: %r", e)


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
    tts = elevenlabs.TTS(voice_id=voice, model=TTS_MODEL, api_key=os.environ["ELEVENLABS_API_KEY"])
    session = AgentSession(
        stt=elevenlabs.STT(model="scribe_v2_realtime", api_key=os.environ["ELEVENLABS_API_KEY"], language_code="en",
                           tag_audio_events=False, keyterms=KEYTERMS),
        llm=_llm(), tts=tts, vad=ctx.proc.userdata["vad"],
        # v1 runs on LiveKit's servers: the local model is ~6x slower inside Docker on a Mac. Falls back to local.
        turn_handling={"turn_detection": inference.TurnDetector(version="v1"), "endpointing": {"min_delay": 0.4, "max_delay": 3.0},
                       "interruption": {"mode": "adaptive"}, "preemptive_generation": {"enabled": True}},
        user_away_timeout=None,
    )
    last_user_stop: list[float | None] = [None]
    early = {"words": 0, "at": 0.0}

    @session.on("user_input_transcribed")
    def _partial(ev) -> None:
        # label the partial transcript while the student is still talking, so the labels are ready when they stop
        n = len(ev.transcript.split())
        if ev.is_final:
            early.update(words=0, at=0.0)
        elif patient.begun.is_set() and n >= 3 and (n - early["words"] >= 2 or time.time() - early["at"] > 0.4):
            early.update(words=n, at=time.time())
            patient.labels(ev.transcript)

    @session.on("user_state_changed")
    def _user_state(ev) -> None:
        if ev.old_state == "speaking" and ev.new_state == "listening":  # VAD end of speech
            patient.speech_ended()

    @session.on("conversation_item_added")
    def _item(ev) -> None:
        item = ev.item
        if getattr(item, "role", None) == "user":
            last_user_stop[0] = (item.metrics or {}).get("stopped_speaking_at")
        if getattr(item, "role", None) != "assistant":
            return
        text = TAG.sub("", item.text_content or "").strip()
        m = dict(item.metrics or {})
        guidance = patient.committed[1] if patient.committed else None
        if item.interrupted:
            patient.interrupted = True
        if m.get("started_speaking_at") and last_user_stop[0]:
            m["response_delay_s"] = round(m["started_speaking_at"] - last_user_stop[0], 3)
        patient.last_patient = text
        p = pregen.of(patient, _llm)
        m["pregen"] = (p.outcome or "miss") if p else "off"  # readable where nobody reads the agent log
        post("turns", {"speaker": "patient", "text": text, "played_text": text, "t_start": m.get("started_speaking_at"),
                       "t_end": m.get("stopped_speaking_at"), "interrupted": bool(item.interrupted),
                       "cues": [guidance.cue] if guidance and guidance.cue else [],
                       "revealed": guidance.revealed if guidance else [], "metrics": m})
        if p:  # candidates for the next turn, made on this state and history
            p.outcome = None
            p.after_reply(patient.state, patient.chat_ctx, interrupted=bool(item.interrupted))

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

    ctx.add_shutdown_callback(_close)
    await ctx.connect()
    tts.prewarm()
    warm = [asyncio.create_task(_warm_voice(http, voice)), asyncio.create_task(_warm_llm()), patient.labels("Hello.")]
    face = os.environ.get("SIMLI_FACE_ID") or case["patient_agent"].get("avatar_face_id")
    if os.environ.get("SIMLI_API_KEY") and face:
        try:
            avatar = simli.AvatarSession(simli_config=simli.SimliConfig(
                api_key=os.environ["SIMLI_API_KEY"], face_id=face, max_session_length=1800, max_idle_time=600))
            await avatar.start(session, room=ctx.room)
        except Exception as e:  # the page shows a portrait when no video arrives
            log.warning("avatar failed, continuing with voice only: %r", e)
    await session.start(agent=patient, room=ctx.room)
    await asyncio.gather(*warm, return_exceptions=True)
