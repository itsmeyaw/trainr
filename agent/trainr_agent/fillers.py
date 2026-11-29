"""Filler sounds: a short recording of the patient's own voice (a breath, a sigh, "erm", "Well...", "I dunno...")
played the moment the student's turn is confirmed, so the student hears the patient react ~0.6 s after they stop
instead of hearing nothing until the reply, ~1.8 s. This masks the wait; it does not shorten it.

The clips play on a track of their own (TRACK), not on the agent's speech track, so a clip is not speech: no chat
item, no turn posted to the API, and a student who talks over it does not interrupt the patient. A separate track
never holds up the reply's synthesis, and the web client records every agent audio track into the patient channel, so the clip is
in the graded recording too. A clip plays to its end even when the reply's first audio is ready: the reply waits for
it and GAP_S more (`reply_audio`), so a breath is never cut short. It fades out when the student speaks again. The
clips take over from the cached onset breath and sigh of main.py: with fillers on, a reply never opens with an onset
clip, so each gap gets one sound at most.

Which sound: TypeSafe's Jev picks the kind; scenarios/cases/fillers/<case>/clips.yaml describes the kinds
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
from typesafe_sdk import AsyncTypeSafeClient

from trainr_agent import controller

log = logging.getLogger("trainr.fillers")
DIR = Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "fillers"
TRACK = "patient_filler"
MODEL = "jev-1.14.0"  # pinned like main.py's labels: an alias moves and shifts the picks
FRAME_S = 0.02
LONGEST_S = 1.0  # no word is longer: a turn confirmed 0.3 s after the student stopped leaves ~1.1 s until the
# reply. A sigh may be longer: the reply waits for it (`reply_audio`).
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
# The model is asked when the student stops, before their last words are transcribed: "How have you been" may be a
# sore question, "How have you been sleeping?" is not. So it is asked again whenever more words come in before the
# turn is confirmed, and the newest pick is the one. A turn confirmed with words no pick knew of is asked once more
# and waits this long for that pick before it takes an earlier one (Jev answers in ~0.17 s).
REASK_S = 0.3
ASK_TIMEOUT = 0.6  # the decision model's pick is of no use after this
MIN_ODDS = 0.05  # a kind the decision model gives less than this is not taken: below it the rules pick
FADE_S = 0.04
WORD_GAP = 3  # a word said within this many turns does not come again, unless its kind `may_repeat`
GAP_S = 0.1  # silence between a clip's end and the reply: without it a breath sounds cut off
RULE_KEYS = {"labels", "openness", "after_disclosure"}
NOT_QUESTIONS = {"acknowledges_feelings", "closing"}  # labels of a turn that asks the patient nothing
_TAG_MAX = 40  # an opening "[" with no "]" this far in is not a voice tag

# Cheap reads of the student's words, for what the labels do not say yet: when the turn is confirmed the Jev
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
# Openings that say what a clip already said in other words: after "I dunno..." a reply that opens "I don't know."
# would say it twice.
SAME_AS = {"i dunno": ("i don't know", "dunno", "don't know"), "dunno": ("i dunno", "i don't know", "don't know")}
_PAUSE = r"\s*[.,…!?—–]+[\s.,…!?—–]*"


def _phrase(words: str) -> re.Pattern:
    """A reply opening with `words` and a pause after them: "I mean, ..." but not "I mean it"."""
    return re.compile(r"\s+".join(re.escape(w).replace("'", "['’]") for w in words.split()) + _PAUSE, re.IGNORECASE)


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
    weight: float = 1.0  # its odds are multiplied by this when it is drawn: a case favours its words over breaths
    min_gap: int = 0  # at least this many turns between two sounds of this kind: a sigh before every answer is too many
    may_repeat: bool = False  # its words may come again within WORD_GAP turns ("um", "hmm": said all the time)
    not_after: frozenset[str] = frozenset()  # kinds after which this one never comes on the next turn
    # Played only as the model's most likely kind, never in place of one that may not play now: a sigh says much,
    # it is no stand-in for a word that just came.
    first_only: bool = False

    @property
    def rules(self) -> list[dict]:
        return self.when if isinstance(self.when, list) else [self.when]


@dataclass(frozen=True)
class Moment:
    """What is known when the student's turn is confirmed."""
    openness: int
    after_disclosure: bool
    hit: frozenset[str]  # labels of the student's turn: Jev labels already there, plus keyword guesses
    asks: bool  # the student asked something


def _read_wav(path: Path, sample_rate: int) -> bytes:
    with wave.open(str(path), "rb") as f:
        if (f.getnchannels(), f.getsampwidth(), f.getframerate()) != (1, 2, sample_rate):
            raise ValueError(f"{path}: expected 16-bit mono at {sample_rate} Hz")
        return f.readframes(f.getnframes())


def load(case_id: str, env=os.environ, root: Path = DIR, rng: random.Random | None = None, decide=None,
         client: AsyncTypeSafeClient | None = None) -> Fillers | None:
    """The case's fillers, or None when PATIENT_FILLERS is not 1 or the case has no clips: then nothing changes."""
    path = root / case_id / "clips.yaml"
    if env.get("PATIENT_FILLERS") != "1" or not path.exists():
        return None
    m = yaml.safe_load(path.read_text())
    sr = int(m["sample_rate"])
    kinds = [Kind(k, " ".join(v["fits"].split()), float(v.get("p", 1)), v.get("when", []), frozenset(v.get("never_on", [])),
                  float(v.get("weight", 1)), int(v.get("min_gap", 0)), bool(v.get("may_repeat", False)),
                  frozenset(v.get("not_after", [])), bool(v.get("first_only", False)))
             for k, v in m["kinds"].items()]
    clips = [Clip(c["id"], c["kind"], _read_wav(path.parent / c["file"], sr), sr, (c.get("says") or "").lower())
             for c in m["clips"]]
    return Fillers(clips, kinds, never_on=m.get("never_on", []), ask=" ".join(m["ask"].split()),
                   none=" ".join(m["none"].split()), usual=m.get("usual"), sample_rate=sr, rng=rng, decide=decide,
                   client=client)


class Fillers:
    def __init__(self, clips: list[Clip], kinds: list[Kind], *, never_on=(), ask: str = "", none: str = "",
                 usual: str | None = None, sample_rate: int = 24000, rng: random.Random | None = None,
                 decide: Callable[[str], Awaitable[dict[str, float] | None]] | None = None,
                 client: AsyncTypeSafeClient | None = None) -> None:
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
        self.decide = decide or self._ask_jev  # {kind or "none": probability} for what the student said
        self.last: str | None = None  # the clip of the previous turn: its sound does not come on two turns in a row
        self._picks = 0  # turns picked for so far
        self._kind_at: dict[str, int] = {}  # kind -> the pick it last sounded on, for `min_gap`
        self._word_at: dict[str, int] = {}  # word -> the pick it was last said on, for WORD_GAP
        self._clip_at: dict[str, int] = {}  # clip -> the pick it last played on: of a kind's clips, the oldest comes
        self._kind_of = {k.id: k for k in kinds}
        self.played = False  # a clip was played for the turn being answered
        self._said = ""  # the words of that clip
        self._reacted = False  # this stretch of student silence had its one chance of a sound
        self._reply_started = False  # the reply's audio was made since the student last started speaking
        self._heard = ""  # the student's latest transcript, partial or final
        self._patient_said = ""
        self._stopped: float | None = None  # when the student stopped speaking (VAD); None while they speak
        # the decision model's picks since the student stopped, oldest first: (what was heard, its pick)
        self._asks: list[tuple[str, asyncio.Task]] = []
        self._may_ask = False  # the interview has begun: the model may be asked for this turn
        self._unanswered: asyncio.Task | None = None  # a pick no turn waits for: asked at the start, or too late
        self._model_ok: bool | None = None  # whether the decision model answered the last question
        self._turn: asyncio.Task | None = None
        self._early: asyncio.Task | None = None  # the breath for a turn that is slow to be confirmed
        self._client = client  # the Patient's Jev client, whose connection the labels keep warm; else one of its own
        self._source: rtc.AudioSource | None = None
        self._task: asyncio.Task | None = None
        self._pcm, self._at = b"", 0  # the clip being played and its next sample to send
        self._ended = 0.0  # when the last clip was heard to its end (monotonic)

    # ------------------------------------------------------------------ choosing

    def question(self) -> dict:
        """The one question put to Jev: which kind of sound, or none."""
        return {"type": "choice", "instructions": self.ask,
                "criteria": {"none": self.none, **{k.id: k.fits for k in self.kinds}}}

    async def _ask_jev(self, text: str) -> dict[str, float] | None:
        self._client = self._client or AsyncTypeSafeClient()
        d = await asyncio.wait_for(self._client.system_one(model=MODEL, questions={"filler": self.question()}, state=(
            f'Psychiatric consultation. The patient last said: "{self._patient_said}"\nThe student now says: "{text}"')),
            timeout=ASK_TIMEOUT)
        a = d.choices.get("filler")  # no choice answer is no answer
        return a and (dict(a.probabilities) or {a.choice: 1.0})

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
        fades. Never the sound of the previous turn: neither that clip nor another take of its word; and, unless the
        kind `may_repeat`, no word said in the last WORD_GAP turns ("well" ... "you know" ... "well" sounds stuck)."""
        fresh = self._kind_of[kind].may_repeat if kind in self._kind_of else True
        takes: dict[str, Clip] = {}
        for c in self.clips:
            if c.kind == kind and (not c.says or c.seconds <= room) and (
                    fresh or not c.says or self._picks - self._word_at.get(c.says, -WORD_GAP - 1) > WORD_GAP):
                takes[c.sound] = max(takes.get(c.sound, c), c, key=lambda c: c.seconds)
        takes.pop(next((c.sound for c in self.clips if c.id == self.last), None), None)
        return list(takes.values())

    @staticmethod
    def _holds(kind: Kind, m: Moment) -> bool:
        return any(("labels" not in r or bool(m.hit & set(r["labels"])))
                   and ("openness" not in r or r["openness"][0] <= m.openness <= r["openness"][1])
                   and ("after_disclosure" not in r or r["after_disclosure"] == m.after_disclosure)
                   for r in kind.rules)

    def _freshest(self, takes: list[Clip]) -> Clip:
        """Of the clips that may play, one heard longest ago (never yet counts as longest), so that two sighs or three
        breaths take turns rather than one of them coming again and again."""
        oldest = min(self._clip_at.get(c.id, -1) for c in takes)
        return self.rng.choice([c for c in takes if self._clip_at.get(c.id, -1) == oldest])

    def allowed(self, m: Moment, room: float = LONGEST_S) -> dict[str, Kind]:
        """The kinds that may play this turn: not ruled out by `never_on`, their `min_gap` passed, not right after a
        kind of their `not_after`, a clip that fits."""
        return {k.id: k for k in self.kinds if not m.hit & k.never_on and self._takes(k.id, room)
                and self._picks - self._kind_at.get(k.id, -k.min_gap) >= k.min_gap
                and not any(self._kind_at.get(a) == self._picks - 1 for a in k.not_after)}

    def choose(self, m: Moment, answer: dict[str, float] | None, allowed: dict[str, Kind]) -> str | None:
        """The kind for this turn ("none" for no sound), before its `p`: the model's most likely allowed one (a
        `first_only` kind only when it is the most likely of all), else one drawn by the rules; None when neither
        names one."""
        if answer is not None:  # with nothing left of it (its kind just played, or does not fit), the rules pick
            weighted = {k: p * (self._kind_of[k].weight if k in self._kind_of else 1) for k, p in answer.items()}
            top = max(weighted, key=weighted.get, default=None)
            odds = {k: x for k, x in weighted.items() if (k == "none" or k in allowed) and answer[k] >= MIN_ODDS
                    and (k == top or not allowed.get(k, Kind(k)).first_only)}
            if odds:
                return max(odds, key=odds.get)
        # the rules stand in for the model, but a `first_only` kind not even for an answer that named nothing that may play
        if odds := {k.id: k.weight for k in allowed.values()
                    if m.asks and self._holds(k, m) and not (answer is not None and k.first_only)}:
            return self.rng.choices(list(odds), weights=list(odds.values()))[0]
        return None

    def pick(self, m: Moment, answer: dict[str, float] | None = None, room: float = LONGEST_S) -> Clip | None:
        """One clip for this turn, or None. With the decision model's `answer`, the kind it finds most likely (times
        the kind's `weight`) among those that may play now: the word is chosen for the turn, not drawn. Without it,
        a kind is drawn by `weight` among those whose `when` holds, and only if the turn asks something. A kind may
        not play while `never_on` holds, while it sounded fewer than `min_gap` turns ago, or when none of its clips
        may play (`_takes`). The kind is voiced with its own `p`, by one of its clips. A turn left without a sound
        gets the `usual` kind, if the case names one."""
        self._picks += 1
        allowed = self.allowed(m, room)
        kind = self.choose(m, answer, allowed)
        clip = None
        if kind not in (None, "none") and self.rng.random() < allowed[kind].p:
            clip = self._freshest(self._takes(kind, room))
        if clip is None and self.usual in allowed:
            clip = self._freshest(self._takes(self.usual, room))
        self.last = clip.id if clip else None  # a silent turn in between: the same clip may come next time
        if clip:
            self._clip_at[clip.id] = self._picks
            self._kind_at[clip.kind] = self._picks
            if clip.says:
                self._word_at[clip.says] = self._picks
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
        """More of the student's turn is transcribed. After they stopped, a transcript with more words than any pick
        knew of is asked about again."""
        self._heard = transcript
        if self._stopped is not None and not self._reacted:
            self._ask_if_more(transcript)

    def _ask_if_more(self, text: str) -> bool:
        """Ask the decision model about `text` if it has more words than the newest pick was asked about."""
        if not (self._may_ask and text.strip()) or self._model_ok is False:
            return False
        if self._asks and len(text.split()) <= len(self._asks[-1][0].split()):
            return False
        self._asks.append((text, asyncio.create_task(self._ask(text))))
        return True

    def _drop_asks(self) -> None:
        for _, t in self._asks:
            t.cancel()
        self._asks = []

    def user_stopped(self, ask: bool = True) -> None:
        """The student stopped speaking (VAD): ask the decision model now, so that its pick is there when the turn is
        confirmed. The transcript so far usually lacks the last word or two; the question says so, and the words that
        come in later are asked about again."""
        self._stopped = time.monotonic()
        self._drop_asks()
        if self._early:
            self._early.cancel()
        self._may_ask = ask
        spoke = ask and bool(self._heard.strip())
        if spoke:  # asked even while the model is failing: it says whether it is up again
            self._asks.append((self._heard, asyncio.create_task(self._ask(self._heard))))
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
        clip = self._freshest(takes)
        self._clip_at[clip.id] = self._picks
        self._reacted, self.last, self.played, self._said = True, clip.id, True, ""
        self._play(clip)
        log.info("filler played", extra={"clip": clip.id, "kind": clip.kind, "by": "unconfirmed", "at": time.time(),
                                         "seconds": round(clip.seconds, 2), "after_stop_ms": round(EARLY_S * 1000)})

    def user_speaking(self) -> None:
        for t in (self._turn, self._early):
            if t:
                t.cancel()
        self._drop_asks()
        self.fade()
        self._stopped = None
        self._heard = ""  # what was heard before belongs to earlier speech
        self.played, self._said, self._reacted, self._reply_started = False, "", False, False

    def turn_confirmed(self, case: dict, state: controller.State, last: tuple | None, labels,
                       text: str) -> asyncio.Task | None:
        """Call when the student's turn is committed, before the reply is planned. `labels` is the turn's labelling
        task; its result is used only if it is already there. Returns at once, with the task that picks and plays the
        sound, or None when the turn gets none: the task may wait WAIT_S for the decision model, the reply does not."""
        asks, self._asks, self._heard = self._asks, [], ""
        there = labels is not None and labels.done() and not labels.cancelled() and labels.exception() is None
        m = self.moment(case, state, last, labels.result()["labels"] if there else None, text)
        since = None if self._stopped is None else time.monotonic() - self._stopped  # since the student stopped
        why = ("already reacted" if self._reacted else "reply on its way" if self._reply_started
               else "confirmed late" if since is None or REPLY_S - since < MIN_ROOM_S
               else "never on this turn" if m.hit & self.never_on else None)
        self._reacted = True
        if why:
            for _, t in asks:
                t.cancel()
            if not self.played:  # a turn without a sound: the last clip may come again
                self.last = None
            log.info("no filler", extra={"why": why, "after_stop_ms": since and round(since * 1000)})
            return None
        self._asks = asks
        again = self._ask_if_more(text)  # words no pick knew of: asked once more, with the whole turn
        asks, self._asks = self._asks, []
        self._turn = asyncio.create_task(self._react(m, asks, since, again))
        return self._turn

    async def _react(self, m: Moment, asks: list[tuple[str, asyncio.Task]], since: float, again: bool = False) -> None:
        """Pick and play: the newest pick, waited for WAIT_S (REASK_S when it was asked only now, at confirmation),
        else the newest earlier one that is there, else the rules."""
        answer, t0, on = None, time.monotonic(), None
        newest = asks[-1][1] if asks else None
        self._unanswered = newest  # held, so that a pick that comes too late still lands and says whether the model is up
        if newest and (newest.done() or self._model_ok is not False):  # a model that is failing is not waited for
            with contextlib.suppress(TimeoutError, asyncio.CancelledError):
                answer = await asyncio.wait_for(asyncio.shield(newest), REASK_S if again else WAIT_S)
            on = asks[-1][0] if answer is not None else None
        for text, t in reversed(asks[:-1]):
            if answer is not None:
                break
            if t.done() and not t.cancelled() and t.result() is not None:
                answer, on = t.result(), text
        waited = time.monotonic() - t0
        room = REPLY_S - since - waited  # seconds left before the reply, roughly
        times = {"after_stop_ms": round(since * 1000), "waited_ms": round(waited * 1000), "room_ms": round(room * 1000),
                 "asks": len(asks), "on_words": len(on.split()) if on else None}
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
        await self._source.wait_for_playout()
        self._ended = time.monotonic()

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

    async def reply_audio(self) -> None:
        """Await with the reply's first audio frame, before it is played: no sound comes after it. A clip still
        playing is heard to its end, then GAP_S of silence, so the patient never cuts his own breath short. Waits no
        longer than what is left of the clip, with a little to spare for the audio queue."""
        self._reply_started = True
        if self.playing:
            left = (len(self._pcm) // 2 - self._at) / self.sample_rate + 0.3  # 0.1 s queue, and a margin
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(asyncio.wait({self._task}), left)
        if self._ended and (rest := GAP_S - (time.monotonic() - self._ended)) > 0:
            await asyncio.sleep(rest)

    def _trim(self, buf: str, done: bool) -> str | None:
        """The start of the reply without the opening voice tags that are a sound or a pause (`_SOUND`) and, after a
        spoken clip, without an opening "um", the clip's own word, or its words (or the same in other words,
        `SAME_AS`) and the pause after them. None while more text is needed to tell."""
        tags = _TAGS.findall(_LEAD.match(buf).group())
        rest, word = buf[_LEAD.match(buf).end():], ""
        if rest.startswith("[") and not done and len(rest) <= _TAG_MAX:
            return None  # a tag still being written
        if self._said and (" " in self._said or self._said in SAME_AS):
            said = (self._said, *SAME_AS.get(self._said, ()))
            low = rest.lower().replace("’", "'")
            if not done and any(w.startswith(low.strip()) or (low.startswith(w) and not low[len(w):].strip(" .,…!?—–"))
                                for w in said):
                return None  # the words, or the pause after them, may still be growing
            for w in said:
                if (m := _phrase(w).match(rest)) and m.end() < len(rest):  # never trimmed to nothing
                    word, rest = rest[:m.end()], rest[m.end():]
                    break
        if self._said and not word and (m := _WORD.match(rest)):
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
