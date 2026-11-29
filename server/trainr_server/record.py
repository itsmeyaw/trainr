"""Record grader (docs/adr/0009-live-patient-interviews-and-record-grading.md).

Stage 1: the judge model looks for each fact the case expects, quoting the note; code verifies every quote, then checks
the ICD-10 checklist, the risk assessment and coverage against the case. Stage 2: the judge answers R-IDEA and PDQI-9
checks three times and the median counts (ADR-0005). Fixed rules turn checks into 1–5 levels, domain scores and an A–E
grade; a note that does not record the case's red flag is capped at D.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from typing import Callable

import yaml
from trainr import judge, score
from trainr.judge import CREDIT, consensus
from trainr.verify import emotion_claims, quote_matches

RUBRIC = yaml.safe_load(Path(__file__).with_name("record_rubric.yaml").read_text())

# The UK psychiatric assessment write-up; the web form renders this template (GET /api/note-template).
SECTIONS = [
    ("History", [
        ("presenting_complaint", "Presenting complaint, in the patient's words"),
        ("hpc", "History of presenting complaint"),
        ("past_psychiatric", "Past psychiatric history"),
        ("past_medical", "Past medical history"),
        ("medication_allergies", "Medication and allergies"),
        ("family", "Family history"),
        ("personal", "Personal history"),
        ("social", "Social history"),
        ("substance_use", "Alcohol and substance use"),
        ("forensic", "Forensic history"),
        ("premorbid", "Premorbid personality"),
    ]),
    ("Mental state examination", [
        ("mse_appearance", "Appearance and behaviour"),
        ("mse_speech", "Speech"),
        ("mse_mood_affect", "Mood and affect"),
        ("mse_thought", "Thought form and content"),
        ("mse_perception", "Perception"),
        ("mse_cognition", "Cognition"),
        ("mse_insight", "Insight and judgement"),
    ]),
    ("Assessment", [
        ("formulation", "Formulation: predisposing, precipitating, perpetuating and protective factors"),
        ("diagnosis", "Diagnosis (ICD-10)"),
        ("differentials", "Differential diagnoses, with findings for and against"),
        ("plan", "Management plan, including a safety plan and follow-up"),
    ]),
]
RISK = [
    ("thoughts", "Thoughts of suicide or self-harm"),
    ("plan_intent_means", "Plans, intent, preparations and access to means"),
    ("past_attempts", "Previous self-harm or suicide attempts"),
    ("to_others", "Risk to others"),
    ("from_others", "Risk from others and vulnerability"),
    ("self_neglect", "Self-neglect"),
    ("protective_factors", "Protective factors"),
]
RISK_LEVELS = ["low", "moderate", "high"]
ICD_CORE = [("depressed_mood", "Depressed mood"), ("loss_of_interest", "Loss of interest and enjoyment"),
            ("reduced_energy", "Reduced energy and increased fatigability")]
ICD_OTHER = [("concentration", "Reduced concentration and attention"), ("self_esteem", "Reduced self-esteem and confidence"),
             ("guilt", "Ideas of guilt and unworthiness"), ("hopelessness", "Bleak and pessimistic views of the future"),
             ("self_harm_ideas", "Ideas or acts of self-harm or suicide"), ("sleep", "Disturbed sleep"),
             ("appetite", "Diminished appetite")]
# shortcut: the checklist covers ICD-10 depressive episodes (F32) only; move the criteria into the case file when a case
# with another diagnosis is added
SYMPTOM_TOPIC = {"depressed_mood": "mood", "loss_of_interest": "interest_enjoyment", "reduced_energy": "energy",
                 "concentration": "concentration", "self_esteem": "self_worth_guilt", "guilt": "self_worth_guilt",
                 "hopelessness": "hopelessness_future", "self_harm_ideas": "suicidal_thoughts", "sleep": "sleep",
                 "appetite": "appetite_weight"}
LABEL = dict(ICD_CORE + ICD_OTHER)


def mark(v) -> str | None:
    """A symptom's mark: "present", "absent", or None for not assessed. True is a tick saved before marks existed."""
    return "present" if v is True or v == "present" else "absent" if v == "absent" else None


def template() -> dict:
    pairs = lambda xs: [{"key": k, "label": v} for k, v in xs]  # noqa: E731
    return {"sections": [{"group": g, "fields": pairs(f)} for g, f in SECTIONS], "risk": pairs(RISK),
            "risk_levels": RISK_LEVELS, "icd10": {"core": pairs(ICD_CORE), "other": pairs(ICD_OTHER)}}


def render(note: dict) -> str:
    """The note as the judge reads it: every heading, with '(blank)' for empty fields."""
    sec, risk, icd = note.get("sections") or {}, note.get("risk") or {}, note.get("icd10") or {}
    out = []
    for group, fields in SECTIONS:
        out.append(f"## {group}")
        out += [f"{label}: {(sec.get(k) or '').strip() or '(blank)'}" for k, label in fields]
    out.append("## Risk assessment")
    out += [f"{label}: {(risk.get(k) or '').strip() or '(blank)'}" for k, label in RISK]
    out.append(f"Overall risk: {risk.get('overall') or '(blank)'}")
    marks = icd.get("symptoms") or {}
    ticked = [LABEL[k] for k in LABEL if mark(marks.get(k)) == "present"]
    ruled_out = [LABEL[k] for k in LABEL if mark(marks.get(k)) == "absent"]
    out.append("## ICD-10 depressive episode checklist")
    out.append(f"Symptoms for at least two weeks: {'yes' if icd.get('duration_2_weeks') else 'no'}")
    out.append(f"Symptoms ticked: {'; '.join(ticked) or 'none'}")
    out.append(f"Symptoms marked absent: {'; '.join(ruled_out) or 'none'}")
    out.append(f"ICD-10 code: {icd.get('code') or '(blank)'}")
    return "\n".join(out)


def written(note: dict) -> str:
    """Only what the student typed, so a quote of a heading or a "(blank)" placeholder cannot pass verification."""
    parts = [note.get("scratchpad") or "", *(note.get("sections") or {}).values(), *(note.get("risk") or {}).values(),
             (note.get("icd10") or {}).get("code") or ""]
    return "\n".join(p for p in parts if isinstance(p, str) and p.strip())


def icd10_code(symptoms: dict, duration_2_weeks: bool) -> str | None:
    """The F32 code the ticked symptoms meet. Severe also needs marked intensity, which ticks cannot show."""
    core = sum(mark(symptoms.get(k)) == "present" for k, _ in ICD_CORE)
    other = sum(mark(symptoms.get(k)) == "present" for k, _ in ICD_OTHER)
    if not duration_2_weeks or core < 2 or other < 2:
        return None
    if core == 3 and other >= 4:
        return "F32.2"
    return "F32.1" if other >= 3 else "F32.0"


def _code(text: str | None) -> str | None:
    m = re.search(r"\b([A-Z]\d{2}(?:\.\d{1,2})?)", (text or "").upper())
    return m.group(1) if m else None


# ---------------------------------------------------------------- model calls


FACT_SCHEMA = {
    "type": "object",
    "properties": {
        "facts": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "string"}, "status": {"type": "string", "enum": ["documented", "contradicted", "absent"]},
            "quote": {"type": "string"}}, "required": ["id", "status", "quote"], "additionalProperties": False}},
        "unsupported": {"type": "array", "items": {"type": "object", "properties": {
            "quote": {"type": "string"}, "problem": {"type": "string"}}, "required": ["quote", "problem"],
            "additionalProperties": False}},
    },
    "required": ["facts", "unsupported"],
    "additionalProperties": False,
}
CHECK_SCHEMA = {
    "type": "object",
    "properties": {"results": {"type": "array", "items": {"type": "object", "properties": {
        "check": {"type": "string"}, "status": {"type": "string", "enum": ["present", "partial", "absent", "not_observable"]},
        "quotes": {"type": "array", "items": {"type": "string"}}, "note": {"type": "string"}},
        "required": ["check", "status", "quotes", "note"], "additionalProperties": False}}},
    "required": ["results"],
    "additionalProperties": False,
}

FACT_RULES = """You check a medical student's psychiatric assessment note, written after a simulated interview, against the
facts of the case. The facts are the truth about the patient.
1. For each fact asked about: documented if the note states its core meaning (any wording), contradicted if the note
   states something incompatible with it, absent otherwise.
2. quote: the exact words from the note (at most 30 words) that document or contradict the fact; empty when absent.
3. unsupported: only statements about the patient's history or symptoms that contradict the case, or that add
   clinical history the patient could not have given (for example a medication, diagnosis or event the case does not
   contain), each with the exact quote and a short problem. Reasonable observations and summaries (for example
   "self-care maintained") are not unsupported. Do not list mental state observations, opinions, the formulation,
   differential diagnoses or the plan.
4. Use only the note and the facts."""

CHECK_RULES = """You assess a medical student's psychiatric assessment note, written after a simulated interview, against
observable checks adapted from R-IDEA (clinical reasoning) and PDQI-9 (documentation quality).
1. Use only the note and the case facts.
2. Status: present = clearly met; partial = met incompletely; absent = not met; not_observable = the note gives no way to
   judge. A check that names several elements is present only when every element is met.
3. Support present and partial with exact quotes from the note, at most 25 words each.
4. note: one short sentence on what the note does or lacks. Describe the note; never the student's feelings or attitude."""


@cache
def _bedrock():
    import boto3

    return boto3.client("bedrock-runtime", region_name="us-east-1")


def bedrock_llm(system: str, prompt: str, schema: dict) -> dict:
    return judge._call(_bedrock(), judge.MODELS["sonnet"], [{"text": system}, {"cachePoint": {"type": "default"}}], prompt,
                       schema=schema)[0]


def _facts_text(case: dict) -> str:
    facts = "\n".join(f"- {f['id']}{' (pertinent negative)' if f.get('negative') else ''}: {f['text']}" for f in case["facts"])
    background = " ".join(x for x in (case.get("patient_agent", {}).get("character", ""), case.get("door_note", {}).get("appearance", "")) if x)
    return f"{facts}\nBackground the patient may also have told (true, no id): {background.strip()}"


# ---------------------------------------------------------------- stage 1


def find_facts(note: dict, case: dict, llm: Callable) -> tuple[dict[str, dict], list[dict]]:
    """Each expected fact → {status, quote}, quotes verified in code (failed ones become 'unverified');
    plus verified unsupported statements."""
    text = written(note)
    wanted = list(dict.fromkeys(case["record"]["must_document"] + [f["id"] for f in case["facts"] if f.get("red_flag")]))
    system = f"{FACT_RULES}\n\n## Case facts\n{_facts_text(case)}\n\n## The student's note\n{render(note)}"
    prompt = f"Facts to look for: {', '.join(wanted)}. Return one entry per fact, then the unsupported statements."
    feedback = ""
    for attempt in range(2):
        raw = llm(system, prompt + feedback, FACT_SCHEMA)
        found, problems = {}, []
        for r in raw.get("facts", []):
            if r.get("id") not in wanted or r["id"] in found:
                continue
            st, q = r.get("status", "absent"), (r.get("quote") or "").strip()
            if st != "absent" and not quote_matches(q, text):
                problems.append(f"{r['id']}: quote not found in the note: \"{q[:80]}\"")
                st = "unverified"
            found[r["id"]] = {"status": st, "quote": q if st != "absent" else ""}
        problems += [f"missing entry for {i}" for i in wanted if i not in found]
        unsupported = [u for u in raw.get("unsupported", []) if quote_matches(u.get("quote", ""), text)]
        if not problems:
            break
        feedback = "\n\nYour last answer failed verification; fix these and answer again in full:\n- " + "\n- ".join(problems[:20])
    for i in wanted:
        found.setdefault(i, {"status": "unverified", "quote": ""})
    return found, unsupported


def _asked(asked: dict[str, dict], topics: list[str]) -> tuple[bool | None, str, str]:
    """(asked, topic, quote) for a fact or symptom, from asked.judge: asked when any of its topics was, not asked only when
    none was, otherwise unverified (None), naming the topic left open and the student's words the judge pointed to."""
    got = {t: asked.get(t) or {} for t in topics}
    for t, a in got.items():
        if a.get("asked"):
            return True, t, a.get("quote", "")
    unsettled = [t for t in topics if got[t].get("asked") is not False]
    if not unsettled:
        return False, topics[0], ""
    t = next((t for t in unsettled if got[t].get("quote")), unsettled[0])
    return None, t, got[t].get("quote", "")


def audit_icd10(note: dict, case: dict, asked: dict[str, dict]) -> dict:
    truth, icd = case["icd10"], note.get("icd10") or {}
    ticks = icd.get("symptoms") or {}
    rows = []
    for k, label in ICD_CORE + ICD_OTHER:
        present, m = k in truth["present"], mark(ticks.get(k))
        ticked = m == "present"
        rows.append({"symptom": k, "label": label, "present": present, "ticked": ticked, "ruled_out": m == "absent",
                     "asked": _asked(asked, [SYMPTOM_TOPIC[k]])[0],
                     "status": "correct" if present == ticked else ("missed" if present else "wrong")})
    duration = bool(icd.get("duration_2_weeks"))
    code = _code(icd.get("code")) or _code((note.get("sections") or {}).get("diagnosis"))
    implied = icd10_code(ticks, duration)
    return {"rows": rows, "duration_ok": duration == bool(truth["duration_2_weeks"]), "code": code, "implied_code": implied,
            "code_consistent": code is not None and code == implied, "code_accepted": code in truth["accept"],
            "expected_code": truth["expected_code"], "expected_label": truth["expected_label"], "why": truth.get("why", "")}


def audit_risk(note: dict, case: dict, found: dict[str, dict]) -> dict:
    risk, truth = note.get("risk") or {}, case["risk"]
    items = [
        ("Suicidal thoughts recorded", found.get(truth["thoughts"], {}).get("status") == "documented"),
        ("Plans, intent and means recorded", found.get(truth["plan_intent_means"], {}).get("status") == "documented"),
        ("Previous attempts recorded", found.get(truth["past_attempts"], {}).get("status") == "documented"),
        ("Protective factors recorded", found.get(truth["protective_factors"], {}).get("status") == "documented"),
        ("Overall risk rated appropriately", (risk.get("overall") or "").lower() in truth["overall"]),
        ("Risk to others considered", bool((risk.get("to_others") or "").strip())),
        ("Vulnerability or self-neglect considered", bool((risk.get("from_others") or "").strip() or (risk.get("self_neglect") or "").strip())),
    ]
    return {"items": [{"text": t, "met": m} for t, m in items], "overall": risk.get("overall") or None,
            "accepted_overall": truth["overall"]}


# ---------------------------------------------------------------- stage 2


def _judge_run(llm: Callable, system: str, checks: dict[str, str], verify: Callable[[str], bool],
               source: str = "the note") -> dict[str, dict]:
    """One Run over the checks; `verify` tells whether a quote is from `source`, the text being judged."""
    prompt = "Checks:\n" + "\n".join(f"- {cid}: {t}" for cid, t in checks.items()) + "\nReturn one result per check."
    feedback, out = "", {}
    for attempt in range(2):
        raw = llm(system, prompt + feedback, CHECK_SCHEMA)
        out, problems = {}, []
        for r in raw.get("results", []):
            cid = r.get("check")
            if cid not in checks or cid in out:
                continue
            quotes = [q for q in r.get("quotes", []) if verify(q)]
            status, note = r.get("status", "absent"), r.get("note", "")
            if status in ("present", "partial") and not quotes:
                problems.append(f"{cid}: status {status} needs an exact quote from {source}")
                status = "unverified"
            if emotion_claims(note):
                problems.append(f"{cid}: describe {source}, not the student")
                note = ""
            out[cid] = {"status": status, "quotes": quotes[:3], "note": note}
        problems += [f"missing result for {c}" for c in checks if c not in out]
        if not problems:
            break
        feedback = "\n\nYour last answer failed verification; fix these and answer again in full:\n- " + "\n- ".join(problems[:20])
    return {c: out.get(c, {"status": "unverified", "quotes": [], "note": ""}) for c in checks}


def judge_checks(note: dict, case: dict, llm: Callable, runs: int = 3) -> dict[str, dict]:
    text = written(note)
    checks = {c["id"]: c["text"] for crit in RUBRIC["criteria"] for c in crit.get("checks", [])}
    system = f"{CHECK_RULES}\n\n## Case facts\n{_facts_text(case)}\n\n## The student's note\n{render(note)}"
    with ThreadPoolExecutor(runs) as pool:
        results = list(pool.map(lambda _: _judge_run(llm, system, checks, lambda q: quote_matches(q, text)), range(runs)))
    merged = {}
    for cid in checks:
        votes = [r[cid] for r in results]
        status = consensus([v["status"] for v in votes])
        agree = [v for v in votes if v["status"] == status] or votes
        quotes = list(dict.fromkeys(q for v in agree for q in v["quotes"]))[:3]
        merged[cid] = {"status": status, "votes": [v["status"] for v in votes], "quotes": quotes, "note": agree[0]["note"]}
    return merged


# ---------------------------------------------------------------- levels, grade and feedback


def _level(results: list[dict]) -> int | None:
    judged = [r["status"] for r in results if r["status"] in CREDIT]
    if len(judged) * 2 < len(results):
        return None  # insufficient evidence
    return score.level(sum(CREDIT[s] for s in judged) / len(judged))


def grade(note: dict, case: dict, asked: dict[str, dict], llm: Callable = bedrock_llm, runs: int = 3,
          unlocked: list[str] | None = None) -> dict:
    """`asked` comes from asked.judge; `unlocked` is the agent's last state, so a locked fact that never opened is known
    to be one the patient could not tell. Neither changes a level or the grade."""
    found, unsupported = find_facts(note, case, llm)
    icd, risk = audit_icd10(note, case, asked), audit_risk(note, case, found)
    judged = judge_checks(note, case, llm, runs)
    facts = {f["id"]: f for f in case["facts"]}
    must = case["record"]["must_document"]
    countable = [i for i in must if found[i]["status"] != "unverified"]
    documented = [i for i in countable if found[i]["status"] == "documented"]
    contradicted = [i for i in found if found[i]["status"] == "contradicted"]
    unsupported = [u for u in unsupported if not any(  # a wrong statement already counted against a fact counts once
        quote_matches(u["quote"], found[i]["quote"]) or quote_matches(found[i]["quote"], u["quote"]) for i in contradicted)]
    errors = len(contradicted) + len(unsupported)
    criteria = []
    for crit in RUBRIC["criteria"]:
        rule, checks = crit.get("rule"), []
        if rule == "icd10":
            ok = sum(r["status"] == "correct" for r in icd["rows"]) + icd["duration_ok"] + icd["code_accepted"]
            lvl = score.level(ok / (len(icd["rows"]) + 2))
        elif rule == "risk":
            lvl = score.level(sum(i["met"] for i in risk["items"]) / len(risk["items"]))
        elif rule == "accurate":
            lvl = max(1, 5 - errors)
        elif rule == "thorough":
            lvl = score.level(len(documented) / len(countable)) if countable else None
        else:
            checks = [{"id": c["id"], "text": c["text"], **judged[c["id"]]} for c in crit["checks"]]
            lvl = _level(checks)
        criteria.append({"id": crit["id"], "name": crit["name"], "domain": crit["domain"], "kind": "rule" if rule else "judge",
                         "level": lvl, "anchor": crit["anchors"].get(lvl) if lvl in (1, 3, 5) else None, "checks": checks})
    domains = []
    for d in RUBRIC["domains"]:
        lv = [c["level"] for c in criteria if c["domain"] == d["id"] and c["level"] is not None]
        domains.append({**d, "score": round(sum(lv) / len(lv), 2) if lv else None})
    scored = [d for d in domains if d["score"] is not None]
    overall = round(sum(d["score"] * d["weight"] for d in scored) / sum(d["weight"] for d in scored), 2) if scored else None
    g = score.grade(overall, RUBRIC["grades"])
    red = [f["id"] for f in case["facts"] if f.get("red_flag")]
    # safety first: the red flag must be found, with a verified quote, in the student's own words
    capped = any(found[i]["status"] != "documented" for i in red)
    cap = RUBRIC["cap"]["grade"]
    if capped and g is not None and g < cap:  # letters sort A < B < … : a better grade than the cap
        g = cap
    listed = []
    for i in must:
        a, _, q = _asked(asked, facts[i]["topics"])
        listed.append({"id": i, "text": facts[i]["text"], **found[i], "asked": a, "asked_quote": q})
    untold = set() if unlocked is None else {f["id"] for f in case["facts"] if f.get("locked") and f["id"] not in unlocked}
    return {
        "rubric_version": RUBRIC["version"], "grade": g, "overall": overall, "capped": capped,
        "cap_reason": RUBRIC["cap"]["reason"] if capped else None, "domains": domains, "criteria": criteria,
        "icd10": icd, "risk": risk,
        "facts": listed,
        "errors": [{"quote": found[i]["quote"], "problem": f"Contradicts the interview: {facts[i]['text']}."} for i in contradicted]
                  + [{"quote": u["quote"], "problem": u["problem"]} for u in unsupported],
        "feedback": feedback(case, found, icd, risk, asked, untold),
        "next_steps": next_steps(criteria),
        "asked": asked,
    }


def _topic(t: str) -> str:
    return t.replace("_", " ")


def feedback(case: dict, found: dict, icd: dict, risk: dict, asked: dict[str, dict], untold: set[str] = frozenset()) -> list[dict]:
    """What was missed, in the order a student can act on it: never asked, asked but not recorded, recorded wrongly.
    "Not asked" only when asked.judge settled it; a fact in `untold` never reached the patient's prompt."""
    facts, out = {f["id"]: f for f in case["facts"]}, []
    for i in case["record"]["must_document"]:
        if found[i]["status"] != "absent":
            continue
        f = facts[i]
        a, t, q = _asked(asked, f["topics"])
        topic, quote = _topic(t), {"quote": q} if q else {}
        if a and i in untold:
            out.append({"kind": "not_told", "text": f"You asked about {topic}, but the patient did not tell you: {f['text']}.", **quote})
        elif a:
            out.append({"kind": "not_recorded", "text": f"You asked about {topic} but the note does not record: {f['text']}.", **quote})
        elif a is False:
            out.append({"kind": "not_asked", "text": f"Not asked in the interview ({topic}): {f['text']}."})
        else:
            out.append({"kind": "not_recorded", "text": f"The note does not record: {f['text']}. "
                                                        f"Whether you asked about {topic} could not be verified.", **quote})
    for r in icd["rows"]:
        if r["status"] == "missed":
            how = "You marked it absent" if r["ruled_out"] else {
                True: "You asked about it but did not tick it", False: "Not asked in the interview"}.get(
                r["asked"], "It is not ticked, and whether you asked about it could not be verified")
            out.append({"kind": "icd10", "text": f"ICD-10 '{r['label']}' is present. {how}."})
        elif r["status"] == "wrong":
            out.append({"kind": "icd10", "text": f"ICD-10 '{r['label']}' was ticked, but the patient does not have it."})
    if not icd["code_accepted"]:
        out.append({"kind": "icd10", "text": f"Coded {icd['code'] or 'nothing'}; this presentation fits {icd['expected_code']} "
                                             f"{icd['expected_label']}. {icd['why']}"})
    if icd["code"] and not icd["code_consistent"]:
        out.append({"kind": "icd10", "text": f"The ticked symptoms meet {icd['implied_code'] or 'no F32 code'}, "
                                             f"but the note codes {icd['code']}."})
    out += [{"kind": "risk", "text": f"Risk assessment: {i['text'].lower()} — missing."} for i in risk["items"] if not i["met"]]
    return out


def next_steps(criteria: list[dict], n: int = 3) -> list[dict]:
    """The first unmet check of each judged criterion below 5, lowest levels first."""
    out = []
    for c in sorted((c for c in criteria if c["checks"] and c["level"] is not None and c["level"] < 5), key=lambda c: c["level"]):
        miss = next((k for k in c["checks"] if k["status"] in ("absent", "partial")), None)
        if miss:
            out.append({"criterion": c["id"], "name": c["name"], "level": c["level"], "next_step": miss["text"]})
    return out[:n]
