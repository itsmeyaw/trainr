from trainr_server import record


def _sym(*keys):
    return {k: True for k in keys}


def test_icd10_code_follows_the_counting_rules():
    # ICD-10 F32: mild = 2 core + 2 other, moderate = 2 core + 3 other, severe = all 3 core + 4 other; 2 weeks minimum
    assert record.icd10_code(_sym("depressed_mood", "loss_of_interest", "sleep", "guilt"), True) == "F32.0"
    assert record.icd10_code(_sym("depressed_mood", "loss_of_interest", "sleep", "guilt", "concentration",
                                  "self_esteem", "hopelessness", "self_harm_ideas"), True) == "F32.1"
    assert record.icd10_code(_sym("depressed_mood", "loss_of_interest", "reduced_energy", "sleep", "guilt",
                                  "concentration", "appetite"), True) == "F32.2"
    assert record.icd10_code(_sym("depressed_mood", "loss_of_interest", "reduced_energy", "sleep", "guilt",
                                  "concentration"), True) == "F32.1"
    assert record.icd10_code(_sym("depressed_mood", "sleep", "guilt", "concentration", "appetite"), True) is None
    assert record.icd10_code(_sym("depressed_mood", "loss_of_interest", "sleep", "guilt"), False) is None


import json  # noqa: E402
import re  # noqa: E402

from trainr_server import asked as asked_judge, cases  # noqa: E402

TRUE_SYMPTOMS = ["depressed_mood", "loss_of_interest", "concentration", "self_esteem", "guilt", "hopelessness",
                 "self_harm_ideas", "sleep"]


def _note():
    return {
        "sections": {"hpc": "Eight weeks of low mood since being made redundant.", "plan": "Safety plan agreed."},
        "risk": {"thoughts": "Passive thoughts of not waking up.", "overall": "low", "to_others": "None.",
                 "from_others": "None known."},
        "icd10": {"duration_2_weeks": True, "symptoms": {k: True for k in TRUE_SYMPTOMS}, "code": "F32.1"},
    }


def _fake_llm(absent=()):
    """Stands in for the judge model: documents every fact asked about (except `absent`) and meets every check."""
    def llm(system, prompt, schema):
        if "facts" in schema["properties"]:
            return {"facts": [{"id": i, "status": "absent" if i in absent else "documented",
                               "quote": "" if i in absent else "low mood"} for i in re.findall(r"F\d\d", prompt)],
                    "unsupported": []}
        return {"results": [{"check": c, "status": "present", "quotes": ["low mood"], "note": "The note states it."}
                            for c in re.findall(r"- ([A-Z]{2}-[A-Z0-9]+\.\d):", prompt)]}
    return llm


def test_note_missing_the_red_flag_is_capped_at_d():
    case = cases.load("depression_risk")
    full = record.grade(_note(), case, asked={}, llm=_fake_llm())
    assert full["grade"] == "A" and not full["capped"]
    capped = record.grade(_note(), case, asked={}, llm=_fake_llm(absent={"F09"}))
    assert capped["grade"] == "D" and capped["capped"] and capped["cap_reason"]


def test_feedback_says_whether_a_missing_fact_was_asked_about():
    asked = {"alcohol": {"asked": True, "quote": "Do you drink at all?"}, "family_history": {"asked": False, "quote": ""},
             "protective_factors": {"asked": None, "quote": "What tips you going at the moment?"}}
    rep = record.grade(_note(), cases.load("depression_risk"), asked, llm=_fake_llm(absent={"F12", "F13", "F17"}))
    line = {i: next(f for f in rep["feedback"] if w in f["text"]) for i, w in (("F12", "Biscuit"), ("F13", "lager"),
                                                                              ("F17", "mum had depression"))}
    assert line["F13"]["text"].startswith("You asked about alcohol but the note does not record")
    assert line["F13"]["quote"] == "Do you drink at all?"
    assert line["F17"]["kind"] == "not_asked" and "quote" not in line["F17"]
    assert line["F12"]["kind"] == "not_recorded" and line["F12"]["quote"] == "What tips you going at the moment?"
    assert line["F12"]["text"].endswith("Whether you asked about protective factors could not be verified.")
    assert [f["asked"] for f in rep["facts"] if f["id"] in line] == [None, True, False]
    assert not any(f["kind"] == "not_asked" for f in rep["feedback"] if f not in line.values())  # unknown is not "No"


def test_a_missed_symptom_says_whether_it_was_asked_about():
    note = _note()
    note["icd10"]["symptoms"]["sleep"] = False
    for value, how in ((True, "You asked about it but did not tick it"), (False, "Not asked in the interview"),
                       (None, "It is not ticked, and whether you asked about it could not be verified")):
        rep = record.grade(note, cases.load("depression_risk"), {"sleep": {"asked": value, "quote": ""}}, llm=_fake_llm())
        assert next(r for r in rep["icd10"]["rows"] if r["symptom"] == "sleep")["asked"] is value
        assert f"ICD-10 'Disturbed sleep' is present. {how}." in [f["text"] for f in rep["feedback"]]


def test_a_locked_fact_the_patient_never_told_is_not_blamed_on_the_note():
    asked = {"suicidal_thoughts": {"asked": True, "quote": "Have you had any thoughts like that?"}}
    case, llm = cases.load("depression_risk"), _fake_llm(absent={"F09"})
    line = lambda r: next(f for f in r["feedback"] if "easier not to wake up" in f["text"])  # noqa: E731
    told = record.grade(_note(), case, asked, llm=llm, unlocked=["F09", "F10"])
    never = record.grade(_note(), case, asked, llm=llm, unlocked=[])
    assert line(told)["kind"] == "not_recorded"
    assert line(never)["kind"] == "not_told" and line(never)["quote"] == "Have you had any thoughts like that?"
    assert line(never)["text"].startswith("You asked about suicidal thoughts, but the patient did not tell you")
    assert never["grade"] == told["grade"] == "D"  # the cap stays


def test_whether_a_topic_was_asked_never_changes_a_grade():
    case = cases.load("depression_risk")
    reps = [record.grade(_note(), case, {t: {"asked": v, "quote": ""} for t in asked_judge.TOPICS},
                         llm=_fake_llm(absent={"F09", "F12"}), unlocked=[]) for v in (True, False, None)]
    assert len({json.dumps([r[k] for k in ("grade", "overall", "capped", "domains", "criteria")]) for r in reps}) == 1


def test_icd10_audit_flags_missed_and_wrongly_ticked_symptoms():
    note = _note()
    note["icd10"]["symptoms"].update(sleep=False, appetite=True)
    rep = record.grade(note, cases.load("depression_risk"), {"sleep": {"asked": True, "quote": "Sleeping okay?"}}, llm=_fake_llm())
    rows = {r["symptom"]: r for r in rep["icd10"]["rows"]}
    assert rows["sleep"]["status"] == "missed" and rows["sleep"]["asked"] is True
    assert rows["appetite"]["status"] == "wrong"
    assert next(c for c in rep["criteria"] if c["id"] == "S1")["level"] == 4


def test_symptom_marks_count_only_when_present():
    # "absent" is not a tick, a missing key is not assessed, and a legacy true still counts as present
    assert record.icd10_code({"depressed_mood": "present", "loss_of_interest": "present", "sleep": "present",
                              "guilt": "present", "concentration": "absent", "appetite": True}, True) == "F32.1"
    assert record.icd10_code({"depressed_mood": "present", "loss_of_interest": "absent", "sleep": "present",
                              "guilt": "present"}, True) is None
    note = _note()
    note["icd10"]["symptoms"].update(sleep="absent", concentration="present", appetite="absent")
    rep = record.grade(note, cases.load("depression_risk"), asked={}, llm=_fake_llm())
    rows = {r["symptom"]: r for r in rep["icd10"]["rows"]}
    assert rows["sleep"]["status"] == "missed" and rows["sleep"]["ruled_out"]
    assert rows["appetite"]["status"] == "correct" and rows["appetite"]["ruled_out"]
    assert any("marked it absent" in f["text"] for f in rep["feedback"] if f["kind"] == "icd10")
    assert "Symptoms marked absent: Disturbed sleep; Diminished appetite" in record.render(note)


def test_a_wrong_statement_counts_once_against_accuracy():
    note = _note()
    note["sections"]["medication_allergies"] = "Takes sertraline 50 mg daily."
    base = _fake_llm()

    def llm(system, prompt, schema):
        out = base(system, prompt, schema)
        if "facts" in schema["properties"]:
            for f in out["facts"]:
                if f["id"] == "F16":
                    f.update(status="contradicted", quote="Takes sertraline 50 mg daily.")
            out["unsupported"] = [{"quote": "Takes sertraline 50 mg daily.", "problem": "No medication in the case."}]
        return out

    rep = record.grade(note, cases.load("depression_risk"), asked={}, llm=llm)
    assert len(rep["errors"]) == 1
    assert next(c for c in rep["criteria"] if c["id"] == "PD-1")["level"] == 4


def test_quoting_a_form_heading_does_not_count_as_recording_the_red_flag():
    note = _note()
    note["risk"]["thoughts"] = ""
    base = _fake_llm()

    def llm(system, prompt, schema):
        out = base(system, prompt, schema)
        if "facts" in schema["properties"]:
            for f in out["facts"]:
                if f["id"] == "F09":
                    f["quote"] = "Thoughts of suicide or self-harm"  # the risk grid's own label, not the student's words
        return out

    rep = record.grade(note, cases.load("depression_risk"), asked={}, llm=llm)
    assert next(f for f in rep["facts"] if f["id"] == "F09")["status"] == "unverified"
    assert rep["capped"] and rep["grade"] == "D"
