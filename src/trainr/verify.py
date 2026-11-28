"""Code checks on the judge's answers: cited ids exist, quotes match, evidence sits in the right time window,
statuses are backed by the student's own behaviour, and notes stay behaviour-only."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

STATE = (
    "anxious|nervous|stressed|tense|calm|relaxed|happy|sad|upset|angry|annoyed|irritated|frustrated|bored|interested|"
    "uninterested|disinterested|attentive|inattentive|distracted|engaged|disengaged|focused|comfortable|uncomfortable|"
    "awkward|confident|insecure|uncertain|unsure|hesitant|sincere|insincere|genuine|caring|uncaring|cold|warm|friendly|"
    "unfriendly|empathetic|empathic|compassionate|kind|indifferent|dismissive|impatient|eager|keen|reluctant|defensive|"
    "curious|concerned|worried|surprised|embarrassed|overwhelmed|engaging|detached|sympathetic|respectful|disrespectful"
)
_ATTRIB = [
    re.compile(
        r"\b(student|they|he|she|doctor|clinician|interviewer)\b[^.;:]{0,30}?\b(was|were|is|are|seemed|seems|appeared|appears|"
        r"looked|looks|sounded|sounds|felt|feels|came across as|comes across as|became|remained|stayed)\s+(?:\w+\s+){0,2}?"
        rf"({STATE})\b", re.I),
    re.compile(
        r"\b(show(?:ed|s|ing)?|display(?:ed|s|ing)?|demonstrat(?:ed|es|ing)|convey(?:ed|s|ing)|lack(?:ed|s|ing)?)\s+"
        r"(?:genuine\s+|real\s+|little\s+|no\s+|some\s+)?(interest|care|empathy|concern|attention|attentiveness|curiosity|"
        r"warmth|compassion|anxiety|nervousness|discomfort|impatience|boredom|engagement|sincerity|respect)\b", re.I),
    re.compile(r"\b(paid|pays|paying|lost|losing|lose)\s+(?:no\s+|little\s+|close\s+|full\s+)?(attention|interest)\b", re.I),
    re.compile(r"\b(distracted|inattentive|disengaged|uninterested|disinterested|bored|insincere)\b", re.I),
]


def emotion_claims(text: str) -> list[str]:
    """Phrases that attribute feelings, intentions, interest or attention to the student."""
    return [m.group(0) for rx in _ATTRIB for m in rx.finditer(text or "")]


def _norm(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", s.lower())


def quote_matches(quote: str, text: str, min_ratio: float = 0.85) -> bool:
    q, t = _norm(quote), _norm(text)
    if not q:
        return False
    if " ".join(q) in " ".join(t):
        return True
    best = 0.0
    for n in (len(q) - 1, len(q), len(q) + 1):
        if n <= 0:
            continue
        for i in range(max(1, len(t) - n + 1)):
            best = max(best, SequenceMatcher(None, q, t[i:i + n]).ratio())
    return best >= min_ratio


def check(raw: dict, crit: dict, units: list, tl: dict) -> tuple[list[dict], list[str]]:
    """Return the cleaned results and a list of problems (used for one retry)."""
    utt = {u["id"]: u for u in tl["utterances"]}
    evs = {e["id"]: e for e in tl["events"]}
    checks = {i["id"]: i for i in crit["indicators"] if i.get("judge") == "llm"}
    unit_by = {u.id: u for u in units}
    problems: list[str] = []
    seen: dict[tuple[str, str], dict] = {}
    for r in raw.get("results", []):
        key = (r.get("check", ""), r.get("unit", ""))
        if key[0] not in checks or key[1] not in unit_by:
            problems.append(f"unknown check/unit {key}; use only the listed checks and units")
            continue
        if key in seen:
            continue
        unit = unit_by[key[1]]
        good = []
        for e in r.get("evidence", []):
            eid = e.get("id", "")
            item = utt.get(eid) or evs.get(eid)
            if item is None:
                problems.append(f"{key[0]}/{key[1]}: id {eid} does not exist")
                continue
            if eid in utt and not quote_matches(e.get("quote", ""), item["text"]):
                problems.append(f"{key[0]}/{key[1]}: quote for {eid} is not in that utterance: \"{e.get('quote', '')[:80]}\"")
                continue
            if unit.reply_window and not (unit.reply_window[0] - 1 <= item["t_start"] <= unit.reply_window[1]):
                problems.append(f"{key[0]}/{key[1]}: {eid} is outside the time window of cue {unit.id}")
                continue
            good.append({"id": eid, "quote": e.get("quote", "")[:200], "t": item["t_start"],
                         "speaker": item.get("speaker", "event")})
        status = r["status"]
        positive = checks[key[0]].get("polarity", 1) > 0
        needs_student = status in ("present", "partial")
        if needs_student and not any(g["speaker"] in ("student", "event") for g in good):
            problems.append(f"{key[0]}/{key[1]}: status {status} needs evidence from the student's own utterances or events")
            status = "unverified"
        note = r.get("note", "")
        claims = emotion_claims(note)
        if claims:
            problems.append(f"{key[0]}/{key[1]}: note attributes feelings or attention to the student ({'; '.join(claims)}); describe behaviour only")
            note = ""
        elif len(note.strip()) < 12:
            problems.append(f"{key[0]}/{key[1]}: the note must say briefly what the student did or did not do")
        seen[key] = {"check": key[0], "unit": key[1], "status": status, "evidence": good, "note": note,
                     "positive": positive}
    for c in checks:
        for u in unit_by:
            if (c, u) not in seen:
                problems.append(f"missing result for check {c}, unit {u}")
    return list(seen.values()), problems
