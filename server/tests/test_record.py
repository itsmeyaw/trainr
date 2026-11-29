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


import re  # noqa: E402

from trainr_server import cases  # noqa: E402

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
    full = record.grade(_note(), case, asked=set(), llm=_fake_llm())
    assert full["grade"] == "A" and not full["capped"]
    capped = record.grade(_note(), case, asked=set(), llm=_fake_llm(absent={"F09"}))
    assert capped["grade"] == "D" and capped["capped"] and capped["cap_reason"]


def test_feedback_says_whether_a_missing_fact_was_asked_about():
    rep = record.grade(_note(), cases.load("depression_risk"), asked={"alcohol"}, llm=_fake_llm(absent={"F13", "F17"}))
    assert any(f["kind"] == "not_recorded" and "lager" in f["text"] for f in rep["feedback"])
    assert any(f["kind"] == "not_asked" and "mum had depression" in f["text"] for f in rep["feedback"])


def test_icd10_audit_flags_missed_and_wrongly_ticked_symptoms():
    note = _note()
    note["icd10"]["symptoms"].update(sleep=False, appetite=True)
    rep = record.grade(note, cases.load("depression_risk"), asked={"sleep"}, llm=_fake_llm())
    rows = {r["symptom"]: r for r in rep["icd10"]["rows"]}
    assert rows["sleep"]["status"] == "missed" and rows["sleep"]["asked"]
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
    rep = record.grade(note, cases.load("depression_risk"), asked=set(), llm=_fake_llm())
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

    rep = record.grade(note, cases.load("depression_risk"), asked=set(), llm=llm)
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

    rep = record.grade(note, cases.load("depression_risk"), asked=set(), llm=llm)
    assert next(f for f in rep["facts"] if f["id"] == "F09")["status"] == "unverified"
    assert rep["capped"] and rep["grade"] == "D"


def test_a_review_case_is_graded_with_the_review_rubric():
    first = record.grade(_note(), cases.load("depression_risk"), asked=set(), llm=_fake_llm())
    review = record.grade(_note(), cases.load("depression_risk_followup"), asked=set(), llm=_fake_llm())
    assert first["rubric_version"] == record.RUBRICS["assessment"]["version"]
    assert review["rubric_version"] == record.RUBRICS["review"]["version"]
    ids = {c["id"] for c in review["criteria"]}
    assert {"RV-C", "RV-M", "RV-R", "RV-D"} <= ids and not ids & {"RI-I", "RI-D", "RI-E", "RI-A"}
    assert [d["id"] for d in review["domains"]] == ["specialty", "review", "documentation"]
    assert review["grade"] == "A" and all(c["level"] for c in review["criteria"])
    capped = record.grade(_note(), cases.load("depression_risk_followup"), asked=set(), llm=_fake_llm(absent={"F09"}))
    assert capped["grade"] == "D" and capped["capped"]


def test_every_rubric_check_has_a_unique_id_the_judge_can_cite():
    for name, rb in record.RUBRICS.items():
        ids = [c["id"] for crit in rb["criteria"] for c in crit.get("checks", [])]
        assert len(ids) == len(set(ids)), name
        assert all(re.fullmatch(r"[A-Z]{2}-[A-Z0-9]+\.\d", i) for i in ids), name
        assert {c["domain"] for c in rb["criteria"]} == {d["id"] for d in rb["domains"]}, name


def test_the_judge_is_told_where_each_rubrics_checks_come_from():
    seen = []

    def llm(system, prompt, schema):
        seen.append(system)
        return _fake_llm()(system, prompt, schema)
    record.judge_checks(_note(), cases.load("depression_risk"), llm, runs=1)
    record.judge_checks(_note(), cases.load("depression_risk_followup"), llm, runs=1)
    assert "adapted from R-IDEA (clinical reasoning) and PDQI-9 (documentation quality).\n1. Use only" in seen[0]
    assert "adapted from a treatment review" in seen[1] and "R-IDEA" not in seen[1].split("## Case facts")[0]
