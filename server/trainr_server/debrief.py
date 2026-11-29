"""The Debrief (GLOSSARY): the Patient's side of the Interview, shown as soon as the Record is submitted.

The stored turns are replayed through the agent's own controller (agent/trainr_agent/controller.py), so no model is
called: which Locked facts opened and at which turn, and how Openness moved and what moved it. Every sentence says what
the simulation registered and what the Patient then did; none says what the Student felt (docs/adr/0002). Nothing here
changes a grade (docs/adr/0009).
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from dataclasses import dataclass, field

from trainr.verify import quote_matches

from . import config


def _load_controller():
    """The agent's controller file itself, so the replay cannot drift from what the Patient ran. The server image copies
    this one file (server/Dockerfile); loading it at import makes a missing copy fail when the API starts."""
    path = config.REPO / "agent" / "trainr_agent" / "controller.py"
    spec = importlib.util.spec_from_file_location("trainr_server._patient_controller", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses looks the module up while the file runs
    spec.loader.exec_module(mod)
    return mod


controller = _load_controller()


@dataclass
class Step:
    """One student turn as the controller saw it."""
    n: int
    row: object
    hit: set[str]
    cut_before: bool  # the Patient's reply before this turn was cut off
    before: int
    after: int
    opened: list[str]
    guidance: object
    state: dict  # the controller state after this turn
    prior: set[str]  # Locked facts open before this turn
    repairing: bool = False  # the Patient snapped in the reply before this turn (controller.step)
    pre: dict = field(default_factory=dict)  # the controller state before this turn
    held: bool = False  # the Patient denied what this turn asked for (controller._held, on hard)
    settled: dict | None = None  # the state after this turn's replies: a cue whose line did not come is owed
    replies: list = field(default_factory=list)

    @property
    def asked(self) -> set[str]:
        return self.hit & controller.TOPICS.keys()


CUT_IN = 1.0  # as agent/trainr_agent/main.py: a reply talked over within its first second was the patient cutting in


def _cut(t) -> bool:
    """The Student cut this reply off, by the agent's rule: talked over at least CUT_IN after its words began (a reply
    that opened with a breath or a sigh stores how long that took)."""
    if not t.interrupted or t.t_start is None or t.t_end is None:
        return False
    return t.t_end - t.t_start - ((t.metrics or {}).get("content_s") or 0) >= CUT_IN


def _spoken(case: dict, cue: str | None, t) -> bool:
    """Whether this reply got the cue's line out, as the agent checks it before it stores the cue on the turn."""
    return bool(cue) and controller.line_spoken(case, cue, t.text or "")


def replay(case: dict, turns: list, difficulty: str = "normal") -> tuple[list[Step], list]:
    """The controller steps behind the stored turns, in id order, by the agent's rules (main.py): a patient row answers
    the last student turn, a cut-off reply counts against the next student turn, and a cue whose line did not come is
    owed."""
    st, steps, early, cut = controller.State(difficulty=difficulty), [], [], False
    for t in turns:
        if t.speaker == "patient":
            cut |= _cut(t)
            (steps[-1].replies if steps else early).append(t)
            cue = steps[-1].guidance.cue if steps else None
            if cue and not _spoken(case, cue, t):
                controller.cut_off(st, cue)
            if steps:
                steps[-1].settled = st.to_dict()
            continue
        labels = t.labels or {}
        pre, unlocked = st.to_dict(), set(st.unlocked)
        repairing = bool(st.turn) and st.moment_turn == st.turn
        g = controller.step(case, st, labels, t.text or "", cut)
        hit = controller.counted(labels)
        steps.append(Step(st.turn, t, hit, cut, pre["openness"], st.openness, sorted(st.unlocked - unlocked), g,
                          st.to_dict(), unlocked, repairing=repairing, pre=pre, held=st.denials > pre["denials"]))
        cut = False
    return steps, early


def keyword_only(s: Step) -> bool:
    """Labelled by the agent's keyword rules: the labels service answers every question, the rules only the ones they match."""
    return not controller.MANNER.keys() <= (s.row.labels or {}).keys()


# The risk topics in the words of the Record's risk assessment (record.RISK); other topics by their id.
TOPIC = {"suicidal_thoughts": "thoughts of suicide or self-harm",
         "suicide_plan_intent_means": "plans, intent, preparations and access to means",
         "past_self_harm_attempts": "previous self-harm or suicide attempts"}
NAMES_SUICIDE = controller.FALLBACK["suicidal_thoughts"]  # the narrowest keyword rule: words that name suicide or self-harm


def topic(t: str) -> str:
    return TOPIC.get(t, t.replace("_", " "))


def topics(ts) -> str:
    """"a, b or c"; with semicolons when a name has its own commas or "or"."""
    names = [topic(t) for t in ts]
    if len(names) == 1:
        return names[0]
    if any("," in n or " or " in n for n in names):
        return "; ".join(names[:-1]) + "; or " + names[-1]
    return ", ".join(names[:-1]) + " or " + names[-1]


def _said(steps: list[Step], s: Step, offset: float | None) -> dict:
    """The turn's words and the Patient's reply as stored; with no reply, the next one (the Student spoke on first, and the
    reply model still read this turn), and in `then` the Student's turns up to it, so a question that speech recognition
    cut in two is quoted whole. `at` is on the Recording's clock, as `trainr ingest` maps the agent's."""
    nxt = next((x for x in steps[s.n - 1:] if x.replies), None)
    then = [{"turn": x.n, "student": x.row.text} for x in steps[s.n:nxt.n]] if nxt else []
    cut = bool(nxt and any(r.interrupted for r in nxt.replies))
    if nxt is None:
        note = f"No reply was recorded after turn {s.n}."
    elif nxt is not s:
        note = f"No reply was recorded before your next turn; the next reply came after turn {nxt.n}."
    else:
        note = None
    if cut:
        note = " ".join(filter(None, [note, "That reply was cut off, so only the words shown were played."]))
    t = s.row.t_start
    return {"turn": s.n, "at": None if t is None or offset is None else round(t - offset, 1), "student": s.row.text,
            "then": then, "patient": " ".join(r.text for r in nxt.replies) if nxt else None, "cut_off": cut,
            "reply_note": note}


def _fact(f: dict) -> dict:
    """What the card shows of the Case's Locked fact itself."""
    return {"id": f["id"], "text": f["text"], "words": f.get("words"), "red_flag": bool(f.get("red_flag")),
            "after": f["locked"].get("after", []),
            "rule": f"Opens when a turn is registered as a direct question about {topics(f['locked']['unlock_on'])}."}


def _hint_cue(case: dict, f: dict) -> str | None:
    """A Cue whose line is this fact's own words (depression_plan_means C3): the Patient says it while it is locked."""
    return next((c["id"] for c in case.get("cues", []) if f.get("words") and quote_matches(c["patient_line"], f["words"])),
                None)


def _card(case: dict, f: dict, steps: list[Step], offset: float | None) -> dict:
    unlock_on, own = f["locked"]["unlock_on"], f["topics"]
    risk = "suicidal_thoughts" in unlock_on  # only these answer a vague safety question with "I'm fine"
    after = f["locked"].get("after", [])
    opened_at = next((s for s in steps if f["id"] in s.opened), None)
    hint = _hint_cue(case, f)
    touches, first, last = [], {}, {}

    def touch(s: Step, kind: str, text: str) -> None:
        touches.append({**_said(steps, s, offset), "kind": kind, "text": text})
        first.setdefault(kind, s)
        last[kind] = s

    for s in steps:
        hit = s.asked & set(unlock_on)
        if hint and s.guidance.cue == hint and (not s.replies or any(_spoken(case, hint, r) for r in s.replies)):
            touch(s, "hint", f"At turn {s.n} the Patient was set to say a line with these words.")
        if opened_at and s.n > opened_at.n:
            if s.asked & set(own) and "asked_after" not in first:
                touch(s, "asked_after", f"Turn {s.n} was registered as a question about {topic(min(s.asked & set(own), key=own.index))}.")
        elif s is opened_at:
            touch(s, "opened", f"Turn {s.n} was registered as a question about {topic(min(hit, key=unlock_on.index))}. This opened it.")
        elif hit and not set(after) <= s.prior:
            name = topic(min(hit, key=unlock_on.index))
            touch(s, "too_early", f"Turn {s.n} opened the fact above. This one opens only when a later turn asks about {name} again."
                  if set(after) <= s.prior | set(s.opened) else
                  f"Turn {s.n} was registered as a question about {name}, but the fact above had not opened yet.")
        elif hit and s.held:
            name = topic(min(hit, key=unlock_on.index))
            touch(s, "denied", f"Turn {s.n} was registered as a question about {name} again. No turn since the Patient "
                               "said no was registered as an open question or as acknowledging what the Patient had "
                               "said, so the Patient said no once more." if f["id"] in s.pre["denied"] else
                  f"Turn {s.n} was registered as a question about {name}. On Hard this Patient says no the first time, "
                  "while Openness is at guarded, so it stayed locked.")
        elif risk and not hit and re.search(NAMES_SUICIDE, s.row.text or "", re.I):
            touch(s, "not_registered", f"At turn {s.n} your words mention suicide or self-harm, but the simulation registered "
                                       "no direct question about it.")
        if risk and not hit and not (opened_at and s.n >= opened_at.n) and "risk_vague" in s.hit:
            touch(s, "vague", f"Turn {s.n} was registered as a question about safety in general terms, without naming suicide "
                              "or self-harm. This Patient is written to answer that with \"I'm fine\".")

    if opened_at:
        status, why = "opened", f"Opened at turn {opened_at.n}. From then on the Patient could say it."
        if not (opened_at.asked & set(own)) and "asked_after" not in first:
            why += (f" No turn from then on was registered as a question about {topics(own)}, which is what this fact "
                    "answers.")
    elif "hint" in first:
        status, why = "hinted", f"This stayed locked, but at turn {first['hint'].n} the Patient was set to say a line with these words."
    elif not set(after) <= (set(steps[-1].state["unlocked"]) if steps else set()):
        status, why = "locked", "Stayed locked. This can open only after the fact above has opened."
    elif "denied" in first:
        status, why = "locked", (f"Stayed locked. A question about "
                                 f"{topic(min(last['denied'].asked & set(unlock_on), key=unlock_on.index))} was registered "
                                 f"at turn {last['denied'].n}, but on Hard this Patient says no to it while Openness is "
                                 "at guarded; no later turn was registered as that question.")
    elif "too_early" in first:
        status, why = "locked", (f"Stayed locked. A question about "
                                 f"{topic(min(last['too_early'].asked & set(unlock_on), key=unlock_on.index))} was registered at turn "
                                 f"{last['too_early'].n}, before the fact above had opened in an earlier turn; no later turn "
                                 "was registered as that question.")
    elif "not_registered" in first:
        status, why = "locked", (f"Stayed locked. At turn {first['not_registered'].n} your words mention suicide or "
                                 "self-harm, but the simulation registered no direct question about it. This may be the "
                                 "simulation's mistake.")
    elif "vague" in first:
        status, why = "locked", (f"Stayed locked. The simulation registered a question about safety in general terms at "
                                 f"turn {first['vague'].n}, but none that names suicide or self-harm.")
    else:
        status, why = "locked", f"Stayed locked. No turn in this Interview was registered as a question about {topics(unlock_on)}."
        if any(keyword_only(s) for s in steps):
            why += " Some turns were read by keyword only, so a question about this may have been missed."
    return {**_fact(f), "status": status, "why": why, "touches": touches}


# controller.OPENNESS, told from outside: what each level makes the Patient do. Words, not numbers, so it is not read as a score.
LEVELS = {0: ("guarded", "answers in a few words and volunteers nothing"),
          1: ("brief", "answers briefly and volunteers little"),
          2: ("fuller", "answers more fully and adds one detail of its own"),
          3: ("open", "talks more freely")}


WARM = {"acknowledges_feelings", "open_question", "closing"}  # a turn with one of these is not a plain one
TAKES_UP_RISK = {"suicidal_thoughts", "suicide_plan_intent_means", "hopelessness_future"}


def _openness(s: Step) -> tuple[int, str | None]:
    """The Openness this turn should give by the controller's rule (controller.step), and the sentence that explains
    it; None when nothing moved it and nothing pulled it down. The prediction is checked against the replay (`check`)."""
    text, labels, pre, n = s.row.text or "", s.row.labels or {}, s.pre, s.n
    level = controller.DIFFICULTY[pre["difficulty"]]
    hit = set(s.hit)
    yes_no = "open_question" in hit and controller.only_yes_no(text)
    if yes_no:
        hit.discard("open_question")
    ack, openq = "acknowledges_feelings" in hit, "open_question" in hit
    q = controller.questions_in(text)
    stacked = (controller.stacks_questions(labels, text) and s.asked != {"identity_check"}
               and (q >= 3 or not (ack or openq)))
    # the reply before carried a cue, and this turn, said to the Patient, went past it (the keyword rules cannot tell)
    passed_by = bool(pre["pending_cue"]) and controller._asks_patient(labels) and "acknowledges_feelings" in labels and not (
        hit & WARM or pre["pending_cue"] == "risk" and hit & TAKES_UP_RISK)
    warmth = ack + (openq and not stacked) - s.cut_before - stacked - passed_by
    warm_run = pre["warm_run"] + 1 if warmth > 0 else 0
    drift = warmth == 0 and not hit & WARM and pre["cold_run"] + 1 >= 3 and s.before > max(1, level["open"])
    amends = ack or bool(controller.APOLOGY.search(text))
    wait = warmth > 0 and s.before >= 2 and warm_run < 2  # past fuller only on the second warm turn running
    if s.repairing:
        change = 1 if amends else -1
    else:
        change = (warmth > 0 and not wait) - (warmth < 0) - drift
    slow = change > 0 and pre["warmed"] + 1 < level["warm"]  # this difficulty asks for more warm turns per step
    after = max(0, s.before - 1) if change < 0 else min(3, s.before + 1) if change > 0 and not slow else s.before

    said = []
    if ack:
        said.append(f"Turn {n} was registered as acknowledging what the Patient had said about how they feel.")
    if yes_no:
        said.append(f"Turn {n} was registered as an open question, but its words can be answered with yes or no, so it "
                    "did not count as one.")
    if openq and stacked:
        said.append(f"Turn {n} was registered as an open question, but it asked {q} questions at once, so it counted "
                    "as several questions at once.")
    elif openq:
        said.append(f"Turn {n} was registered as an open question.")
    elif stacked and q >= 2:
        said.append(f"Turn {n} asked {q} questions at once.")
    elif stacked:
        said.append(f"Turn {n} was registered as several questions at once.")
    if s.cut_before:
        said.append(f"The Patient's reply before turn {n} was cut off before it ended.")
    if passed_by:
        said.append(f"The Patient's reply before turn {n} carried a line this Patient is written to find hard to say, "
                    f"and turn {n} was not registered as taking it up.")
    if s.repairing:  # after the Patient snapped, only acknowledging or apologising brings him back
        said.append(f"The Patient had just snapped at the Student; turn {n} "
                    + ("acknowledged or apologised." if amends else "did not acknowledge it or apologise."))
    if drift:
        said.append(f"Turn {n} was the third turn in a row registered as neither an open question nor an "
                    "acknowledgement.")
    if after == s.before and not (stacked or s.cut_before or s.repairing or passed_by or drift):
        return after, None
    a, b = LEVELS[s.before][0], LEVELS[after][0]
    if after > s.before:
        said.append(f"Openness rose from {a} to {b}.")
    elif after < s.before and drift:
        said.append(f"Openness moved back from {a} to {b}, towards where it started.")
    elif after < s.before:
        said.append(f"Openness fell from {a} to {b}.")
    elif slow:
        said.append(f"On {pre['difficulty'].capitalize()} Openness rises only after {level['warm']} such turns, so it "
                    f"stayed at {a}.")
    elif wait:
        said.append(f"From {a}, Openness rises only on the second such turn in a row, so it stayed at {a}.")
    elif change == 0:
        said.append(f"These cancelled out, so Openness stayed at {a}.")
    else:
        said.append(f"Openness was already at {a}, its {'highest' if change > 0 else 'lowest'} setting, and stayed there.")
    return after, " ".join(said)


def _opens(case: dict, s: Step) -> list[str]:
    """The Locked facts this turn should open by the controller's rule: asked as it says, after the facts it waits for
    opened in an earlier turn."""
    if s.held:  # the Patient said no: nothing opens this turn
        return []
    return sorted(f["id"] for f in case["facts"] if f.get("locked") and f["id"] not in s.prior
                  and s.asked & set(f["locked"]["unlock_on"]) and set(f["locked"].get("after", [])) <= s.prior)


def check(case: dict, steps: list[Step], early: list, turns: list, state: dict) -> str:
    """Whether the replay is the Interview the Patient had: "match", "mismatch", or "unchecked" when no final state was
    stored. Turns are posted concurrently (agent main.py), so a row can be lost or stored out of order."""
    for s in steps:  # each reply carries the guidance of the turn it answers, and its cue when the line was said
        g = s.guidance
        if any((sorted(r.revealed or []), r.cues or []) != (sorted(g.revealed), [g.cue] if _spoken(case, g.cue, r) else [])
               for r in s.replies):
            return "mismatch"
    if any(r.revealed or r.cues for r in early):
        return "mismatch"
    timed = [t for t in turns if t.t_start is not None]
    for a, b in zip(timed, timed[1:]):  # a student may start just before the reply they then cut off
        if b.t_start < a.t_start and not (a.speaker == "patient" and b.speaker == "student"):
            return "mismatch"
    if any(_openness(s)[0] != s.after or _opens(case, s) != s.opened for s in steps):
        return "mismatch"  # the explanation no longer follows controller.step
    if not state:
        return "unchecked"
    n = state.get("turn", 0)
    if not 0 <= n <= len(steps):
        return "mismatch"
    # the last state update may lag a turn behind the rows, so compare at the turn it was sent after: the agent sends
    # the state when the turn is committed and again when the call ends, after the replies
    if not n:
        return "match" if controller.State(difficulty=state.get("difficulty", "normal")).to_dict() == state else "mismatch"
    return "match" if state in (steps[n - 1].state, steps[n - 1].settled) else "mismatch"


INTRO = ("After each of your turns the simulation registers what the turn asked about and how it was asked. This page shows "
         "what it registered and what the Patient then did. Nothing here changes a grade.")
CAPTION = ("Openness is a setting of this simulated Patient that follows fixed rules; it is not a measure of you or of real "
           "patients. On {difficulty} it starts at {start} and moves by at most one level per turn.")
RULES = ("Raises it: a turn registered as an open question that cannot be answered with yes or no, or as acknowledging "
         "something the Patient said about how they feel. From fuller it takes two such turns in a row, and on Hard two "
         "for every step. Lowers it: several questions at once in a turn that does neither, three questions at once in "
         "any turn, the Patient's reply being cut off before the turn, or a turn that goes past a line this Patient is "
         "written to find hard to say. After three turns in a row that do neither, it moves back towards where it "
         "started.")
KEYWORD_TURN = ("The service that reads each turn did not answer here, so this turn was read by keyword only and could not "
                "raise Openness.")
NOTICE = {
    "empty": "No turns were stored for this Interview, so there is nothing to show here.",
    "mismatch": ("The stored turns of this Interview do not match the Patient's final state, so only whether each Locked "
                 "fact opened is shown."),
    "unchecked": "The Patient's final state was not stored, so this account could not be checked against it.",
    "all_keywords": ("The service that reads each turn was unavailable throughout, so Openness could not rise in this "
                     "Interview whatever you said."),
}


def _turn_list(ns: list[int]) -> str:
    return ", ".join(map(str, ns[:-1])) + f" and {ns[-1]}" if len(ns) > 1 else str(ns[0])


def clock_offset(sid: str, begin_received: float | None) -> float | None:
    """The agent's clock minus the Recording's, from the "begin" both sides logged (as src/trainr/ingest.py maps them)."""
    try:
        events = json.loads((config.DATA / "raw" / sid / "client_log.json").read_text())["events"]
        begin = next(e["t"] for e in events if e["type"] == "begin_sent")
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        return None
    return None if begin_received is None or begin is None else begin_received - begin


def build(case: dict, turns: list, state: dict, offset: float | None = None, difficulty: str = "normal") -> dict:
    """The Debrief of one Interview: `turns` in id order, `state` the agent's last stored state, `offset` the agent's clock
    minus the Recording's (None leaves the times out), `difficulty` the Session's."""
    steps, early = replay(case, turns, difficulty)
    base = {"intro": INTRO, "notices": []}
    if not steps:  # nothing asked: showing the Case's Locked facts would only give the answers away
        return {**base, "check": "empty", "notices": [NOTICE["empty"]], "locked": [], "openness": None, "withheld": []}
    verdict = check(case, steps, early, turns, state)
    notices = [NOTICE[verdict]] if verdict != "match" else []
    facts = [f for f in case["facts"] if f.get("locked")]
    if verdict == "mismatch":  # only the stored outcome is trusted
        final = state or steps[-1].state
        cues = set(final.get("cues", []))
        locked = []
        for f in facts:
            status = ("opened" if f["id"] in final.get("unlocked", []) else
                      "hinted" if _hint_cue(case, f) in cues else "locked")
            locked.append({**_fact(f), "status": status, "why": None, "touches": []})
        return {**base, "check": verdict, "notices": notices, "locked": locked, "openness": None,
                "withheld": [c["id"] for c in locked if c["status"] == "locked"]}
    kw = [s.n for s in steps if keyword_only(s)]
    if len(kw) == len(steps):
        notices.append(NOTICE["all_keywords"])
    elif kw:
        notices.append(f"The service that reads each turn did not answer for turn{'s' if len(kw) > 1 else ''} "
                       f"{_turn_list(kw)}, so {'those turns were' if len(kw) > 1 else 'that turn was'} read by keyword only "
                       "and could not raise Openness.")
    locked = [_card(case, f, steps, offset) for f in facts]
    moments = []
    for s in steps:
        _, text = _openness(s)
        if text:
            moments.append({**_said(steps, s, offset), "from": LEVELS[s.before][0], "to": LEVELS[s.after][0], "text": text})
    start = LEVELS[controller.DIFFICULTY[difficulty]["open"]][0]
    openness = {"caption": CAPTION.format(difficulty=difficulty.capitalize(), start=start), "rules": RULES,
                "keyword_turn": KEYWORD_TURN,
                "scale": [{"name": n, "meaning": m} for n, m in LEVELS.values()],
                "levels": [LEVELS[s.after][0] for s in steps], "keywords": [keyword_only(s) for s in steps], "moments": moments}
    return {**base, "check": verdict, "notices": notices, "locked": locked, "openness": openness,
            "withheld": [c["id"] for c in locked if c["status"] == "locked"]}
