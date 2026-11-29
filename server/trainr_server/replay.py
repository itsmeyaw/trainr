"""The patient's state at any turn of a stored Interview, rebuilt by running the agent's own controller again.

The agent posts every turn with the labels it acted on (api.add_turn), and `controller.step` is pure, so walking the
stored turns in order gives back each step's state and guidance. Drills start from it (drills.py); a debrief of what
moved the patient can read it too. Turns are ordered by `Turn.id`: a student turn's own times are often missing.
"""

from __future__ import annotations

import copy
import sys
from dataclasses import dataclass, field

from . import config

try:
    from trainr_agent import controller
except ImportError:  # the agent's package sits next to the server's (server/Dockerfile copies controller.py)
    sys.path.insert(0, str(config.REPO / "agent"))
    from trainr_agent import controller

ALL_LABELS = len(controller.TOPICS) + len(controller.MANNER)  # the labels service answers every question
CUT_IN = 1.0  # as agent/trainr_agent/main.py: a reply talked over within its first second was the patient cutting in


def cut_short(t: dict) -> bool:
    """The student cut this reply off, by the agent's rule: talked over at least CUT_IN after its words began (a reply
    that opened with a breath or a sigh stores how long that took)."""
    if not t["interrupted"] or t["t_start"] is None or t["t_end"] is None:
        return False
    return t["t_end"] - t["t_start"] - ((t.get("metrics") or {}).get("content_s") or 0) >= CUT_IN


def said(case: dict, cue: str | None, t: dict) -> bool:
    """Whether this reply got the cue's line out, as the agent checks it before it stores the cue on the turn."""
    return bool(cue) and controller.line_spoken(case, cue, t["text"] or "")


def as_dict(t) -> dict:
    """A Turn row, or a dict shaped like one."""
    if isinstance(t, dict):
        return t
    return {k: getattr(t, k) for k in ("id", "speaker", "text", "played_text", "t_start", "t_end", "interrupted",
                                       "cues", "labels", "revealed", "metrics")}


@dataclass
class Step:
    """One student turn and the patient's reply to it."""
    student: dict
    before: dict  # State.to_dict() before this turn
    after: dict
    cue: str | None
    revealed: list[str]
    interrupted: bool  # the student had talked over the patient's previous reply
    fallback: bool  # labelled by the keyword fallback, not the Decisions API
    patient: list[dict] = field(default_factory=list)


@dataclass
class Walk:
    start: dict  # the state before the first turn
    lead: list[dict]  # patient turns before the first student turn (a Drill's opening line)
    steps: list[Step]
    lead_guidance: tuple[str | None, list[str]] | None = None  # the cue and facts the opening line carries
    end: dict | None = None  # the state after the last reply: a cue whose line did not come is owed from then on

    @property
    def state(self) -> dict:
        return self.end if self.end is not None else self.start


def walk(case: dict, turns, start: dict | None = None, lead_guidance: tuple[str | None, list[str]] | None = None,
         difficulty: str = "normal") -> Walk:
    """Run the controller over the stored turns. `start` is a stored state to begin from (a Drill); `lead_guidance` is
    the cue and facts its opening line carries; `difficulty` is the Session's when it starts fresh."""
    turns = [as_dict(t) for t in turns]
    st = controller.State.from_dict(start) if start else controller.State(difficulty=difficulty)
    w = Walk(start=st.to_dict(), lead=[], steps=[], lead_guidance=lead_guidance)
    pending = False
    for t in turns:
        if t["speaker"] == "patient":
            pending = pending or cut_short(t)
            (w.steps[-1].patient if w.steps else w.lead).append(t)
            cue = w.steps[-1].cue if w.steps else lead_guidance[0] if lead_guidance else None
            if cue and not said(case, cue, t):  # as the agent's _item: the line did not come, so the cue is owed
                controller.cut_off(st, cue)
            continue
        before = st.to_dict()
        labels = t["labels"] or {}
        g = controller.step(case, st, labels, t["text"] or "", pending)
        w.steps.append(Step(t, before, copy.deepcopy(st.to_dict()), g.cue, g.revealed, pending, len(labels) < ALL_LABELS))
        pending = False
    w.end = st.to_dict()
    return w


def problems(case: dict, w: Walk, stored_state: dict | None) -> list[str]:
    """Why this walk may not be what the agent had: a different final state, or a patient turn whose cue or facts differ
    from the guidance the replay gives. Empty when the replay is exact."""
    out = []
    if stored_state is not None and stored_state != w.state:
        out.append("the replayed state differs from the agent's last state")
    guidance = w.lead_guidance
    for p in w.lead:
        if guidance and (p["cues"] or []) != ([guidance[0]] if said(case, guidance[0], p) else []):
            out.append(f"turn {p['id']}: cue differs from the opening's")
    for s in w.steps:
        for p in s.patient:
            if (p["cues"] or []) != ([s.cue] if said(case, s.cue, p) else []) or sorted(p["revealed"] or []) != sorted(s.revealed):
                out.append(f"turn {p['id']}: cue or facts differ from the replay")
    return out


def outcome(case: dict, steps: list[Step], start: dict, until: float | None = None) -> dict:
    """What the patient did over these steps, from `start`: facts told (only from replies that were not cut off, with
    the patient's own words), locked facts that opened, openness before and after. `until` stops at the first reply
    that began after that time (agent clock)."""
    facts = {f["id"]: f for f in case["facts"]}
    known = set(start["revealed"])
    told, used, last = [], [], None
    for s in steps:
        first = next((p["t_start"] for p in s.patient if p["t_start"] is not None), None)
        if until is not None and first is not None and first > until:
            break
        used.append(s)
        last = s.after
        for p in s.patient:
            if p["interrupted"]:
                continue
            for fid in p["revealed"] or []:
                if fid not in known and fid in facts:
                    known.add(fid)
                    told.append({"id": fid, "text": facts[fid]["text"], "line": p["text"]})
    end = last or start
    return {"told": told, "opened": sorted(set(end["unlocked"]) - set(start["unlocked"])),
            "openness": [start["openness"], end["openness"]], "student_turns": len(used),
            "fallback": sum(s.fallback for s in used)}
