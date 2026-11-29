"""What the page's photo figure should show, as messages on the data topic trainr.avatar.

The figure's continuous signals and habits start at the case's `patient_agent.avatar_signals` and `avatar_habits`
(web/src/lib/avatar/avatar.js, served by server/trainr_server/cases.py). Those are the patient at a normal interview's
starting openness. `patient_agent.avatar_open` gives the figure at openness 3: more eye contact, more expression, more
movement. In between the values move in a straight line, and openness 0 lies as far below the start as 2 lies above
it. A Student who listens sees it land on the patient's face; one who interrupts sees the face close again. Below
that, moments: one-off behaviours sent when something happens (a reaction to the student, a sound, a hard line).

Only what is seen is sent, never a finding or an emotion word (docs/live-patient-direction.md 2.5). The page clamps
each signal to its range and ignores keys and behaviours it does not know. EVERY NUMBER IS A STARTING VALUE FOR A
MENTOR TO CHECK."""

from __future__ import annotations

from trainr_agent.controller import State

TOPIC = "trainr.avatar"
START = 1  # the openness the case's avatar_signals describe: a normal interview's start (controller.DIFFICULTY)
TOP = 3  # the openness avatar_open describes
GLIDE_S = 6.0  # the page moves the face to the new values over this long: a change of manner, not a twitch


def _at(start: dict, top: dict, openness: int) -> dict:
    x = (openness - START) / (TOP - START)
    return {k: round(start.get(k, 0.0) + (v - start.get(k, 0.0)) * x, 3) for k, v in top.items()}


def message(case: dict, openness: int, turn: int, glide: float = GLIDE_S) -> dict | None:
    """The figure at this openness: `{"type": "avatar", "signals", "habits", "glide", "turn"}`, or None for a case
    without avatar_open. Only the signals and habits avatar_open names move; habits never fall below zero."""
    agent = case.get("patient_agent", {})
    top = agent.get("avatar_open")
    if not top or not agent.get("avatar_frames"):
        return None
    habits = agent.get("avatar_habits") or {}
    return {
        "type": "avatar",
        "signals": _at(agent.get("avatar_signals") or {}, top.get("signals") or {}, openness),
        "habits": {**habits, **{k: max(0.0, v) for k, v in _at(habits, top.get("habits") or {}, openness).items()}},
        "glide": glide,
        "turn": turn,
    }


def at_start(case: dict, state: State) -> dict | None:
    """The figure as the interview begins, when the difficulty starts him more or less open than avatar_signals (easy,
    hard), or None. At once, not glided: nothing has happened yet."""
    return message(case, state.openness, state.turn, glide=0.0) if state.openness != START else None


def on_step(case: dict, before: int, after: State) -> dict | None:
    """The message to send after a controller step, or None when openness did not change."""
    return message(case, after.openness, after.turn) if after.openness != before else None


# --- Moments: one behaviour (BEHAVIOURS in web/src/lib/avatar/avatar.js) the figure plays once, as
# {"type": "avatar_moment", "name", "turn", "reason", "at"}. A behaviour that means something comes only from an event
# like the ones below, never by chance: a random sigh while the patient says he is fine reads as a fault. `at` says when
# the page plays it: "now", "voice_start" (when the patient's voice next starts) or "voice_end" (when it next stops).
# The same message is posted with the patient's turn, so graders know what the face showed.

REACT_AT = 0.7  # the reaction Jev picks must be at least this sure: measured 93 % right, 3 % wrong (avatar_reactions.yaml)
COOLDOWN_S = 6.0  # at least this long between two chosen moments, and after a sound's, so the face does not twitch
# How the student's turn lands on his face before he answers. Asked in the labels' own call (main.py), so it adds no
# call; measured +2 ms (scripts/check_avatar_reactions.py). Criteria name what is seen, not a finding.
REACTION = {"type": "choice", "instructions": (
    "A depressed patient, Jordan, is being interviewed. How does his face react, just before he answers, to what the "
    "student just said? Pick the one that fits best; most turns call for none."), "criteria": {
    "none": "An ordinary question or remark: no visible reaction beyond listening.",
    "nod": "The student accurately reflects or acknowledges what he said or feels: he gives a small nod.",
    "look_up_hold": "The student's words make him feel understood: he looks up and holds eye contact.",
    "lips_press": "The student fires several questions at once or cuts him off: he presses his lips together.",
    "look_down": ("The student asks about something painful (suicidal thoughts, self-harm, feeling worthless or hopeless), "
                  "or goes straight past what he just said: he looks down."),
    "look_away": "The student brushes off or plays down what he said, or reassures or advises too early: he looks away.",
    "held_smile": "The student makes a warm or light remark about someone or something he cares about: a brief, held-back smile.",
}}
SMILE_FROM = 2  # openness from which the held-back smile shows: a guarded patient does not smile at a remark

# A sound and the face that goes with it. Filler clips by name (scenarios/cases/fillers: a name's stem before "_" or a
# digit), the onset clips (main.ONSETS) and the voice tags that open a reply (voice.py). Irritated and angry lines are
# acted out by their Cue's own moment, so [annoyed] and [angry] are not here.
SOUNDS = {
    "sigh": "sigh", "exhale": "sigh", "[sighs]": "sigh",
    "dunno": "look_down",
    "think": "look_away", "lets_see": "look_away", "[sheepishly]": "look_away", "[nervously]": "look_away",
    "[pause]": "blank_stare",
    "[crying]": "tears_well",
}
# Cue emotions the figure acts out with the line that carries them, as its words start (MOMENTS in avatar.js).
CUE_MOMENTS = {"irritability": "flare_then_drop", "anger": "glare_then_down"}
# After a line that told something hard (a feelings, risk or concern Cue), he looks down when he has said it.
AFTER_LINE = "look_down"
# After his saddest line he fights tears (lips pressed, looking down): the only tears in an interview, as that Cue is
# said once, and held back rather than cried, as a low-mood man who feels ashamed would.
AFTER_EMOTION = {"sadness": "holds_back_tears"}
AFTER_CUES = {"emotional", "risk", "concern"}
AFTER_EMOTIONS = {"irritability", "anger"}  # those Cues' own moment ends with the look down already


def probs(answer) -> dict[str, float] | None:
    """Jev's answer to a choice question as {option: probability}, or None when there is none."""
    if answer is None:
        return None
    return dict(answer.probabilities) if answer.probabilities else {answer.choice: 1.0}


def reaction(probs: dict[str, float] | None, labels: dict[str, float], openness: int) -> str | None:
    """The behaviour for how the student's turn lands, from Jev's answer to REACTION, or None. `probs` is None when the
    labels came from the keyword fallback, which cannot tell manner."""
    if not probs:
        return None
    top = max(probs, key=probs.get)
    if top == "none" or probs[top] < REACT_AT:
        return None  # unsure
    # not gated on the label asks_patient: advice and reassurance do not count as asking, and they are what he looks
    # away from (it dropped 3 of 5 brushed-off turns)
    if top == "held_smile" and openness < SMILE_FROM:
        return None
    return top


def for_sound(name: str) -> str | None:
    """The behaviour that goes with a sound: a filler clip's name ("sigh_deep", "dunno") or a voice tag ("[sighs]")."""
    if name.startswith("["):
        return SOUNDS.get(name)
    stem = name.split(".")[0].rstrip("0123456789_")
    return SOUNDS.get(stem) or SOUNDS.get(stem.split("_")[0])


def after_line(case: dict, cue: str | None) -> str | None:
    """The behaviour after the reply carrying this Cue, or None."""
    c = next((c for c in case.get("cues", []) if c.get("id") == cue), None)
    if not c or c.get("type") not in AFTER_CUES or c.get("emotion") in AFTER_EMOTIONS:
        return None
    return AFTER_EMOTION.get(c.get("emotion"), AFTER_LINE)


class Moments:
    """Sends moments. A reaction is gated: one per student turn, and none within COOLDOWN_S of the last moment, so the
    face does not twitch; one that is too late is dropped, never queued. A sound's or a line's moment always goes (the
    sound plays anyway, and a sigh heard with a still face looks wrong), unless the same one just went."""

    def __init__(self, send, clock):
        self.send, self.clock = send, clock
        self.sent: list[dict] = []  # moments sent and not yet in a turn's record
        self._last = (-1e9, None)  # when the last moment went, and its name
        self._turn = None  # the student turn of the last reaction

    def __call__(self, name: str | None, turn: int, reason: str, at: str = "now", *, gated: bool = True) -> dict | None:
        if not name:
            return None
        now, (then, last) = self.clock(), self._last
        if gated and (turn == self._turn or now - then < COOLDOWN_S):
            return None
        if not gated and name == last and now - then < COOLDOWN_S / 2:
            return None  # an onset sigh and the [sighs] that opens the words: one sigh
        if gated:
            self._turn = turn
        self._last = (now, name)
        msg = {"type": "avatar_moment", "name": name, "turn": turn, "reason": reason, "at": at}
        self.sent.append(msg)
        self.send(msg)
        return msg

    def take(self, turn: int) -> list[dict]:
        """The moments sent for this turn, taken once, for the turn's record."""
        mine = [m for m in self.sent if m["turn"] == turn]
        self.sent = [m for m in self.sent if m["turn"] != turn]
        return mine
