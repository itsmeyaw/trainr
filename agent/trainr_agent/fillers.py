"""Filler sounds: a short recording of the patient's own voice (a breath, a sigh, "hmm") played the moment the student's
turn is confirmed, so the student hears the patient react ~0.7 s after they stop instead of hearing nothing until the
reply, ~1.9 s. This masks the wait; it does not shorten it.

The clips play on a track of their own (TRACK), not on the agent's speech track, so a clip is not speech: no chat item,
no turn posted to the API, and a student who talks over it does not interrupt the patient. A separate track never
holds up the reply, and the web client records every agent audio track into the patient channel, so the clip is in
the graded recording too. A clip stops when the reply's first audio plays or the student speaks again.

A clip is chosen without a model call, from what is known when the turn is confirmed (scenarios/cases/fillers/<case>/
clips.yaml says how): the patient's openness, whether their last reply was a disclosure, and the labels of this turn
when they are already there (else the controller's keyword fallback). A reply that follows a clip loses its opening
voice tag, so the patient does not sigh twice; `played` says whether that applies, for any code that plans lead tags.

On only with PATIENT_FILLERS=1 and for a case that has a clips.yaml; otherwise `load` returns None and nothing changes.
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
import time
import wave
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from livekit import rtc

from trainr_agent import controller

log = logging.getLogger("trainr.fillers")
DIR = Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "fillers"
TRACK = "patient_filler"
FRAME_S = 0.02
LONGEST_S = 1.0  # a longer clip could still be playing when the reply starts, ~1.2 s after the turn is confirmed
_TAG_MAX = 40  # an opening "[" with no "]" this far in is not a voice tag


@dataclass(frozen=True)
class Clip:
    id: str
    p: float  # chance of playing when it is the first candidate
    when: dict
    pcm: bytes = field(repr=False)  # 16-bit mono at sample_rate
    sample_rate: int = 24000

    @property
    def seconds(self) -> float:
        return len(self.pcm) / 2 / self.sample_rate


@dataclass(frozen=True)
class Moment:
    """What is known when the student's turn is confirmed."""
    openness: int
    hard: bool
    after_disclosure: bool
    never: bool  # a turn that gets no sound (an identity check, a goodbye)


def _read_wav(path: Path, sample_rate: int) -> bytes:
    with wave.open(str(path), "rb") as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, sample_rate):
            raise ValueError(f"{path}: expected 16-bit mono at {sample_rate} Hz")
        return f.readframes(f.getnframes())


def load(case_id: str, env=os.environ, root: Path = DIR, rng: random.Random | None = None) -> Fillers | None:
    """The case's fillers, or None when PATIENT_FILLERS is not 1 or the case has no clips: then nothing changes."""
    path = root / case_id / "clips.yaml"
    if env.get("PATIENT_FILLERS") != "1" or not path.exists():
        return None
    m = yaml.safe_load(path.read_text())
    sr = int(m["sample_rate"])
    clips = [Clip(c["id"], float(c["p"]), c.get("when") or {}, _read_wav(path.parent / c["file"], sr), sr) for c in m["clips"]]
    return Fillers(clips, set(m.get("hard_topics", [])), set(m.get("never_on", [])), sr, rng or random.Random())


class Fillers:
    def __init__(self, clips: list[Clip], hard_topics: set[str], never_on: set[str], sample_rate: int,
                 rng: random.Random) -> None:
        self.clips, self.hard_topics, self.never_on = clips, hard_topics, never_on
        self.sample_rate, self.rng = sample_rate, rng
        self.last: str | None = None  # the clip of the previous turn, never played on two turns in a row
        self.played = False  # a clip was played for the turn being answered
        self._reply_started = False  # reply text reached the TTS since the student last started speaking
        self._source: rtc.AudioSource | None = None
        self._task: asyncio.Task | None = None

    # ------------------------------------------------------------------ choosing

    def moment(self, case: dict, state: controller.State, last: tuple | None, labels: dict | None, text: str) -> Moment:
        """`last` is the Patient's `committed` for the previous turn: (text, Guidance, labels)."""
        hit = {k for k, p in (labels if labels is not None else controller.fallback_labels(text)).items()
               if p >= controller.THRESHOLD}
        guidance = last[1] if last else None
        red = {f["id"] for f in case["facts"] if f.get("red_flag")}
        disclosed = bool(guidance and (guidance.cue or red & set(guidance.revealed)))
        return Moment(state.openness, bool(hit & self.hard_topics), disclosed, bool(hit & self.never_on))

    def choose(self, m: Moment) -> Clip | None:
        if m.never:
            return None
        for c in self.clips:
            w = c.when
            if c.id == self.last or ("hard" in w and w["hard"] != m.hard) or (
                    "after_disclosure" in w and w["after_disclosure"] != m.after_disclosure) or (
                    "openness" in w and not w["openness"][0] <= m.openness <= w["openness"][1]):
                continue
            if self.rng.random() < c.p:
                self.last = c.id
                return c
        self.last = None  # a silent turn in between: the same clip may come next time
        return None

    # ------------------------------------------------------------------ playing

    async def start(self, room: rtc.Room) -> None:
        self._source = rtc.AudioSource(self.sample_rate, 1, queue_size_ms=200)
        track = rtc.LocalAudioTrack.create_audio_track(TRACK, self._source)
        await room.local_participant.publish_track(track, rtc.TrackPublishOptions())

    def attach(self, session) -> None:
        """Stop a clip when the reply's audio starts or the student speaks again."""
        session.on("agent_state_changed", lambda ev: ev.new_state == "speaking" and self.stop())
        session.on("user_state_changed", lambda ev: ev.new_state == "speaking" and self.user_speaking())

    def turn_confirmed(self, case: dict, state: controller.State, last: tuple | None, labels, text: str) -> Clip | None:
        """Call when the student's turn is committed, before the reply is planned. `labels` is the turn's labelling
        task; its result is used only if it is already there."""
        if self._reply_started:  # a preemptive reply is already on its way: no gap to fill, and no tag to strip
            return None
        got = labels.result()["labels"] if labels is not None and labels.done() and not labels.cancelled() \
            and labels.exception() is None else None
        clip = self.choose(self.moment(case, state, last, got, text))
        if clip:
            self.played = True
            self._play(clip)
            log.info("filler played", extra={"clip": clip.id, "at": time.time(), "seconds": round(clip.seconds, 2)})
        return clip

    def _play(self, clip: Clip) -> None:
        self.stop()
        if self._source:
            self._task = asyncio.create_task(self._push(clip))

    async def _push(self, clip: Clip) -> None:
        n = int(self.sample_rate * FRAME_S)
        for i in range(0, len(clip.pcm) // 2, n):
            chunk = clip.pcm[i * 2:(i + n) * 2]
            chunk += b"\0" * (n * 2 - len(chunk))
            await self._source.capture_frame(rtc.AudioFrame(chunk, self.sample_rate, 1, n))

    def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            if self._source:
                self._source.clear_queue()  # drop what is buffered, so the clip ends now rather than 0.2 s later

    def user_speaking(self) -> None:
        self.stop()
        self.played = self._reply_started = False

    # ------------------------------------------------------------------ the reply

    def tts_text_transforms(self) -> list:
        """AgentSession's default transforms plus `no_lead_tag`."""
        return ["filter_markdown", "filter_emoji", self.no_lead_tag]

    async def no_lead_tag(self, text: AsyncIterable[str]) -> AsyncIterator[str]:
        """The reply as the TTS reads it: after a clip, without an opening voice tag such as [sighs] or [pause]."""
        strip, buf = None, ""
        async for chunk in text:
            if strip is None:
                if not chunk.strip():
                    buf += chunk
                    continue
                self._reply_started = True
                strip = self.played
            if not strip:
                if buf:
                    chunk, buf = buf + chunk, ""
                yield chunk
                continue
            buf += chunk
            while (s := buf.lstrip()).startswith("[") and "]" in s:
                buf = s[s.index("]") + 1:]  # drop the tag; another may follow
            if s and (not s.startswith("[") or len(s) > _TAG_MAX):
                strip = False
                yield s
                buf = ""
        if buf.strip():
            yield buf.lstrip()
