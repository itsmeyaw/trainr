import re
from datetime import date
from xml.etree import ElementTree as ET

import pytest

from trainr_server import record
from trainr_server.casegen import graph, profiles, rules, sources
from trainr_server.casegen.assemble import date_of_birth
from trainr_server.casegen.passages import Passage, normalise, quote_problem, sections
from trainr_server.casegen.schema import (
    Check,
    Clash,
    Clashes,
    Classification,
    Pick,
    Rehearsal,
    Verdicts,
    Written,
)

P = Passage("S1.1", "statpearls", "StatPearls: Major Depressive Disorder", "History and Physical", "https://x", "CC BY-NC-ND 4.0",
            "Patients commonly report early morning awakening, loss of interest in hobbies and feelings of worthlessness [3].")


# ---------------------------------------------------------------- quotes


def test_verbatim_quote_passes_despite_typography():
    assert quote_problem("patients commonly report early‐morning awakening, loss of interest", P) is not None  # hyphen added
    assert quote_problem("Patients commonly report early morning awakening, loss of interest", P) is None
    assert quote_problem("“Patients commonly report early morning awakening”", P) is None


def test_paraphrase_short_and_missing_quotes_fail():
    assert "word for word" in quote_problem("Patients often report waking early and losing interest", P)
    assert "at least" in quote_problem("early morning awakening", P)
    assert "does not exist" in quote_problem("Patients commonly report early morning awakening", None)


def test_citation_marks_are_ignored():
    assert normalise("worthlessness [3].") == "worthlessness"


def test_dsm_paragraph_and_its_list_are_dropped():
    body = ET.fromstring("""<body><sec><title>Evaluation</title>
        <p>The DSM-5-TR requires five of the following:</p><list><list-item><p>criterion text</p></list-item></list>
        <p>Screening with the PHQ-9 is common in primary care settings.</p>
        <list><list-item><p>low mood</p></list-item></list></sec></body>""")
    got = sections(body, re.compile("references"))
    assert got == [("Evaluation", "Screening with the PHQ-9 is common in primary care settings."), ("Evaluation", "• low mood")]


# ---------------------------------------------------------------- code-owned clinical truth


@pytest.mark.parametrize("severity", ["mild", "moderate", "severe"])
@pytest.mark.parametrize("seed", range(5))
def test_chosen_criteria_meet_exactly_the_severity(severity, seed):
    met = profiles.choose_criteria(severity, set(), set(), self_harm=seed % 2 == 0, seed=seed)
    assert rules.evaluate(rules.DEPRESSIVE_EPISODE, met, rules.Course(duration_weeks=8)).level == severity
    assert ("F32_add_self_harm" in met) == (seed % 2 == 0)


def test_description_that_overshoots_the_severity_is_refused():
    every = set(profiles.DEPRESSION.criteria)
    with pytest.raises(profiles.Infeasible, match="severe"):
        profiles.choose_criteria("mild", every, set(), self_harm=True, seed=1)


def test_present_and_absent_at_once_is_refused():
    with pytest.raises(profiles.Infeasible, match="both"):
        profiles.choose_criteria("moderate", {"F32_add_sleep"}, {"F32_add_sleep"}, self_harm=False, seed=1)


def test_overall_risk_rule():
    assert profiles.overall_risk("none", False, False, False) == ["low"]
    assert profiles.overall_risk("passive", False, False, False) == ["low", "moderate"]
    assert profiles.overall_risk("active", False, False, False) == ["moderate"]
    assert profiles.overall_risk("active", True, True, False) == ["high"]


def test_date_of_birth_gives_the_age():
    for seed in range(30):
        import random
        dob = date_of_birth(41, date(2026, 2, 28), random.Random(seed))
        age = 2026 - dob.year - ((2, 28) < (dob.month, dob.day))
        assert age == 41


# ---------------------------------------------------------------- the whole graph, with fake models and sources


DESCRIPTION = "A 52-year-old teacher, moderately depressed for three months after his wife left, sleeping badly, passive suicidal thoughts."
SOURCE = [
    Passage(f"S1.{i}", "statpearls", "StatPearls: Major Depressive Disorder", "History and Physical", "https://x", "CC BY-NC-ND 4.0", t)
    for i, t in enumerate([
        "Depressed mood most of the day and markedly diminished interest in activities are central features of depression.",
        "Sleep disturbance, typically early morning awakening, and fatigue or loss of energy are frequently reported.",
        "Patients describe poor concentration, feelings of worthlessness or excessive guilt and hopelessness about the future.",
        "Passive thoughts of death and suicidal ideation are common and must be assessed directly in every patient.",
        "Social support and responsibility for family members are recognised protective factors against suicide.",
        "Stressful life events such as separation, bereavement or job loss often precede the onset of a depressive episode.",
        "Alcohol misuse frequently coexists with depression and can worsen mood and sleep in these patients.",
        "Differential diagnoses include adjustment disorder, bipolar disorder and hypothyroidism, which should be excluded.",
        "Depression can begin at any age, and a first episode in middle age is common among adults in primary care.",
        "Appetite changes with weight loss or gain occur in many but not all patients with depression.",
    ], 1)]


class Fake:
    """Answers each step from the prompt it gets; `bad_slots` get a quote that is not in any passage."""

    def __init__(self, bad_slots=(), repair_fixes=True, diagnosis="first_depressive_episode", extra=(), claims=(),
                 clashes=()):
        self.bad, self.repair_fixes, self.diagnosis, self.calls = set(bad_slots), repair_fixes, diagnosis, []
        self.clashes, self.prompts = list(clashes), {}  # clashes: what each consistency call reports, in turn
        self.extra, self.claims, self.models, self.schemas = list(extra), set(claims), {}, {}  # extra (slot, kind) facts; refs judged to carry a claim

    def _fact(self, slot, kind, broken=False):
        ev = []
        if kind in ("criterion", "clinical", "any"):
            text = next(p.text for p in SOURCE if p.id == "S1.1")
            ev = [{"passage_id": "S1.1", "quote": "this sentence is not in any source passage at all" if broken
                   else " ".join(text.split()[:8])}]
        k = {"criterion": "clinical", "any": "clinical"}.get(kind, kind)
        return {"slot": slot, "text": f"{slot} fact", "words": f"{slot} in my words", "kind": k, "evidence": ev}

    def structured(self, step, model, system, prompt, schema, max_tokens):
        self.calls.append(step)
        self.models[step], self.schemas[step], self.prompts[step] = model, schema, prompt
        if schema is Written and "These parts failed verification" in prompt:  # a rewrite
            failed = re.findall(r"^- (\w+): ", prompt.split("These parts failed verification")[1], re.MULTILINE)
            slots = dict(re.findall(r"^- (\w+) \((\w+)\):", prompt, re.MULTILINE))
            return Written(summary=None, identity=None, extra_facts=[], cues=None, differentials=[], demographics=None,
                           terms=[], facts=[self._fact(s, slots[s], not self.repair_fixes) for s in failed if s in slots])
        if schema is Classification:
            return Classification(feasible=True, reason="moderate depression after separation", diagnosis=self.diagnosis,
                                  severity="moderate", psychotic_features=False, duration_weeks=12, age=52, sex="male",
                                  present=["F32_add_sleep"], absent=[], ideation="passive", plan=False, intent=False,
                                  past_attempt=False, stressor="wife left", personality="reserved", context="general",
                                  search_terms=[], assumptions=["lives in Leeds"])
        if schema is Pick:
            return Pick(pmcids=[])
        if schema is Written:  # the first draft
            slots = re.findall(r"^- (\w+) \((\w+)\):", prompt, re.MULTILINE)
            q = " ".join(SOURCE[7].text.split()[:8])
            return Written.model_validate({
                "summary": {k: "x" for k in ("title", "setting", "presenting_complaint", "background", "patient_persona",
                                             "referral_from", "referral_text", "service", "mode", "appearance", "speech",
                                             "character")} | {"hidden_concerns": ["x"]},
                "identity": {"name": "Paul Grant", "occupation": "Teacher", "address": "1 Road, Leeds LS1 1AA",
                             "gp": "Dr A, Surgery", "next_of_kin": "Ann Grant (sister)"},
                "facts": [self._fact(s, k, s in self.bad) for s, k in slots] + [self._fact(s, k) for s, k in self.extra],
                "extra_facts": [],
                "cues": [{"type": t, "patient_line": "line", "asked": ["mood"], "after_turn": 3} for t in ("emotional", "concern", "risk")],
                "differentials": [{"text": "Adjustment disorder", "evidence": [{"passage_id": "S1.8", "quote": q}]}],
                "demographics": {"text": "fits", "evidence": [{"passage_id": "S1.9", "quote": " ".join(SOURCE[8].text.split()[:8])}]},
                "terms": ["sertraline"]})
        if schema is Verdicts:
            refs = re.findall(r'"ref": "([^"]+)"', prompt)
            return Verdicts(checks=[Check(ref=r, supported=True, words_faithful=True, clinical_claim=r in self.claims, reason="ok")
                                    for r in refs])
        if schema is Clashes:
            return Clashes(clashes=self.clashes.pop(0) if self.clashes else [])
        if schema is Rehearsal:
            return Rehearsal(replies=[], realism=4, summary="fine")
        raise AssertionError(schema)

    def reply(self, step, model, system, turns, max_tokens=2000):
        self.calls.append(step)
        return "[sighs] It's been hard."


@pytest.fixture
def fake_sources(monkeypatch):
    monkeypatch.setattr(sources, "statpearls_passages", lambda title, prefix, skip=None: SOURCE if prefix == "S1" else [])
    monkeypatch.setattr(sources, "medlineplus_passages", lambda term, prefix: [])
    monkeypatch.setattr(sources, "epmc_search", lambda q, n=12: [])


def run(fake):
    g = graph.build()
    return g.invoke(graph.initial("job123456789abc", DESCRIPTION), {"configurable": {"models": fake}})


def test_graph_makes_a_case_the_app_can_play_and_grade(fake_sources):
    out = run(Fake())
    assert not out.get("failed"), out.get("failed")
    case = out["case"]
    assert case["icd10"]["expected_code"] == "F32.1"
    assert "sleep" in case["icd10"]["present"]
    ctl = profiles.controller()
    assert "Paul Grant" in ctl.instructions(case, ctl.State())  # the live patient can load it
    ids = {f["id"] for f in case["facts"]}
    assert set(case["record"]["must_document"]) <= ids
    assert {case["risk"][k] for k in ("thoughts", "plan_intent_means", "past_attempts", "protective_factors")} <= ids
    thoughts = next(f for f in case["facts"] if f["id"] == case["risk"]["thoughts"])
    assert thoughts["red_flag"] and thoughts["locked"]
    assert case["risk"]["overall"] == ["low", "moderate"]
    audit = record.audit_icd10({"icd10": {"symptoms": {k: True for k in case["icd10"]["present"]},
                                          "duration_2_weeks": True, "code": "F32.1"}}, case, {})
    assert audit["code_consistent"] and audit["code_accepted"]  # the grader agrees with the generator's code
    assert all(t in ctl.TOPICS for f in case["facts"] for t in f["topics"])
    assert case["generated"]["sources"] and all(s["license"] for s in case["generated"]["sources"])
    assert out["rehearsal"]["realism"] == 4


def test_a_bad_quote_is_repaired(fake_sources):
    fake = Fake(bad_slots={"F32_add_sleep"})
    out = run(fake)
    assert not out.get("failed")
    assert fake.calls.count("repair") == 1


def test_one_model_writes_and_another_checks(fake_sources):
    from trainr_server.casegen.llm import SONNET, WRITER
    fake = Fake(bad_slots={"F32_add_sleep"})
    out = run(fake)
    assert WRITER != SONNET
    assert fake.models["write"] == fake.models["repair"] == WRITER  # repair reuses the writer's passage cache
    assert fake.schemas["write"] is fake.schemas["repair"]  # a second schema would miss that cache
    assert fake.models["verify"] == fake.models["rehearse_judge"] == SONNET
    assert out["case"]["generated"]["model"] == {"writer": WRITER, "checker": SONNET}


def test_parts_that_contradict_each_other_are_rewritten(fake_sources):
    clash = Clash(refs=["protective_factors", "ice"], fix="protective_factors",
                  problem="she came reluctantly, so coming for help cannot keep her going")
    fake = Fake(clashes=[[clash]])
    out = run(fake)
    assert not out.get("failed")
    assert fake.calls.count("repair") == 1 and fake.calls.count("consistency") == 2
    assert "- protective_factors: disagrees with ice: she came reluctantly" in fake.prompts["repair"]
    assert fake.models["consistency"] == graph.SONNET
    assert "Function at this level: has considerable difficulty" in fake.prompts["consistency"]


def test_a_clash_on_an_unknown_part_goes_to_the_summary(fake_sources):
    fake = Fake(clashes=[[Clash(refs=["referral"], fix="referral", problem="the letter already says the hidden concern")]])
    out = run(fake)
    assert not out.get("failed")
    assert "- summary: disagrees with the givens: the letter already says" in fake.prompts["repair"]


def test_an_optional_part_that_clashes_is_dropped_without_a_rewrite(fake_sources):
    fake = Fake(clashes=[[Clash(refs=["gp_visit", "social"], fix="gp_visit", problem="x")]])
    out = run(fake)
    assert not out.get("failed") and "repair" not in fake.calls
    assert "gp_visit" in {d["ref"] for d in out["dropped"]}
    assert "gp_visit fact" not in {f["text"] for f in out["case"]["facts"]}


def test_self_harm_follows_the_risk_profile_not_the_symptom_lists():
    # "passive thoughts of not waking up" was once listed as absent self-harm while ideation was passive
    met = profiles.choose_criteria("moderate", {"F32_core_depressed_mood"}, {"F32_add_self_harm"}, True, 1)
    assert "F32_add_self_harm" in met
    met = profiles.choose_criteria("moderate", {"F32_add_self_harm"}, set(), False, 1)
    assert "F32_add_self_harm" not in met


def test_a_required_fact_that_stays_unsupported_fails_the_job(fake_sources):
    fake = Fake(bad_slots={"F32_add_sleep"}, repair_fixes=False)
    out = run(fake)
    assert "F32_add_sleep" in out["failed"] and "case" not in out
    assert fake.calls.count("repair") == graph.MAX_REPAIRS


def test_unsupported_diagnosis_stops_before_spending_more(fake_sources):
    fake = Fake(diagnosis="bipolar")
    out = run(fake)
    assert "first depressive episode" in out["failed"]
    assert fake.calls == ["classify"]


def test_a_second_fact_for_a_slot_or_an_unplanned_slot_is_dropped(fake_sources):
    out = run(Fake(extra=[("social", "persona"), ("pets", "persona")]))
    assert not out.get("failed")
    assert sum(f["text"] == "social fact" for f in out["case"]["facts"]) == 1
    assert "pets fact" not in {f["text"] for f in out["case"]["facts"]}
    assert {"slot social", "slot pets"} <= {d["ref"] for d in out["dropped"]}


def test_an_absent_fact_that_slips_in_a_clinical_claim_fails(fake_sources):
    out = run(Fake(claims={"mania"}))  # required, so it cannot just be dropped
    assert "mania" in out["failed"] and "uncited clinical claim" in out["failed"]


def test_budget_stops_on_money_or_time_and_reports_each_call():
    import time

    from trainr_server.casegen.llm import SONNET, Budget, BudgetExceeded
    seen = []
    b = Budget(stop_at=1.0, deadline=time.time() + 60, on_charge=lambda b: seen.append(b.spent))
    b.check()
    b.charge("write", SONNET, {"input_tokens": 1_000_000, "output_tokens": 0})
    assert seen == [b.spent] and b.spent > 1.0
    with pytest.raises(BudgetExceeded, match="limit"):
        b.check()
    with pytest.raises(BudgetExceeded, match="time limit"):
        Budget(stop_at=1.0, deadline=time.time() - 1).check()

