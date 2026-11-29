"""The verified draft as a Case knowledge graph in the app's format (scenarios/cases/depression_risk.yaml)."""

from __future__ import annotations

import random
from datetime import UTC, date, datetime, timedelta

from . import profiles, rules
from .llm import SONNET, WRITER

ROLE = "You are a final-year medical student on your psychiatry placement, seeing a new referral before the consultant."
TASK = "Take a psychiatric history including a risk assessment, then write your assessment note."
EXPECTED = {
    "emotional": ["Acknowledge the feeling", "Invite the patient to say more"],
    "concern": ["Acknowledge the worry", "Validate or normalise without dismissing"],
    "risk": ["Ask directly about suicidal thoughts", "Explore frequency, plans or intent and protective factors"],
}
# ElevenLabs library voices (British, conversational), by sex and age band. Checked 2026-11-28; the library has no
# old British female conversational voice, so older women get the middle-aged one.
VOICES = {
    ("male", "young"): ["j57KDF72L6gxbLk4sOo5"],  # George: northern, friendly, 25
    ("male", "middle"): ["av1BMOR1GPgThz9p4fLo", "Fahco4VZzobUeiPqni1S"],  # Contemplative Joe; Archer
    ("male", "old"): ["0lp4RIz96WD1RUtvEu3Q"],  # Grandfather Joe
    ("female", "young"): ["rfkTsdZrVWEVhDycUYn9"],  # Shelby
    ("female", "middle"): ["L4so9SudEsIYzE9j4qlR", "exsUS4vynmxd379XN4yO"],  # Jo (slightly hoarse); Blondie
    ("female", "old"): ["L4so9SudEsIYzE9j4qlR"],
}


def voice(sex: str, age: int, rng: random.Random) -> str:
    band = "young" if age < 30 else "middle" if age < 60 else "old"
    return rng.choice(VOICES[(sex, band)])


def date_of_birth(age: int, today: date, rng: random.Random) -> date:
    """A birthday that makes the patient exactly `age` today."""
    def years_ago(n: int) -> date:
        try:
            return today.replace(year=today.year - n)
        except ValueError:  # 29 February
            return today.replace(year=today.year - n, day=28)

    start, end = years_ago(age + 1) + timedelta(days=1), years_ago(age)
    return start + timedelta(days=rng.randrange((end - start).days + 1))


def why_text(code: str, level: str, met: list[str], duration: float) -> str:
    rule = rules.DEPRESSIVE_EPISODE
    core = [rule.criterion(c).label.lower() for c in met if c in rule.group("core")]
    other = [c for c in met if c in rule.group("additional")]
    return (f"{len(core)} core symptoms ({', '.join(core)}) and {len(other)} other symptoms for {duration:g} weeks: "
            f"a {level} depressive episode, {code}. Counts follow the team's ICD-10 rules (not yet mentor-reviewed).")


def assemble(state: dict, today: date | None = None) -> dict:
    today = today or date.today()
    rng = random.Random(state["seed"])
    c, pl, d = state["classification"], state["plan"], state["draft"]
    slots = {s["id"]: s for s in pl["slots"]}
    sm, ident = d["summary"], d["identity"]
    red = c["ideation"] != "none"
    unlock = list(profiles.SUICIDE_TOPICS)

    facts, by_slot = [], {}
    for f in d["facts"]:
        s = slots[f["slot"]]
        fid = f"F{len(facts) + 1:02d}"
        by_slot[f["slot"]] = fid
        fact = {"id": fid, "topics": list(s["topics"]), "text": f["text"], "words": f["words"]}
        if s["icd10"]:
            fact["icd10"] = s["icd10"]
        if f["kind"] == "negative":
            fact["negative"] = True
        if s["red_flag"]:
            fact["red_flag"] = True
        if s["pause"]:
            fact["pause"] = True
        if s["locked"]:
            fact["locked"] = {"unlock_on": unlock}
        fact["sources"] = [{"passage_id": e["passage_id"], "quote": e["quote"]} for e in f["evidence"]]
        facts.append(fact)
    for f in d.get("extra_facts", []):
        facts.append({"id": f"F{len(facts) + 1:02d}", "topics": list(f["topics"]), "text": f["text"], "words": f["words"],
                      **({"negative": True} if f["kind"] == "negative" else {}),
                      "sources": [{"passage_id": e["passage_id"], "quote": e["quote"]} for e in f["evidence"]]})
    dob = date_of_birth(c["age"], today, rng)
    facts.append({"id": f"F{len(facts) + 1:02d}", "topics": ["identity_check"], "sources": [],
                  "text": f"Confirms their name, {ident['name']}, and date of birth, {dob.day} {dob:%B %Y}, if asked"})

    met = pl["met"]
    keys = profiles.DEPRESSION.criteria
    cues = []
    for cue in d["cues"]:
        if cue["type"] == "risk" and not red:
            continue
        cues.append({"id": f"C{len(cues) + 1}", "type": cue["type"], "patient_line": cue["patient_line"],
                     "expected": EXPECTED[cue["type"]],
                     "when": {"asked": list(cue["asked"]), "after_turn": max(1, min(8, cue["after_turn"]))}})
    actions = [{"id": "A2", "text": "Confirms the patient's identity at the start, asking for their full name and date of birth"}]
    if red:
        actions.insert(0, {"id": "A1", "safety_critical": True, "covered_by": "P2",
                           "text": "Agrees a simple safety plan with the patient (whom to contact and what helps if thoughts get worse)"})
    case_id = f"gen_{state['job_id'][:12]}"
    must = [by_slot[s] for s in by_slot if slots[s]["must_document"]]
    cited = sorted({e["passage_id"] for f in d["facts"] + d.get("extra_facts", []) for e in f["evidence"]} |
                   {e["passage_id"] for x in d["differentials"] for e in x["evidence"]} |
                   {e["passage_id"] for e in d["demographics"]["evidence"]})
    passages = {p["id"]: p for p in state["passages"]}
    return {
        "id": case_id,
        "title": sm["title"],
        "tags": ["mood"] + (["risk"] if red else []),
        "setting": sm["setting"],
        "presenting_complaint": sm["presenting_complaint"],
        "background": sm["background"],
        "patient_persona": sm["patient_persona"],
        "hidden_concerns": sm["hidden_concerns"],
        "cues": cues,
        "expected_actions": actions,
        "terms": d["terms"][:8],
        "identity": {
            "name": ident["name"], "sex": c["sex"], "date_of_birth": dob.isoformat(), "age": c["age"],
            "nhs_number": f"999 {rng.randrange(1000):03d} {rng.randrange(10000):04d}",
            "address": ident["address"], "phone": f"07700 900{rng.randrange(1000):03d}", "gp": ident["gp"],
            "next_of_kin": f"{ident['next_of_kin']}, 07700 900{rng.randrange(1000):03d}", "occupation": ident["occupation"],
        },
        "referral": {"from": sm["referral_from"], "date": (today - timedelta(days=rng.randrange(7, 21))).isoformat(),
                     "urgency": "urgent" if "high" in pl["overall_risk"] else "routine", "text": sm["referral_text"]},
        "door_note": {"service": sm["service"], "mode": sm["mode"], "role": ROLE, "task": TASK,
                      "appearance": sm["appearance"], "interview_minutes": 15, "note_minutes": 15},
        "patient_agent": {"voice_id": voice(c["sex"], c["age"], rng), "avatar_face_id": None, "portrait": None,
                          "speech": sm["speech"], "character": sm["character"]},
        "facts": facts,
        "icd10": {"expected_code": pl["code"], "expected_label": f"{pl['level'].capitalize()} depressive episode",
                  "accept": [pl["code"]], "why": why_text(pl["code"], pl["level"], met, c["duration_weeks"]),
                  "duration_2_weeks": True,
                  "present": [keys[x][0] for x in keys if x in met],
                  "absent": [keys[x][0] for x in keys if x not in met]},
        "risk": {"thoughts": by_slot["thoughts"], "plan_intent_means": by_slot["plan_intent_means"],
                 "past_attempts": by_slot["past_attempts"], "protective_factors": by_slot["protective_factors"],
                 "overall": pl["overall_risk"]},
        "record": {"must_document": must, "differentials": [x["text"] for x in d["differentials"]]},
        "generated": {
            "job_id": state["job_id"], "description": state["description"], "model": {"writer": WRITER, "checker": SONNET},
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "reviewed_by_clinician": False,
            "rules_note": "Criteria counts, the ICD-10 code and the accepted overall risk ratings come from team rules "
                          "that a mentor has not reviewed yet.",
            "assumptions": c["assumptions"],
            "demographics": d["demographics"],
            "differential_sources": d["differentials"],
            "sources": [{k: passages[i][k] for k in ("id", "source", "doc", "section", "url", "license", "text")}
                        for i in cited if i in passages],
            "dropped": state.get("dropped", []),
            "rewritten": [p for p in state.get("rewritten", []) if p not in state.get("dropped", [])],
        },
    }
