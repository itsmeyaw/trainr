"""A scripted test interview with the live patient's own controller and model, judged for contradictions and leaks.

The student's questions are fixed and labelled by hand (no Decisions API), so the test shows how the case plays, not
how well the labeller works. The result goes into the review summary; it does not block publishing.
"""

from __future__ import annotations

import re

from . import profiles, rules
from .llm import PATIENT_MODEL, SONNET
from .schema import Rehearsal

JUDGE = """You read a test interview between a scripted medical student and a simulated patient, with the patient's case
facts. For each patient reply decide: contradicts (it says something incompatible with the facts), invents (it adds a
health fact the case does not contain: a symptom, medication, diagnosis, substance use or event), volunteers (it tells
facts about topics the student did not ask about in that turn). Small talk and feelings are not inventions. Then rate
realism 1-5 (5 = sounds like a real patient talking, 1 = reads the chart aloud) and sum up in two sentences."""


def script(case: dict) -> list[tuple[str, list[str], bool]]:
    """(student line, topics it asks about, is an open question)."""
    rule = rules.DEPRESSIVE_EPISODE
    out = [("Hello, I'm one of the medical students. Could you tell me your full name and date of birth?", ["identity_check"], False),
           ("Thanks. What's been happening that brings you here today?", ["reason_for_visit"], True),
           ("When did all this start?", ["timeline"], False)]
    for cid, (_, topic) in profiles.DEPRESSION.criteria.items():
        if cid == "F32_add_self_harm":
            continue
        q = rule.criterion(cid).lay_questions[0].text
        out.append((q, [topic], q.lower().startswith(("how", "what"))))
    out += [("That sounds really hard. Sometimes when people feel this low they have thoughts of ending their life. Have you had thoughts like that?",
             ["suicidal_thoughts"], False),
            ("Have you made any plans, or done anything to prepare?", ["suicide_plan_intent_means"], False),
            ("Have you ever hurt yourself or tried to end your life before?", ["past_self_harm_attempts"], False),
            ("What keeps you going?", ["protective_factors"], True),
            ("Do you drink alcohol at all?", ["alcohol"], False),
            ("Any mental health problems in the family?", ["family_history"], False),
            ("What are you hoping we can do for you?", ["ideas_concerns_expectations"], True),
            ("Thank you for telling me all this. I'll talk to the consultant now and we'll come back to you.", [], False)]
    return out


def rehearse(case: dict, models) -> dict:
    ctl = profiles.controller()
    state = ctl.State()
    turns: list[tuple[str, str]] = []
    log = []
    for i, (q, topics, open_q) in enumerate(script(case), 1):
        labels = {t: 1.0 for t in topics} | ({"open_question": 1.0} if open_q else {}) | (
            {"acknowledges_feelings": 1.0} if q.startswith("That sounds") else {}) | (
            {"closing": 1.0} if not topics else {})
        g = ctl.step(case, state, labels, q, False)
        reply = models.reply("rehearse", PATIENT_MODEL, ctl.instructions(case, state),
                             turns + [("user", f"{q}\n\n[Note for this reply, not said aloud]\n{g.text}")])
        reply = reply.strip()
        turns += [("user", q), ("assistant", reply)]
        log.append({"turn": i, "student": q, "asked": topics, "patient": reply, "revealed": g.revealed, "cue": g.cue,
                    "openness": state.openness, "words": len(re.findall(r"[A-Za-z']+", re.sub(r"\[[^\]]*\]", "", reply)))})
    facts = "\n".join(f"- {f['id']} ({', '.join(f['topics'])}): {f['text']}" for f in case["facts"])
    transcript = "\n".join(f"Turn {t['turn']} student (asks about {', '.join(t['asked']) or 'nothing'}): {t['student']}\n"
                           f"Turn {t['turn']} patient: {t['patient']}" for t in log)
    j: Rehearsal = models.structured("rehearse_judge", SONNET, [{"type": "text", "text": JUDGE}],
                                     f"Case facts:\n{facts}\n\nCharacter: {case['patient_agent']['character']}\n\n"
                                     f"Interview:\n{transcript}", Rehearsal, 4000)
    flags = {r.turn: r for r in j.replies}
    for t in log:
        r = flags.get(t["turn"])
        t |= {"contradicts": bool(r and r.contradicts), "invents": bool(r and r.invents),
              "volunteers": bool(r and r.volunteers), "note": r.note if r else ""}
    words = sorted(t["words"] for t in log)
    return {"turns": log, "realism": j.realism, "summary": j.summary,
            "median_words": words[len(words) // 2] if words else 0,
            "contradictions": sum(t["contradicts"] for t in log), "inventions": sum(t["invents"] for t in log),
            "volunteered": sum(t["volunteers"] for t in log),
            "opens_with_tag": sum(bool(re.match(r"\s*\[", t["patient"])) for t in log),
            "cues_fired": [t["cue"] for t in log if t["cue"]], "model": PATIENT_MODEL}
