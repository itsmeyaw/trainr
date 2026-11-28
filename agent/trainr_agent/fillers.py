"""Filler sounds: a short recording of the patient's own voice (a breath, a sigh, "erm", "Well...", "I dunno...")
played the moment the student's turn is confirmed, so the student hears the patient react ~0.6 s after they stop
instead of hearing nothing until the reply, ~1.8 s. This masks the wait; it does not shorten it.

The clips play on a track of their own (TRACK), not on the agent's speech track, so a clip is not speech: no chat item,
no turn posted to the API, and a student who talks over it does not interrupt the patient. A separate track never
holds up the reply, and the web client records every agent audio track into the patient channel, so the clip is in
the graded recording too. A clip fades out when the reply's first audio is made (`reply_audio`) or the student speaks
again, and is cut when the reply starts to play. The clips take over from the cached onset breath and sigh of main.py:
with fillers on, a reply never opens with an onset clip, so each gap gets one sound at most.

Which sound: the OpenAI Decisions API picks the kind; scenarios/cases/fillers/<case>/clips.yaml describes the kinds
to it. It is asked when the student stops speaking, 0.2-0.3 s before the turn is confirmed and in a request of its
own, so its pick is usually there when the turn is confirmed and a failing question can never cost the controller its
labels. If the pick is not there WAIT_S after the turn is confirmed, each kind's `when` rules stand in, on what is
known by then: the labels already there, keywords, the patient's openness, whether their last reply was a disclosure.
A turn the case's `never_on` names and a turn confirmed so late that the reply is about to sound get no sound; by
the rules no kind is drawn for a turn that asks nothing. A case can name a `usual` kind, a wordless one such as a
breath: it comes whenever no other sound was drawn, so that no reply follows dead silence, and also before the turn
is confirmed when the end-of-turn model is still unsure EARLY_S after the student stopped. A word is played only if
it fits in the time left before the reply, in its longest take that does (a case may add short takes for turns
confirmed late); a breath or a sigh that does not fit fades.

A reply that follows a clip loses an opening voice tag that is a sound or a pause of its own ([sighs], [pause]), and
after a spoken clip also an opening "um" or the clip's own word, so the patient does not sigh or say "well" twice. A
tag that says how the reply is spoken ([quietly]) stays. `played` says whether that applies, for any code that plans
lead tags.

On only with PATIENT_FILLERS=1 and for a case that has a clips.yaml; otherwise `load` returns None and nothing changes.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import random
import re
import time
import wave
from array import array
from collections.abc import AsyncIterable, AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from livekit import rtc
from openai import AsyncOpenAI

from trainr_agent import controller

log = logging.getLogger("trainr.fillers")
DIR = Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "fillers"
TRACK = "patient_filler"
MODEL = "gpt-6-luna"
FRAME_S = 0.02
LONGEST_S = 1.0  # no clip is longer: a turn confirmed 0.3 s after the student stopped leaves ~1.1 s until the reply
# The reply's first audio comes about this long after the student stopped (VAD), whenever the turn is confirmed: its
# text is written from then on. Measured 1.45-1.75 s with turns confirmed after 0.3 s or 0.75 s, 0.95 s for the
# shortest reply; a turn confirmed later than this is answered 0.15-0.3 s after it is confirmed.
REPLY_S = 1.4
MIN_ROOM_S = 0.4  # with less time than this left before the reply, a sound would be cut as it starts
# A turn the end-of-turn model has not confirmed this long after the student stopped gets a breath anyway: such a
# turn is confirmed only at max_delay (3.0 s, 1.8 s with the latency PR) and answered 0.15-0.3 s later. Normal turns
# are confirmed 0.3 s (min_delay 0.4) or 0.75 s (min_delay 1.0) after the student stopped, well before this.
EARLY_S = 1.0
WAIT_S = 0.15  # how long a confirmed turn waits for the decision model's pick before the rules pick
ASK_TIMEOUT = 0.6  # the decision model's pick is of no use after this
MIN_ODDS = 0.1  # a kind the decision model gives less than this is not drawn
FADE_S = 0.04
RULE_KEYS = {"labels", "openness", "after_disclosure"}
NOT_QUESTIONS = {"acknowledges_feelings", "closing"}  # labels of a turn that asks the patient nothing
_TAG_MAX = 40  # an opening "[" with no "]" this far in is not a voice tag

# Cheap reads of the student's words, for what the labels do not say yet: when the turn is confirmed the Decisions
# labels of the final transcript are rarely back. "recall" and "reasons" are not controller labels; they only serve
# the `when` rules. They err towards a hit where a hit keeps words away (risk) and are otherwise only rough.
GUESS = {k: re.compile(rx, re.IGNORECASE) for k, rx in {
    "identity_check": r"\b(full |your )name\b|date of birth|\byour address\b",
    "closing": r"\bgood ?bye\b|\bbye\b|take care",
    "risk_vague": r"\bsafe(ty)?\b|anything (silly|stupid|rash)|worth living|\b(alive|die|dying|dead|death|pills|life)\b"
                  r"|\bharm|\bkill|\bhurt|end (it|things)|not (be|being) (here|around)|not wake|give up",
    "open_question": r"(?:^|[.!?,]\s+)\W*(?:(?:so|and|but|okay|ok|right|now|well)[,.]?\s+)*(?:what|how|why|tell me"
                     r"|(?:could|can|would) you (?:tell|talk|describe|say)|talk me through|describe)\b",
    "recall": r"\bwhen did\b|\bsince when\b|\bhow (long|often|much|many)\b",
    "reasons": r"\bwhy\b|what do you (think|make of)|how do(es)? (you|that|it) (feel|make you feel)|how do you see",
    "self_worth_guilt": r"about yourself|worthless|useless|guilt|\bburden\b|self[- ]esteem|confidence",
    "hopelessness_future": r"\bfuture\b|\bhope(ful|less)?\b",
    "interest_enjoyment": r"\benjoy|\binterest(ed|s)?\b|hobb(y|ies)",
    "work_finances": r"\bwork\b|\bjob\b|\bmoney\b|redundan",
}.items()}
_TAGS = re.compile(r"\[[^\]]*\]\s*")
_LEAD = re.compile(r"\s*(?:\[[^\]]*\]\s*)*")  # the voice tags a reply opens with
# Of those, the ones that are a sound or a silence of their own, which the clip already was. The others say how the
# reply is spoken ([quietly]) and stay.
_SOUND = re.compile(r"sigh|breath|inhal|exhal|pause|silen|gasp|sniff|swallow|gulp|throat|cough", re.IGNORECASE)
_WORD = re.compile(r"([^\W\d_][\w'-]*)[\s.,…!?—–]*")  # its first word and the pause after it
_HESITATION = re.compile(r"u+h*m+|u+h+|e+r+m*|h+m+|m+h*m*", re.IGNORECASE)  # um, uh, erm, er, hmm, mm


@dataclass(frozen=True)
class Clip:
    id: str
    kind: str
    pcm: bytes = field(repr=False)  # 16-bit mono at sample_rate
    sample_rate: int = 24000
    says: str = ""  # the word(s) in the clip, lower case; "" for a breath or a sigh

    @property
    def seconds(self) -> float:
        return len(self.pcm) / 2 / self.sample_rate

    @property
    def sound(self) -> str:
        """What the student hears: the word(s), which several clips may say, or this breath or sigh."""
        return self.says or self.id


@dataclass(frozen=True)
class Kind:
    """A kind of sound, with one or more clips."""
    id: str
    fits: str = ""  # told to the decision model: when this sound fits
    p: float = 1.0  # how often it is voiced on a turn it was drawn for, so that no sound becomes a habit
    # The rules that stand in for the decision model: one rule or a list of which one must hold; in a rule every key
    # must hold (clips.yaml explains the keys). {} always holds; with no rule only the model picks this kind.
    when: dict | list = field(default_factory=list)
    never_on: frozenset[str] = frozenset()  # labels of a turn this kind never follows, whoever picks

    @property
    def rules(self) -> list[dict]:
        return self.when if isinstance(self.when, list) else [self.when]


@dataclass(frozen=True)
class Moment:
    """What is known when the student's turn is confirmed."""
    openness: int
    after_disclosure: bool
    hit: frozenset[str]  # labels of the student's turn: Decisions labels already there, plus keyword guesses
    asks: bool  # the student asked something


def _read_wav(path: Path, sample_rate: int) -> bytes:
    with wave.open(str(path), "rb") as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, sample_rate):
            raise ValueError(f"{path}: expected 16-bit mono at {sample_rate} Hz")
        return f.readframes(f.getnframes())


def load(case_id: str, env=os.environ, root: Path = DIR, rng: random.Random | None = None, decide=None) -> Fillers | None:
    """The case's fillers, or None when PATIENT_FILLERS is not 1 or the case has no clips: then nothing changes."""
    path = root / case_id / "clips.yaml"
    if env.get("PATIENT_FILLERS") != "1" or not path.exists():
        return None
    m = yaml.safe_load(path.read_text())
    sr = int(m["sample_rate"])
    kinds = [Kind(k, " ".join(v["fits"].split()), float(v.get("p", 1)), v.get("when", []), frozenset(v.get("never_on", [])))
             for k, v in m["kinds"].items()]
    clips = [Clip(c["id"], c["kind"], _read_wav(path.parent / c["file"], sr), sr, (c.get("says") or "").lower())
             for c in m["clips"]]
    return Fillers(clips, kinds, never_on=m.get("never_on", []), ask=" ".join(m["ask"].split()),
                   none=" ".join(m["none"].split()), usual=m.get("usual"), sample_rate=sr, rng=rng, decide=decide)


class Fillers:
    def __init__(self, clips: list[Clip], kinds: list[Kind], *, never_on=(), ask: str = "", none: str = "",
                 usual: str | None = None, sample_rate: int = 24000, rng: random.Random | None = None,
                 decide: Callable[[str], Awaitable[dict[str, float] | None]] | None = None) -> None:
        ids = [k.id for k in kinds]
        if "none" in ids or {c.kind for c in clips} != set(ids):
            raise ValueError("every kind needs a clip, every clip a kind, and no kind can be called none")
        if unknown := {key for k in kinds for rule in k.rules for key in rule} - RULE_KEYS:
            raise ValueError(f"unknown keys in a `when` rule: {sorted(unknown)}")
        if usual is not None and (usual not in ids or any(c.says for c in clips if c.kind == usual)):
            raise ValueError("the usual kind must be one of the kinds and say no word")
        self.clips, self.kinds, self.never_on = clips, kinds, frozenset(never_on)
        self.usual = usual  # the kind that comes when no sound was drawn, so that no reply follows dead silence
        self.ask, self.none, self.sample_rate = ask, none, sample_rate
        self.rng = rng or random.Random()
        self.decide = decide or self._ask_openai  # {kind or "none": probability} for what the student said
        self.last: str | None = None  # the clip of the previous turn: its sound does not come on two turns in a row
        self.played = False  # a clip was played for the turn being answered
        self._said = ""  # the words of that clip
        self._reacted = False  # this stretch of student silence had its one chance of a sound
        self._reply_started = False  # the reply's audio was made since the student last started speaking
        self._heard = ""  # the student's latest transcript, partial or final
        self._patient_said = ""
        self._stopped: float | None = None  # when the student stopped speaking (VAD); None while they speak
        self._asked: asyncio.Task | None = None  # the decision model's pick for what was heard when they stopped
        self._unanswered: asyncio.Task | None = None  # a pick no turn waits for: asked at the start, or too late
        self._model_ok: bool | None = None  # whether the decision model answered the last question
        self._turn: asyncio.Task | None = None
        self._early: asyncio.Task | None = None  # the breath for a turn that is slow to be confirmed
        self._client: AsyncOpenAI | None = None
        self._source: rtc.AudioSource | None = None
        self._task: asyncio.Task | None = None
        self._pcm, self._at = b"", 0  # the clip being played and its next sample to send

    # ------------------------------------------------------------------ choosing

    def question(self) -> dict:
        """The one question put to the Decisions API: which kind of sound, or none."""
        return {"type": "choice", "name": "filler", "instructions": self.ask,
                "choices": [{"value": "none", "description": self.none},
                            *({"value": k.id, "description": k.fits} for k in self.kinds)]}

    async def _ask_openai(self, text: str) -> dict[str, float] | None:
        self._client = self._client or AsyncOpenAI()
        d = await asyncio.wait_for(self._client.decisions.create(model=MODEL, questions=[self.question()], input=(
            f'Psychiatric consultation. The patient last said: "{self._patient_said}"\nThe student now says: "{text}"')),
            timeout=ASK_TIMEOUT)
        a = next((a for a in d.answers if a.type == "choice"), None)  # a refusal is no answer
        return a and ({str(p.value): p.probability for p in a.probabilities} or {str(a.choice): 1.0})

    async def _ask(self, text: str) -> dict[str, float] | None:
        try:
            answer = await self.decide(text)
        except Exception as e:  # noqa: BLE001  whatever went wrong, the rules pick
            if self._model_ok is not False:  # said once, not on every turn
                log.warning("the decision model picks no filler, the rules do: %r", e)
            answer = None
        self._model_ok = answer is not None
        return answer

    def moment(self, case: dict, state: controller.State, last: tuple | None, labels: dict | None, text: str) -> Moment:
        """`last` is the Patient's `committed` for the previous turn: (text, Guidance, labels)."""
        hit = {k for k, p in ((labels or {}) | controller.fallback_labels(text)).items() if p >= controller.THRESHOLD}
        hit |= {k for k, rx in GUESS.items() if rx.search(text)}
        guidance = last[1] if last else None
        red = {f["id"] for f in case["facts"] if f.get("red_flag")}
        disclosed = bool(guidance and (guidance.cue or red & set(guidance.revealed)))
        return Moment(state.openness, disclosed, frozenset(hit), "?" in text or bool(hit - NOT_QUESTIONS))

    def _takes(self, kind: str, room: float = LONGEST_S) -> list[Clip]:
        """The kind's clips that may play now. A word only if it ends within `room`, the seconds left before the
        reply, and of the clips that say the same word the longest that does; a breath or a sigh may be longer: it
        fades. Never the sound of the previous turn: neither that clip nor another take of its word."""
        takes: dict[str, Clip] = {}
        for c in self.clips:
            if c.kind == kind and (not c.says or c.seconds <= room):
                takes[c.sound] = max(takes.get(c.sound, c), c, key=lambda c: c.seconds)
        takes.pop(next((c.sound for c in self.clips if c.id == self.last), None), None)
        return list(takes.values())

    @staticmethod
    def _holds(kind: Kind, m: Moment) -> bool:
        return any(("labels" not in r or bool(m.hit & set(r["labels"])))
                   and ("openness" not in r or r["openness"][0] <= m.openness <= r["openness"][1])
                   and ("after_disclosure" not in r or r["after_disclosure"] == m.after_disclosure)
                   for r in kind.rules)

    def pick(self, m: Moment, answer: dict[str, float] | None = None, room: float = LONGEST_S) -> Clip | None:
        """One clip for this turn, or None. A kind is drawn: with the decision model's odds when `answer` has them,
        otherwise evenly among the kinds whose `when` holds, and only if the turn asks something. The drawn kind is
        voiced with its own `p`, by one of its clips that may play now (`_takes`). A turn left without a sound gets
        the `usual` kind, if the case names one."""
        allowed = {k.id: k for k in self.kinds if not m.hit & k.never_on and self._takes(k.id, room)}
        if answer is not None:
            odds = {k: p for k, p in answer.items() if (k == "none" or k in allowed) and p >= MIN_ODDS}
        else:
            odds = {k.id: 1.0 for k in allowed.values() if m.asks and self._holds(k, m)}
        clip = None
        if odds:
            kind = self.rng.choices(list(odds), weights=list(odds.values()))[0]
            if kind != "none" and self.rng.random() < allowed[kind].p:
                clip = self.rng.choice(self._takes(kind, room))
        if clip is None and self.usual in allowed:
            clip = self.rng.choice(self._takes(self.usual, room))
        self.last = clip.id if clip else None  # a silent turn in between: the same clip may come next time
        return clip

    # ------------------------------------------------------------------ the conversation

    def attach(self, session, ready: Callable[[], bool] = lambda: True) -> None:
        """Follow the session: what the student says, when they stop and start, what the patient said, when the
        patient speaks. `ready` says whether the interview has begun; before that the decision model is not asked."""
        def user_state(ev) -> None:
            if ev.new_state == "speaking":
                self.user_speaking()
            elif ev.old_state == "speaking":
                self.user_stopped(ask=ready())

        def item(ev) -> None:
            if getattr(ev.item, "role", None) == "assistant":
                self._patient_said = _TAGS.sub("", ev.item.text_content or "").strip()

        session.on("user_state_changed", user_state)
        session.on("user_input_transcribed", lambda ev: self.heard(ev.transcript))
        session.on("conversation_item_added", item)
        session.on("agent_state_changed", lambda ev: ev.new_state == "speaking" and self.stop())

    def heard(self, transcript: str) -> None:
        self._heard = transcript

    def user_stopped(self, ask: bool = True) -> None:
        """The student stopped speaking (VAD): ask the decision model now, so that its pick is there when the turn is
        confirmed. The transcript so far usually lacks the last word or two; the question says so."""
        self._stopped = time.monotonic()
        for t in (self._asked, self._early):
            if t:
                t.cancel()
        spoke = ask and bool(self._heard.strip())
        self._asked = asyncio.create_task(self._ask(self._heard)) if spoke else None
        self._early = asyncio.create_task(self._breathe_if_unconfirmed()) if spoke and self.usual else None

    async def _breathe_if_unconfirmed(self) -> None:
        """A turn not confirmed EARLY_S after the student stopped (the end-of-turn model is unsure) still gets a
        breath, so the silence does not run on until the reply. Only a wordless sound: the student may go on, and
        then it fades. It is the turn's one sound; `turn_confirmed` adds none."""
        await asyncio.sleep(EARLY_S)
        if self._reacted or self._reply_started or {k for k, rx in GUESS.items() if rx.search(self._heard)} & self.never_on:
            return
        if not (takes := self._takes(self.usual)):
            return
        clip = self.rng.choice(takes)
        self._reacted, self.last, self.played, self._said = True, clip.id, True, ""
        self._play(clip)
        log.info("filler played", extra={"clip": clip.id, "kind": clip.kind, "by": "unconfirmed", "at": time.time(),
                                         "seconds": round(clip.seconds, 2), "after_stop_ms": round(EARLY_S * 1000)})

    def user_speaking(self) -> None:
        for t in (self._asked, self._turn, self._early):
            if t:
                t.cancel()
        self.fade()
        self._asked = self._stopped = None
        self._heard = ""  # what was heard before belongs to earlier speech
        self.played, self._said, self._reacted, self._reply_started = False, "", False, False

    def turn_confirmed(self, case: dict, state: controller.State, last: tuple | None, labels,
                       text: str) -> asyncio.Task | None:
        """Call when the student's turn is committed, before the reply is planned. `labels` is the turn's labelling
        task; its result is used only if it is already there. Returns at once, with the task that picks and plays the
        sound, or None when the turn gets none: the task may wait WAIT_S for the decision model, the reply does not."""
        asked, self._asked, self._heard = self._asked, None, ""
        there = labels is not None and labels.done() and not labels.cancelled() and labels.exception() is None
        m = self.moment(case, state, last, labels.result()["labels"] if there else None, text)
        since = None if self._stopped is None else time.monotonic() - self._stopped  # since the student stopped
        why = ("already reacted" if self._reacted else "reply on its way" if self._reply_started
               else "confirmed late" if since is None or REPLY_S - since < MIN_ROOM_S
               else "never on this turn" if m.hit & self.never_on else None)
        self._reacted = True
        if why:
            if asked:
                asked.cancel()
            if not self.played:  # a turn without a sound: the last clip may come again
                self.last = None
            log.info("no filler", extra={"why": why, "after_stop_ms": since and round(since * 1000)})
            return None
        self._turn = asyncio.create_task(self._react(m, asked, since))
        return self._turn

    async def _react(self, m: Moment, asked: asyncio.Task | None, since: float) -> None:
        answer, t0 = None, time.monotonic()
        self._unanswered = asked  # held, so that a pick that comes too late still lands and says whether the model is up
        if asked and (asked.done() or self._model_ok is not False):  # a model that is failing is not waited for
            with contextlib.suppress(TimeoutError):
                answer = await asyncio.wait_for(asyncio.shield(asked), WAIT_S)
        waited = time.monotonic() - t0
        room = REPLY_S - since - waited  # seconds left before the reply, roughly
        times = {"after_stop_ms": round(since * 1000), "waited_ms": round(waited * 1000), "room_ms": round(room * 1000)}
        by = "model" if answer is not None else "rules"
        clip = None if self._reply_started else self.pick(m, answer, room)
        if clip is None:
            why = "reply on its way" if self._reply_started else "nothing asked" if not (answer or m.asks) else "none drawn"
            self.last = None
            log.info("no filler", extra={"why": why, "by": by, **times})
            return
        self.played, self._said = True, clip.says
        self._play(clip)
        log.info("filler played", extra={"clip": clip.id, "kind": clip.kind, "by": by, "at": time.time(),
                                         "seconds": round(clip.seconds, 2), **times})

    # ------------------------------------------------------------------ playing

    async def start(self, room: rtc.Room) -> None:
        self._source = rtc.AudioSource(self.sample_rate, 1, queue_size_ms=100)  # short, so a fade is heard at once
        track = rtc.LocalAudioTrack.create_audio_track(TRACK, self._source)
        await room.local_participant.publish_track(track, rtc.TrackPublishOptions())
        # one question ahead of the interview: it opens the connection and finds out whether the model is up
        self._unanswered = asyncio.create_task(self._ask("Hello."))

    @property
    def playing(self) -> bool:
        return self._task is not None and not self._task.done()

    def _play(self, clip: Clip) -> None:
        self.stop()
        if self._source:
            self._pcm, self._at = clip.pcm, 0
            self._task = asyncio.create_task(self._push())

    async def _push(self) -> None:
        n, end = int(self.sample_rate * FRAME_S), len(self._pcm) // 2
        while self._at < end:
            chunk = self._pcm[self._at * 2:(self._at + n) * 2]
            self._at += n
            await self._source.capture_frame(rtc.AudioFrame(chunk + b"\0" * (n * 2 - len(chunk)), self.sample_rate, 1, n))

    def fade(self) -> None:
        """End a playing clip softly: the reply is about to sound, or the student is speaking. A clip that is nearly
        over is left to end by itself."""
        n = int(self.sample_rate * FADE_S)
        if not self.playing or len(self._pcm) // 2 - self._at <= 3 * n:
            return
        self._task.cancel()
        tail = array("h", self._pcm[self._at * 2:(self._at + n) * 2])
        self._pcm, self._at = array("h", (int(s * (1 - i / n)) for i, s in enumerate(tail))).tobytes(), 0
        self._task = asyncio.create_task(self._push())

    def stop(self) -> None:
        """Cut a playing clip now: the reply's audio has started."""
        if self.playing:
            self._task.cancel()
            if self._source:
                self._source.clear_queue()

    # ------------------------------------------------------------------ the reply

    def reply_audio(self) -> None:
        """Call with the reply's first audio frame: no sound comes after it, and a clip still playing fades."""
        self._reply_started = True
        self.fade()

    def _trim(self, buf: str, done: bool) -> str | None:
        """The start of the reply without the opening voice tags that are a sound or a pause (`_SOUND`) and, after a
        spoken clip, without an opening "um" or the clip's own word. None while more text is needed to tell."""
        tags = _TAGS.findall(_LEAD.match(buf).group())
        rest, word = buf[_LEAD.match(buf).end():], ""
        if rest.startswith("[") and not done and len(rest) <= _TAG_MAX:
            return None  # a tag still being written
        if self._said and (m := _WORD.match(rest)):
            if m.end() == len(rest) and not done:
                return None  # the word, or the pause after it, may still be growing
            if m.end() < len(rest) and (_HESITATION.fullmatch(m.group(1)) or m.group(1).lower() == self._said):
                word, rest = rest[:m.end()], rest[m.end():]  # only when more follows: a reply is never trimmed to nothing
        if not rest and not done:
            return None
        if dropped := ("".join(t for t in tags if _SOUND.search(t)) + word).strip():
            log.debug("reply opening dropped", extra={"dropped": dropped, "after": self._said or "a sound"})
        return "".join(t for t in tags if not _SOUND.search(t)) + rest

    async def after_clip(self, text: AsyncIterable[str]) -> AsyncIterator[str]:
        """The reply as the TTS reads it, after its voice tags are shaped (voice.py, which may open it with a
        [sighs]). After a clip its opening is trimmed (see `_trim`); otherwise it passes through untouched."""
        trimming, buf = None, ""
        async for chunk in text:
            if trimming is None:
                if not chunk.strip():
                    buf += chunk
                    continue
                trimming = self.played
            if trimming:
                buf += chunk
                if (chunk := self._trim(buf, done=False)) is None:
                    continue
                trimming, buf = False, ""
            elif buf:
                chunk, buf = buf + chunk, ""
            yield chunk
        if trimming and (rest := self._trim(buf, done=True)):
            yield rest
