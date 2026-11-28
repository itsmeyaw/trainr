import pytest
from pydantic import ValidationError

from ground_truth import icd10_rules as r
from ground_truth.schema import Case, json_schema

CORE = r.DEPRESSIVE_EPISODE.group("core")
ADD = r.DEPRESSIVE_EPISODE.group("additional")


def crit(n_core: int, n_add: int) -> dict[str, dict]:
    met = set(CORE[:n_core]) | set(ADD[:n_add])
    return {cid: {"met": cid in met, "evidence": []} for cid in r.DEPRESSIVE_EPISODE.criterion_ids}


@pytest.mark.parametrize(
    ("n_core", "n_add", "expected"),
    [
        (2, 2, "F32.0"),
        (2, 3, "F32.1"),
        (2, 4, "F32.1"),  # severe needs all 3 core
        (3, 3, "F32.1"),  # severe needs >= 4 additional
        (3, 4, "F32.2"),
        (3, 7, "F32.2"),
        (1, 7, None),  # fewer than 2 core
        (2, 1, None),
        (0, 0, None),
    ],
)
def test_depressive_severity_thresholds(n_core, n_add, expected):
    assert r.classify_depressive_episode(crit(n_core, n_add), duration_weeks=6, past_mania=False) == expected


def test_duration_under_two_weeks_is_not_a_depressive_episode():
    assert r.classify_depressive_episode(crit(3, 7), duration_weeks=1.5, past_mania=False) is None
    assert r.classify_depressive_episode(crit(3, 7), duration_weeks=2, past_mania=False) == "F32.2"


def test_past_hypomania_makes_it_bipolar_even_with_past_depressions():
    assert r.classify_depressive_episode(crit(2, 3), 6, past_mania=True) == "F31.3"
    assert r.classify_depressive_episode(crit(2, 2), 6, past_mania=True) == "F31.3"
    assert r.classify_depressive_episode(crit(3, 4), 6, past_mania=True, past_depressive_episodes=2) == "F31.4"


def test_past_depression_makes_it_recurrent():
    assert r.classify_depressive_episode(crit(2, 3), 6, past_mania=False, past_depressive_episodes=1) == "F33.1"
    assert r.classify_depressive_episode(crit(3, 5), 6, past_mania=False, past_depressive_episodes=1) == "F33.2"


def test_criteria_input_forms_are_equivalent():
    as_dicts = crit(2, 3)
    as_bools = {k: v["met"] for k, v in as_dicts.items()}
    assert r.classify_depressive_episode(as_dicts, 6, False) == r.classify_depressive_episode(as_bools, 6, False)


def test_unknown_criterion_id_is_an_error_not_silently_ignored():
    with pytest.raises(ValueError, match="unknown criterion"):
        r.classify_depressive_episode({"F32_core_depresed_mood": True}, 6, False)


def test_evaluate_explains_why():
    res = r.evaluate(r.DEPRESSIVE_EPISODE, r.met_ids(crit(1, 7)), r.Course(duration_weeks=6))
    assert res.code is None and any("not met" in x for x in res.reasons)


def test_rule_registry_is_consistent():
    all_ids = [c.id for rule in r.RULES.values() for c in rule.criteria]
    assert len(all_ids) == len(set(all_ids)), "criterion ids must be unique across rules"
    for rule in r.RULES.values():
        for c in rule.criteria:
            assert c.lay_questions, f"{c.id} needs at least one lay-language question"
        for q in rule.course_questions:
            assert q in r.Course.model_fields, f"{rule.id}: course_questions key {q} is not a Course field"
    assert r.rule_for_code("F32.1") is r.DEPRESSIVE_EPISODE
    assert r.rule_for_code("F31.3") is r.DEPRESSIVE_EPISODE
    assert r.rule_for_code("F20.0") is r.SCHIZOPHRENIA
    assert r.rule_for_code("F60.3") is None


def test_lay_questions_do_not_use_their_own_jargon():
    for rule in r.RULES.values():
        for c in rule.criteria:
            for q in c.lay_questions:
                assert not [j for j in c.jargon if j.lower() in q.text.lower()], (c.id, q.text)
                assert q.source, (c.id, q.text)


MINIMAL = {
    "id": "case_999",
    "version": 1,
    "title": "Test",
    "setting": "Outpatient",
    "referral_note": "Referred by GP.",
    "patient": {"name": "Test Person", "age": 30, "gender": "female", "occupation": "Teacher",
                "personality": "Reserved", "speech_style": "Quiet"},
    "diagnosis": {"icd10": "F32.1", "label": "Moderate depressive episode"},
    "course": {"duration_weeks": 6},
    "criteria": {},
    "facts": {"fact_x": {"section": "presenting_complaint", "text": "Low mood.", "patient_wording": "I feel low.",
                         "reveal": "spontaneous", "reveal_condition": "None"}},
    "risk": {"suicidal_ideation": "none", "plan": False, "means": False, "reveal_condition": "When asked"},
    "explanation": {"key_points": ["It's a treatable illness."], "next_step": "Follow-up", "patient_ideas": "Burnout",
                    "patient_concerns": "Being weak", "patient_expectations": "Sleep better"},
}


def test_minimal_case_parses_and_typos_are_rejected():
    Case.model_validate(MINIMAL)
    with pytest.raises(ValidationError):
        Case.model_validate({**MINIMAL, "refferal_note": "typo"})
    with pytest.raises(ValidationError):
        Case.model_validate({**MINIMAL, "diagnosis": {"icd10": "depression", "label": "x"}})


def test_json_schema_exports():
    s = json_schema()
    assert s["title"] == "Case" and "criteria" in s["properties"]


# --- other disorders ---------------------------------------------------------------------------------

def _met(rule, ids):
    return {cid: cid in ids for cid in rule.criterion_ids}


def test_alcohol_dependence_needs_three_and_harmful_use_is_the_fallback():
    rule = r.ALCOHOL
    c = r.Course(duration_weeks=52)
    assert r.classify(rule.id, _met(rule, {"F10_craving", "F10_impaired_control", "F10_tolerance"}), c) == "F10.2"
    assert r.classify(rule.id, _met(rule, {"F10_craving", "F10_harm_to_health"}), c) == "F10.1"
    assert r.classify(rule.id, _met(rule, {"F10_craving"}), c) is None


def test_panic_needs_pattern_and_four_symptoms_within_a_month():
    rule = r.PANIC_DISORDER
    pattern = set(rule.group("pattern"))
    four = set(rule.group("attack_symptom")[:4])
    assert r.classify(rule.id, _met(rule, pattern | four), r.Course(duration_weeks=6)) == "F41.0"
    assert r.classify(rule.id, _met(rule, pattern | four), r.Course(duration_weeks=2)) is None
    assert r.classify(rule.id, _met(rule, pattern | set(list(four)[:3])), r.Course(duration_weeks=6)) is None
    assert r.classify(rule.id, _met(rule, (pattern - {"F41_panic_unpredictable"}) | four), r.Course(duration_weeks=6)) is None


def test_gad_needs_all_three_groups_for_six_months():
    rule = r.GAD
    ok = {"F41_gad_worry", "F41_gad_restless", "F41_gad_autonomic"}
    assert r.classify(rule.id, _met(rule, ok), r.Course(duration_weeks=30)) == "F41.1"
    assert r.classify(rule.id, _met(rule, ok), r.Course(duration_weeks=8)) is None
    assert r.classify(rule.id, _met(rule, ok - {"F41_gad_autonomic"}), r.Course(duration_weeks=30)) is None


def test_ptsd_and_adjustment_depend_on_onset_after_the_event():
    ptsd = _met(r.PTSD, {"F43_ptsd_trauma", "F43_ptsd_intrusions"})
    assert r.classify("ptsd", ptsd, r.Course(duration_weeks=10, weeks_from_stressor_to_onset=4)) == "F43.1"
    assert r.classify("ptsd", ptsd, r.Course(duration_weeks=10, weeks_from_stressor_to_onset=40)) is None
    assert r.classify("ptsd", ptsd, r.Course(duration_weeks=10)) is None  # onset unknown
    adj = _met(r.ADJUSTMENT, {"F43_adj_stressor", "F43_adj_impairment", "F43_adj_depressed"})
    assert r.classify("adjustment", adj, r.Course(duration_weeks=6, weeks_from_stressor_to_onset=2)) == "F43.2"
    assert r.classify("adjustment", adj, r.Course(duration_weeks=6, weeks_from_stressor_to_onset=8)) is None


def test_schizophrenia_one_of_a_to_d_or_two_of_e_to_h_for_a_month():
    rule = r.SCHIZOPHRENIA
    c = r.Course(duration_weeks=8)
    assert r.classify(rule.id, _met(rule, {"F20_c_commenting_voices", "F20_paranoid_predominant"}), c) == "F20.0"
    assert r.classify(rule.id, _met(rule, {"F20_c_commenting_voices"}), c) == "F20.9"
    assert r.classify(rule.id, _met(rule, {"F20_e_persistent_hallucinations", "F20_h_negative"}), c) == "F20.9"
    assert r.classify(rule.id, _met(rule, {"F20_h_negative"}), c) is None
    assert r.classify(rule.id, _met(rule, {"F20_c_commenting_voices"}), r.Course(duration_weeks=2)) is None


# --- validator ---------------------------------------------------------------------------------------

import copy
import json
from pathlib import Path

from ground_truth import amdp
from ground_truth.validate import validate_case

CASE_001 = json.loads((Path(__file__).parents[1] / "scenarios/ground_truth/case_001.json").read_text())


def _errors(data):
    return [i.check for i in validate_case(data).errors]


def test_case_001_is_valid():
    rep = validate_case(CASE_001)
    assert rep.ok, rep.render()


def test_validator_catches_wrong_diagnosis():
    d = copy.deepcopy(CASE_001)
    d["diagnosis"]["icd10"] = "F32.2"
    assert "diagnosis" in _errors(d)


def test_validator_catches_bipolar_trap():
    d = copy.deepcopy(CASE_001)
    d["course"]["past_manic_or_hypomanic_episode"] = True
    assert "diagnosis" in _errors(d)  # rules now say F31.3
    d["diagnosis"]["icd10"] = "F31.3"
    assert "diagnosis" not in _errors(d)


def test_validator_catches_missing_evidence_and_dangling_refs():
    d = copy.deepcopy(CASE_001)
    d["criteria"]["F32_add_sleep"]["evidence"] = []
    d["cues"][0]["linked_facts"].append("fact_nope")
    d["criteria"].pop("F32_add_appetite")
    errs = validate_case(d).errors
    msgs = " | ".join(i.message for i in errs)
    assert "F32_add_sleep' is met but has no evidence" in msgs
    assert "fact_nope" in msgs
    assert "F32_add_appetite' missing" in msgs


def test_validator_catches_amdp_inconsistency():
    d = copy.deepcopy(CASE_001)
    d["amdp_findings"]["hopeless"] = "absent"  # fact_pessimism supports it
    d["amdp_findings"]["euphoric"] = "mild"  # no fact supports it
    d["facts"]["fact_low_mood"]["amdp"].append("made_up_item")
    msgs = " | ".join(i.message for i in validate_case(d).errors)
    assert "marks it absent" in msgs and "euphoric = mild" in msgs and "made_up_item" in msgs


def test_validator_catches_risk_mismatch_and_schema_errors():
    d = copy.deepcopy(CASE_001)
    d["risk"]["suicidal_ideation"] = "none"
    assert "risk" in _errors(d)
    d = copy.deepcopy(CASE_001)
    d["facts"]["fact_low_mood"]["reveal"] = "sometimes"
    assert _errors(d) == ["schema"]


def test_case_001_amdp_items_are_known():
    for item in CASE_001["amdp_findings"]:
        assert amdp.is_item(item)


# --- transcripts -------------------------------------------------------------------------------------

from ground_truth.form_check import check_form, form_options
from ground_truth.schema import DiagnosisForm, ScoringTranscript, load_case

TRANSCRIPTS = sorted((Path(__file__).parent / "transcripts").glob("case_*.json"))


@pytest.mark.parametrize("path", TRANSCRIPTS, ids=lambda p: p.stem)
def test_transcript_matches_its_case(path):
    t = ScoringTranscript.model_validate_json(path.read_text())
    case = load_case(Path(__file__).parents[1] / f"scenarios/ground_truth/{t.case_id}.json")
    cue_ids = {c.id for c in case.cues}
    mc_ids = {m.id for m in case.must_cover}
    assert set(t.expected.cues) == cue_ids
    assert {x.cue for x in t.transcript if x.cue} <= cue_ids
    assert set(t.expected.criteria_elicited) <= set(case.criteria)
    assert set(t.expected.must_cover_addressed) | set(t.expected.must_cover_missed) == mc_ids
    assert not set(t.expected.must_cover_addressed) & set(t.expected.must_cover_missed)
    rule = r.rule_for_code(case.diagnosis.icd10)
    met = {c for c in t.expected.criteria_elicited if case.criteria[c].met}
    assert r.evaluate(rule, met, case.course).code == t.expected.computed_from_elicited
    assert set(t.expected.facts_revealed) <= set(case.facts)
    res = check_form(case, t.form, t.expected.facts_revealed)
    assert res.diagnosis == t.expected.diagnosis
    assert res.total == t.expected.form_points


def test_there_are_good_poor_and_missed_risk_transcripts_for_case_001():
    assert {p.stem for p in TRANSCRIPTS} >= {"case_001_good", "case_001_poor", "case_001_missed_risk"}


# --- generator (no LLM: sampler + retry loop with a fake) ---------------------------------------------

from ground_truth import generate as gen


@pytest.mark.parametrize("code", sorted(c for codes in r.coverage().values() for c in codes))
def test_sampler_always_yields_the_requested_code(code):
    for seed in range(3):
        s = gen.sample_diagnosis(code, seed=seed)
        assert r.evaluate(s.rule, s.met, s.course).code == code


def test_generate_retries_with_the_report_and_cannot_change_the_diagnosis():
    case = CASE_001
    sample = gen.Sample("F32.1", r.DEPRESSIVE_EPISODE, r.met_ids(case["criteria"]), r.Course(**case["course"]))
    prompts = []
    wrong_dx = {**copy.deepcopy(case), "diagnosis": {**case["diagnosis"], "icd10": "F32.2"}}
    replies = iter(["not json at all", json.dumps(wrong_dx)])

    def fake(prompt):
        prompts.append(prompt)
        return next(replies)

    data, report, _ = gen.generate("F32.1", sample=sample, case_id="case_900", complete_fn=fake)
    assert report.ok and data["diagnosis"]["icd10"] == "F32.1" and data["id"] == "case_900"
    assert len(prompts) == 2 and "failed validation" in prompts[1]


def test_prompt_contains_fixed_criteria_and_standard_items():
    s = gen.sample_diagnosis("F41.0", seed=1)
    p = gen.build_prompt(s, "irritable lawyer")
    assert "F41_panic_recurrent_attacks: MET" in p and "std_suicidality" in p and "irritable lawyer" in p


def test_sampler_leaves_unrelated_course_fields_neutral():
    for seed in range(20):
        c = gen.sample_diagnosis("F10.2", seed=seed).course
        assert not c.past_manic_or_hypomanic_episode and c.past_depressive_episodes == 0
        assert c.weeks_from_stressor_to_onset is None


# --- diagnosis form ----------------------------------------------------------------------------------


def _form(icd10="F32.1", **over):
    from ground_truth import amdp

    findings = {k: v for k, v in CASE_001["amdp_findings"].items() if v != "absent"}
    abnormal = {amdp.section_of(i) for i in findings}
    base = {"diagnoses": [{"icd10": icd10, "certainty": "G"}],
            "criteria_met": [k for k, v in CASE_001["criteria"].items() if v["met"]],
            "differentials_excluded": ["F43.2", "F31", "F33", "F10", "E03"],
            "risk": {"suicidality": "passive_death_wish", "plan": False, "credibly_distanced": True,
                     "able_to_make_agreements": True, "safety_plan_agreed": True},
            "psychopathology": {"findings": findings, "leading_syndrome": "depressive",
                                "sections_normal": [s for s in amdp.SECTIONS if s not in abnormal and s != "substance"]},
            "further_diagnostics": ["standardized_questionnaire", "medication_review"],
            "treatment": ["psychoeducation", "psychotherapy", "emergency_plan", "intensified_contact"],
            "setting": "outpatient", "shared_decision": True}
    return DiagnosisForm.model_validate({**base, **over})


def test_perfect_form_scores_100_and_outcomes_are_graded():
    case = Case.model_validate(CASE_001)
    assert check_form(case, _form()).total == 100
    assert check_form(case, _form(icd10="F32.0")).diagnosis == "wrong_severity"
    assert check_form(case, _form(icd10="F33.1")).diagnosis == "wrong_course"
    assert check_form(case, _form(icd10="F31.3")).diagnosis == "wrong_course"
    assert check_form(case, _form(icd10="F41.1")).diagnosis == "wrong"


def test_form_consistency_check_uses_the_students_own_ticks():
    case = Case.model_validate(CASE_001)
    few = _form(criteria_met=["F32_core_depressed_mood"], course={"duration_weeks": 9})
    assert check_form(case, few).reasoning_consistent is False
    assert check_form(case, _form(course={"duration_weeks": 9})).reasoning_consistent is True


def test_form_options_cover_every_encoded_code_without_revealing_the_case():
    codes = {o["code"] for o in form_options()}
    assert codes == {c for cs in r.coverage().values() for c in cs}


def test_preview_renders_every_fact():
    from ground_truth.preview import render

    text = render(Case.model_validate(CASE_001))
    assert all(f["patient_wording"] in text for f in CASE_001["facts"].values())
    assert "Rules compute: **F32.1**" in text


def test_right_answer_without_asking_scores_lower_than_grounded_reasoning():
    case = Case.model_validate(CASE_001)
    form = _form()
    everything = list(CASE_001["facts"])
    grounded = check_form(case, form, everything)
    guessed = check_form(case, form, ["fact_low_mood", "fact_no_enjoyment"])  # barely talked to the patient
    assert grounded.total == 100
    assert guessed.diagnosis == "correct" and guessed.total <= grounded.total - 20
    assert "F32_add_self_harm" in guessed.criteria_guessed and "F31" in guessed.differentials_unasked
    assert any("never came up in the conversation" in f for f in guessed.feedback)


# --- guidelines (NVL) -------------------------------------------------------------------------------

from ground_truth.guidelines import management_for, suicidality_level


def test_nvl_treatment_by_severity():
    assert management_for("F32.0").treatment_one_of == ["low_intensity_intervention", "internet_based_intervention"]
    assert "antidepressant" in management_for("F32.0").treatment_not_recommended  # NVL 5-4
    assert set(management_for("F32.1").treatment_one_of) == {"psychotherapy", "antidepressant"}  # NVL 5-8
    assert management_for("F32.2").treatment_one_of == ["combination_therapy"]  # NVL 5-13
    assert management_for("F33.1") is not None and management_for("F31.3") is None and management_for("F41.0") is None


def test_nvl_suicidality_levels_drive_setting():
    assert suicidality_level("passive", False) == "passive_death_wish"
    assert suicidality_level("active", True) == "plans_or_preparation"
    m = management_for("F32.1", "passive_death_wish")
    assert m.setting == "outpatient" and "emergency_plan" in m.treatment_required
    m = management_for("F32.1", "plans_or_preparation")
    assert m.setting == "inpatient" and "inpatient_admission" in m.treatment_required  # NVL 12-5


def test_form_penalises_non_guideline_treatment_and_overdiagnostics():
    case = Case.model_validate(CASE_001)
    good = check_form(case, _form())
    bad = check_form(case, _form(treatment=["benzodiazepine", "watchful_waiting"], further_diagnostics=["cranial_imaging"],
                                 setting="inpatient", shared_decision=False))
    assert good.points["treatment"] == 10 and bad.points["treatment"] == 0 and bad.points["diagnostics"] == 0
    assert any("not indicated without red flags" in f for f in bad.feedback)


def test_parts_without_ground_truth_are_left_out_and_total_is_scaled():
    d = copy.deepcopy(CASE_001)
    d["management"] = None
    res = check_form(Case.model_validate(d), _form())
    assert "treatment" not in res.points and res.total == 100


def test_realistic_form_details():
    case = Case.model_validate(CASE_001)
    # a differential coded with certainty A (ausgeschlossen) counts as ruled out
    a_coded = _form(differentials_excluded=[], diagnoses=[{"icd10": "F32.1", "certainty": "G"}, {"icd10": "F31", "certainty": "A"}])
    assert "F31" not in " ".join(f for f in check_form(case, a_coded).feedback if f.startswith("Differential not ruled out"))
    # the main diagnosis is the first G/V entry
    assert a_coded.icd10 == "F32.1"
    # marking a section unremarkable although it has findings is reported
    from ground_truth import amdp
    wrong = _form(psychopathology={"findings": {"depressed": "moderate"}, "sections_normal": ["danger"], "leading_syndrome": "depressive"})
    fb = check_form(case, wrong).feedback
    assert any("marked unremarkable" in f and "suicidal_tendencies" in f for f in fb)
    assert any("leading syndrome" in f for f in check_form(case, _form(psychopathology={"findings": {}})).feedback)
