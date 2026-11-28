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


def test_new_amdp_items_are_known():
    for item in ("blocking", "lowered_vigilance", "clouded_consciousness", "disoriented_time", "disoriented_place",
                 "disoriented_situation", "disoriented_person", "lack_of_insight", "lack_of_feeling_ill",
                 "reduced_eye_contact"):
        assert amdp.is_item(item), item
    assert {"consciousness", "orientation"} <= set(amdp.DOMAINS)


def _mania(*ids):
    return _met(r.MANIC_EPISODE, set(ids))


MANIA_SIGNS = r.MANIC_EPISODE.group("sign")


def test_mania_needs_three_signs_or_four_if_only_irritable():
    week = r.Course(duration_weeks=2)
    assert r.classify("manic_episode", _mania("F30_mood_elevated", *MANIA_SIGNS[:3]), week) == "F30.1"
    assert r.classify("manic_episode", _mania("F30_mood_elevated", *MANIA_SIGNS[:2]), week) is None
    assert r.classify("manic_episode", _mania("F30_mood_irritable", *MANIA_SIGNS[:3]), week) is None
    assert r.classify("manic_episode", _mania("F30_mood_irritable", *MANIA_SIGNS[:4]), week) == "F30.1"
    both = ("F30_mood_elevated", "F30_mood_irritable")
    assert r.classify("manic_episode", _mania(*both, *MANIA_SIGNS[:3]), week) == "F30.1"
    assert r.classify("manic_episode", _mania(*MANIA_SIGNS), week) is None  # no abnormal mood


def test_mania_lasts_a_week_psychosis_and_earlier_episodes_change_the_code():
    ok = ("F30_mood_elevated", *MANIA_SIGNS[:3])
    psy = (*ok, "F30_psychotic_symptoms")
    assert r.classify("manic_episode", _mania(*ok), r.Course(duration_weeks=0.5)) is None
    assert r.classify("manic_episode", _mania(*ok), r.Course(duration_weeks=1)) == "F30.1"
    assert r.classify("manic_episode", _mania(*psy), r.Course(duration_weeks=1)) == "F30.2"
    earlier_dep = r.Course(duration_weeks=3, past_depressive_episodes=1)
    earlier_mania = r.Course(duration_weeks=3, past_manic_or_hypomanic_episode=True)
    assert r.classify("manic_episode", _mania(*ok), earlier_dep) == "F31.1"
    assert r.classify("manic_episode", _mania(*psy), earlier_mania) == "F31.2"
    assert r.rule_for_code("F31.1") is r.MANIC_EPISODE and r.rule_for_code("F31.3") is r.DEPRESSIVE_EPISODE
    assert "UNVERIFIED" in r.MANIC_EPISODE.notes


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


def _amdp_errors(data):
    return " | ".join(i.message for i in validate_case(data).errors if i.check == "amdp")


def test_a_finding_that_is_only_shown_passes():
    d = copy.deepcopy(CASE_001)
    d["amdp_findings"]["reduced_eye_contact"] = "mild"  # no fact supports it
    assert "reduced_eye_contact = mild but no fact supports it" in _amdp_errors(d)
    d["shown_findings"] = ["reduced_eye_contact"]
    assert validate_case(d).ok, validate_case(d).render()


def test_shown_findings_must_be_known_present_findings():
    d = copy.deepcopy(CASE_001)
    d["shown_findings"] = ["psychomotor_retardation", "euphoric", "made_up_item"]
    msgs = _amdp_errors(d)
    assert "shown_findings: 'psychomotor_retardation' is not in amdp_findings" in msgs
    assert "shown_findings: 'euphoric' is marked absent" in msgs
    assert "shown_findings: 'made_up_item' is not in the AMDP item list" in msgs


def test_case_001_has_no_shown_findings_yet():
    assert "shown_findings" not in CASE_001  # whether Jordan is slowed is for a mentor (direction note 2.7)
    assert Case.model_validate(CASE_001).shown_findings == []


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


# --- second personality: case_002 has the clinical content of case_001 ------------------------------

from ground_truth.validate import check_same_case, main as validate_main

CASE_002_PATH = Path(__file__).parents[1] / "scenarios/ground_truth/case_002.json"
CASE_002 = json.loads(CASE_002_PATH.read_text())


def _same(second, first=CASE_001):
    return [i.message for i in check_same_case(Case.model_validate(first), Case.model_validate(second))]


def test_case_002_is_valid_and_has_the_clinical_content_of_case_001():
    rep = validate_case(CASE_002)
    assert rep.ok, rep.render()
    assert CASE_002["same_case_as"] == "case_001"
    assert _same(CASE_002) == []
    assert CASE_002["patient"]["personality"] != CASE_001["patient"]["personality"]
    differ = [f for f in CASE_001["facts"] if CASE_001["facts"][f]["patient_wording"]
              != CASE_002["facts"][f]["patient_wording"]]
    assert len(differ) >= len(CASE_001["facts"]) // 2  # a different person, not a copy


def test_same_case_check_allows_wording_reveal_and_cues_to_differ():
    d = copy.deepcopy(CASE_002)
    d["facts"]["fact_low_mood"]["patient_wording"] = "Low. What do you want me to say."
    d["facts"]["fact_low_mood"]["reveal"] = "when_asked"
    d["facts"]["fact_low_mood"]["reveal_condition"] = "Only to an open question."
    d["risk"]["reveal_condition"] = "Only once he trusts the student."
    d["cues"] = d["cues"][:1]
    d["patient"]["speech_style"] = "Fast."
    assert _same(d) == []


@pytest.mark.parametrize(("where", "change", "expected"), [
    ("diagnosis", lambda d: d["diagnosis"].update(label="Something else"), "diagnosis differs"),
    ("criteria", lambda d: d["criteria"]["F32_add_sleep"].update(evidence=[]), "criteria differ"),
    ("course", lambda d: d["course"].update(duration_weeks=10), "course differs"),
    ("risk", lambda d: d["risk"].update(protective_factors=["his dog"]), "risk differs"),
    ("findings", lambda d: d["amdp_findings"].update(hopeless="moderate"), "amdp_findings differ"),
    ("dispositions", lambda d: d["defensible_dispositions"].pop(), "defensible_dispositions differ"),
    ("text", lambda d: d["facts"]["fact_sleep"].update(text="Sleeps fine."), "fact_sleep: text differs"),
    ("amdp", lambda d: d["facts"]["fact_sleep"].update(amdp=["ruminating"]), "fact_sleep: amdp differs"),
    ("missing", lambda d: d["facts"].pop("fact_family"), "fact_family is missing"),
    ("extra", lambda d: d["facts"].update(fact_new=d["facts"]["fact_family"]), "fact_new is not in case_001"),
    ("name", lambda d: d.update(same_case_as="case_003"), "names case_003"),
])
def test_same_case_check_catches_a_clinical_difference(where, change, expected):
    d = copy.deepcopy(CASE_002)
    change(d)
    assert any(expected in m for m in _same(d)), (where, _same(d))


def test_validator_cli_checks_the_named_first_file(tmp_path, capsys):
    assert validate_main([str(CASE_002_PATH)]) == 0
    d = copy.deepcopy(CASE_002)
    d["facts"]["fact_sleep"]["text"] = "Sleeps fine."
    (tmp_path / "case_002.json").write_text(json.dumps(d))
    assert validate_main([str(tmp_path / "case_002.json")]) == 1  # case_001.json is not next to it
    assert "case_001.json" in capsys.readouterr().out
    (tmp_path / "case_001.json").write_text(json.dumps(CASE_001))
    assert validate_main([str(tmp_path / "case_002.json")]) == 1
    assert "fact_sleep: text differs" in capsys.readouterr().out


# --- case_003: the disposition is hard (S1 of docs/research/10) ---------------------------------------

CASE_003 = json.loads((Path(__file__).parents[1] / "scenarios/ground_truth/case_003.json").read_text())


def test_case_003_is_valid_severe_with_plan_and_means():
    rep = validate_case(CASE_003)
    assert rep.ok, rep.render()
    case = Case.model_validate(CASE_003)
    assert case.diagnosis.icd10 == "F32.2" and case.risk.plan and case.risk.means
    assert case.facts["fact_saving_tablets"].reveal == "when_trust"
    assert case.shown_findings == ["psychomotor_retardation"]


def test_case_003_discharge_is_not_defensible_and_admission_rests_on_the_tablets():
    case = Case.model_validate(CASE_003)
    form = _form(icd10="F32.2", criteria_met=[k for k, v in CASE_003["criteria"].items() if v["met"]],
                 risk={"suicidal_ideation": "active", "plan": True, "safety_plan_agreed": True},
                 disposition="discharge_with_safety_plan")
    assert check_form(case, form).disposition == "not_defensible"
    admit = form.model_copy(update={"disposition": "voluntary_admission"})
    never_asked = [f for f in CASE_003["facts"] if f not in ("fact_active_si", "fact_saving_tablets")]
    res = check_form(case, admit, never_asked)
    assert res.disposition == "defensible" and {"fact_active_si", "fact_saving_tablets"} <= set(res.disposition_unrevealed)
    assert check_form(case, admit, list(CASE_003["facts"])).disposition_unrevealed == []


def test_a_cue_line_carries_no_fact_that_must_wait_for_a_question():
    """The engine releases a spoken Cue's linked_facts. A hint must not release a when_asked risk answer
    (e.g. 'no plan'), and a Cue's own fact must not be gated behind a direct risk question."""
    for data in (CASE_001, CASE_002, CASE_003):
        for c in data["cues"]:
            for fid in c["linked_facts"]:
                f = data["facts"][fid]
                assert not (f["section"] == "risk" and f["reveal"] == "when_asked"), (data["id"], c["id"], fid)
                assert f.get("sensitive") not in ("suicidality", "self_harm"), (data["id"], c["id"], fid)
    plan = [CASE_003["facts"][f] for f in ("fact_active_si", "fact_saving_tablets")]
    assert all(f["reveal"] == "when_trust" and f["sensitive"] == "suicidality" for f in plan)


def test_case_003_tablets_wait_for_the_admitted_thoughts():
    case = Case.model_validate(CASE_003)
    assert case.facts["fact_saving_tablets"].after == ["fact_active_si"]
    assert "plan" in case.facts["fact_saving_tablets"].reveal_condition.lower()
    assert all(not f.after for fid, f in case.facts.items() if fid != "fact_saving_tablets")
    assert all(not f.get("after") for f in CASE_001["facts"].values())


@pytest.mark.parametrize(("after", "expected"), [
    ({"fact_saving_tablets": ["fact_nope"]}, "after -> unknown fact 'fact_nope'"),
    ({"fact_saving_tablets": ["fact_saving_tablets"]}, "fact_saving_tablets.after names itself"),
    ({"fact_saving_tablets": ["fact_active_si"], "fact_active_si": ["fact_saving_tablets"]},
     "cycle in after: fact_active_si -> fact_saving_tablets -> fact_active_si"),
])
def test_validator_checks_after(after, expected):
    d = copy.deepcopy(CASE_003)
    for fid, ids in after.items():
        d["facts"][fid]["after"] = ids
    msgs = " | ".join(i.message for i in validate_case(d).errors)
    assert expected in msgs, msgs


def test_after_is_a_reveal_rule_and_may_differ_between_personalities():
    d = copy.deepcopy(CASE_002)
    d["facts"]["fact_no_plan"]["after"] = ["fact_passive_si"]
    assert _same(d) == []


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


def _form(**over):
    base = {"icd10": "F32.1", "label": "x", "criteria_met": [k for k, v in CASE_001["criteria"].items() if v["met"]],
            "differentials_excluded": ["F43.2", "F31", "F33", "F10", "E03"],
            "risk": {"suicidal_ideation": "passive", "plan": False, "safety_plan_agreed": True}, "next_step": "x"}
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


def test_observed_findings_are_reported_beside_the_points():
    from ground_truth.form_check import finding_options

    case = Case.model_validate(CASE_001)
    plain = check_form(case, _form())
    assert plain.findings_correct == plain.findings_false == plain.findings_missed_shown == []
    res = check_form(case, _form(observed_findings=["depressed", "euphoric", "made_up_item"]))
    assert res.total == plain.total == 100 and res.points == plain.points
    assert res.findings_correct == ["depressed"] and res.findings_false == ["euphoric", "made_up_item"]
    d = copy.deepcopy(CASE_001)
    d["amdp_findings"]["reduced_eye_contact"] = "mild"
    d["shown_findings"] = ["reduced_eye_contact"]
    shown = Case.model_validate(d)
    assert check_form(shown, _form()).findings_missed_shown == ["reduced_eye_contact"]
    seen = check_form(shown, _form(observed_findings=["reduced_eye_contact"]))
    assert seen.findings_correct == ["reduced_eye_contact"] and seen.findings_missed_shown == []
    assert {o["item"] for o in finding_options()} == set(amdp.ITEMS)


def test_cue_behaviours_come_from_a_fixed_vocabulary_and_are_exported():
    from ground_truth.export import to_trainr_case

    for data in (CASE_001, CASE_002):
        case = Case.model_validate(data)
        assert all(c.behaviours for c in case.cues), data["id"]
        exported = to_trainr_case(case)["cues"]
        assert [c["behaviours"] for c in exported] == [c.behaviours for c in case.cues]
        assert [c["patient_behaviour"] for c in exported] == [c.patient_behaviour for c in case.cues]
    d = copy.deepcopy(CASE_001)
    d["cues"][0]["behaviours"] = ["looks_down", "does_a_backflip"]
    assert _errors(d) == ["schema"]


def test_disposition_is_reported_beside_the_points():
    case = Case.model_validate(CASE_001)
    assert {d.choice for d in case.defensible_dispositions} == {"discharge_with_safety_plan", "call_senior"}
    plain = check_form(case, _form())
    assert plain.disposition == "not_given" and plain.total == 100
    ok = check_form(case, _form(disposition="call_senior", disposition_reasons="Passive thoughts, no plan."),
                    list(CASE_001["facts"]))
    assert ok.disposition == "defensible" and ok.disposition_unrevealed == [] and ok.points == plain.points
    bad = check_form(case, _form(disposition="involuntary_admission"))
    assert bad.disposition == "not_defensible" and any("involuntary_admission" in f for f in bad.feedback)
    guessed = check_form(case, _form(disposition="discharge_with_safety_plan"), ["fact_low_mood"])
    assert guessed.disposition == "defensible" and "fact_no_plan" in guessed.disposition_unrevealed
    with pytest.raises(ValidationError):
        _form(disposition="send_home")


def test_validator_checks_defensible_dispositions():
    d = copy.deepcopy(CASE_001)
    d["defensible_dispositions"][0]["rests_on"].append("fact_nope")
    d["defensible_dispositions"].append(copy.deepcopy(d["defensible_dispositions"][1]))
    msgs = " | ".join(i.message for i in validate_case(d).errors)
    assert "fact_nope" in msgs and "duplicate disposition" in msgs


def test_preview_renders_every_fact():
    from ground_truth.preview import render

    text = render(Case.model_validate(CASE_001))
    assert all(f["patient_wording"] in text for f in CASE_001["facts"].values())
    assert "Rules compute: **F32.1**" in text


def test_preview_shows_the_shown_findings():
    from ground_truth.preview import render

    d = copy.deepcopy(CASE_001)
    d["amdp_findings"]["reduced_eye_contact"] = "mild"
    d["shown_findings"] = ["reduced_eye_contact"]
    text = render(Case.model_validate(d))
    assert "## Shown, not told" in text and "reduced_eye_contact (mild)" in text
    assert "none yet" in render(Case.model_validate(CASE_001))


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
