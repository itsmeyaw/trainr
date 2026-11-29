"""Whether the student asked about each topic, judged when the Session is graded (docs/adr/0009-…-record-grading.md).

The live labels steer the patient: Jev, or keyword rules when a call fails or times out. They miss
questions, and a missed question must not become "not asked" in the Record feedback. So Claude reads the text of the
Turns in three Runs and quotes the student's question; code verifies each quote against the student's own Turns:

- asked (True): most Runs found the question, with a verified quote;
- not asked (False): every Run found none, and no Jev label marked the topic;
- unverified (None): anything else, such as a mis-heard question, a disagreement or a failed call.

It never changes a level or a grade.
"""

from __future__ import annotations

import logging
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from trainr.verify import quote_matches

from . import record

log = logging.getLogger("trainr.asked")

LIVE = 0.5  # a Jev probability from which a label marks its topic as asked (THRESHOLD in the agent's controller)

# A copy of TOPICS in agent/trainr_agent/controller.py, which the worker image does not contain; a test keeps them equal.
TOPICS = {
    "identity_check": "Does the student ask the patient to confirm their name, date of birth or address?",
    "reason_for_visit": "Does the student ask what brings the patient here today, what has been happening or what symptoms they have?",
    "mood": ("Does the student ask about the patient's mood or how they have been feeling in themselves? Questions only about "
             "tiredness, sleep or suicidal thoughts do not count."),
    "interest_enjoyment": "Does the student ask about interest in or enjoyment of usual activities or hobbies?",
    "energy": "Does the student ask about energy levels, tiredness or motivation?",
    "sleep": "Does the student ask about sleep?",
    "appetite_weight": "Does the student ask about appetite, eating or weight?",
    "concentration": "Does the student ask about concentration, focus or memory?",
    "self_worth_guilt": "Does the student ask about self-esteem, confidence, guilt or feeling worthless or a burden?",
    "hopelessness_future": "Does the student ask how the patient sees the future, or about hope or hopelessness?",
    "suicidal_thoughts": ("Does the student ask directly about thoughts of suicide, of ending their life, of not wanting to be "
                          "alive or of harming themselves? Vague questions such as 'are you safe?' or 'you wouldn't do "
                          "anything silly?' do not count."),
    "risk_vague": ("Does the student ask only vaguely about safety or risk, for example 'are you safe?' or 'you wouldn't do "
                   "anything silly, would you?', without naming suicide or self-harm?"),
    "suicide_plan_intent_means": ("Does the student ask about plans, intent, preparations or access to means (such as "
                                  "tablets) for suicide or self-harm?"),
    "past_self_harm_attempts": "Does the student ask about any previous self-harm or suicide attempts?",
    "protective_factors": "Does the student ask what keeps the patient going, what stops them acting on thoughts, or who supports them?",
    "alcohol": "Does the student ask about alcohol?",
    "drugs": "Does the student ask about drugs, smoking or other substances?",
    "psychiatric_history": "Does the student ask about previous mental health problems, treatment or contact with services?",
    "medical_history": ("Does the student ask about physical health: illnesses, long-term conditions, operations or hospital "
                        "stays? A general question about symptoms, what is wrong or how the patient feels does not count."),
    "medication_allergies": "Does the student ask about medication or allergies?",
    "family_history": "Does the student ask about illness, including mental illness, in the family?",
    "social_support_living": "Does the student ask about living situation, relationships, friends or support?",
    "work_finances": "Does the student ask about work, losing the job, or money?",
    "forensic": "Does the student ask about trouble with the police or the law?",
    "psychotic_symptoms": "Does the student ask about hearing voices, seeing things or unusual beliefs?",
    "mania_symptoms": "Does the student ask about periods of very high mood, overactivity or needing much less sleep?",
    "ideas_concerns_expectations": ("Does the student ask what the patient themself thinks is causing the problem, what worries "
                                    "them most about it, or what they hope to get from this appointment? Asking what brings "
                                    "them in, or about mood, symptoms, the reason for a feeling or suicidal thoughts, does not "
                                    "count."),
    "timeline": "Does the student ask when the problems started or how they have changed over time?",
}

RULES = """You read the transcript of a simulated psychiatric interview between a medical student and a patient. Each check asks
whether the student asked the patient about one topic.
1. Judge only the student's turns (S1, S2, ...). The patient's turns (P) are context for what a short question refers to.
2. present: the student's own words ask the patient about the topic, in any wording, including a follow-up that only
   makes sense as a question about it. Words that only mention a topic without asking the patient about it do not count.
   Never answer partial.
3. not_observable: the transcript comes from live speech recognition and can contain mis-heard words. When a student
   turn is garbled, or the patient could not follow it, but it may well have been a question about the topic, answer
   not_observable.
4. absent: no student turn asks about the topic. Speech that is plainly not addressed to the patient asks about nothing.
5. quotes: for present and not_observable, one exact quote of the student's words from the first such turn (two to 25
   words); none for absent.
6. note: one short sentence naming the turn. Describe the words; never the student's feelings or attitude."""


def unknown() -> dict[str, dict]:
    return {t: {"asked": None, "quote": "", "votes": []} for t in TOPICS}


def fallback(turn) -> bool:
    """Whether a student turn's labels came from the keyword rules: they give 1.0 to a few topics, while the Jev
    API gives every question its own probability."""
    return all(p == 1.0 for p in (turn.labels or {}).values())


def _words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", s.lower())


def _speech(turns) -> list[tuple[str, str]]:
    """(speaker, text) per Turn, joining consecutive rows of one speaker: the student as the patient heard them, the
    patient as the student heard them."""
    out: list[tuple[str, str]] = []
    for t in turns:
        text = ((t.played_text if t.speaker == "patient" else None) or t.text or "").strip()
        if not text:
            continue
        if out and out[-1][0] == t.speaker:
            out[-1] = (t.speaker, f"{out[-1][1]} {text}")
        else:
            out.append((t.speaker, text))
    return out


def _merge(votes: list[dict], live: bool) -> dict:
    statuses = [v["status"] for v in votes]
    found = [v for v in votes if v["status"] == "present"]  # record._judge_run keeps "present" only with a verified quote
    if len(found) * 2 > len(votes):
        asked = True
    elif all(s == "absent" for s in statuses) and not live:
        asked = False
    else:
        asked = None
    quote = next((q for v in (found if asked else votes) for q in v["quotes"]), "") if asked is not False else ""
    return {"asked": asked, "quote": quote, "votes": statuses}


def judge(turns, llm: Callable | None = None, runs: int = 3) -> dict[str, dict]:
    """Each topic → {asked: True | False | None, quote, votes}. Never raises: a failure leaves every topic unverified."""
    try:
        return _judge(turns, llm or record.bedrock_llm, runs)
    except Exception:
        log.exception("judging which topics were asked about failed")
        return unknown()


def _judge(turns, llm: Callable, runs: int) -> dict[str, dict]:
    rows = [t for t in turns if t.speaker == "student"]
    log.info("judging asked topics: %d student turns, %d labelled by keyword rules", len(rows), sum(map(fallback, rows)))
    speech = _speech(turns)
    student = [s for who, s in speech if who == "student"]
    if not student:
        return unknown()
    live = {k for t in rows if not fallback(t) for k, p in (t.labels or {}).items() if p >= LIVE}
    lines, n = [], 0
    for who, s in speech:
        n += who == "student"
        lines.append(f"S{n}: {s}" if who == "student" else f"P: {s}")
    system = f"{RULES}\n\n## Transcript\n" + "\n".join(lines)

    def heard(q: str) -> bool:  # within one student turn; one word only when it is the whole turn
        k = len(_words(q))
        return any(quote_matches(q, s) and (k >= 2 or len(_words(s)) == 1) for s in student)

    with ThreadPoolExecutor(runs) as pool:
        results = list(pool.map(lambda _: record._judge_run(llm, system, TOPICS, heard, "the student's words"), range(runs)))
    return {t: _merge([r[t] for r in results], t in live) for t in TOPICS}


def main(arg: str) -> None:
    """Print the live labels beside the judged answers for a stored Session (id or prefix) or a Script file. Writes nothing."""
    from pathlib import Path

    import yaml
    from sqlalchemy import select

    from .db import Session, SessionLocal, Turn

    if arg.endswith(".yaml"):
        turns = [Turn(speaker=k, text=x[k]) for x in yaml.safe_load(Path(arg).read_text())["lines"]
                 for k in ("student", "patient") if k in x]
    else:
        with SessionLocal() as db:
            sid = db.scalars(select(Session.id).where(Session.id.startswith(arg))).one()
            turns = list(db.scalars(select(Turn).where(Turn.session_id == sid).order_by(Turn.id)))
    live = {}
    for t in turns:
        for k, p in (t.labels or {}).items() if t.speaker == "student" else ():
            if p >= LIVE and live.get(k) != "decisions":
                live[k] = "keyword" if fallback(t) else "decisions"
    for topic, a in judge(turns).items():
        print(f"{topic:28} live={live.get(topic, '-'):9} asked={a['asked']!s:5} {','.join(a['votes']):40} {a['quote']}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    main(sys.argv[1])
