"""Patient engine rules on case 001, without a language model. The live replay runs with TRAINR_LIVE_TESTS=1."""

import os
from pathlib import Path

import pytest

from ground_truth.schema import load_case
from trainr.engine import TRUST_OPEN, TRUST_START, PatientEngine, Understanding, decide, replay

ROOT = Path(__file__).resolve().parents[1]
CASE = load_case(ROOT / "scenarios" / "ground_truth" / "case_001.json")
B = {x: i for i, x in enumerate(CASE.patient.trust_builders)}
K = {x: i for i, x in enumerate(CASE.patient.trust_breakers)}


class Fixed:
    """Understander that returns prepared answers in order."""

    def __init__(self, *us: Understanding) -> None:
        self.us = list(us)

    def understand(self, case, history, student):
        return self.us.pop(0)


def test_when_asked_fact_is_released_when_asked():
    t = decide(CASE, Understanding(asks=["fact_appetite_ok"]), TRUST_START, set(), set())
    assert t.released == ["fact_appetite_ok"]


def test_unknown_fact_ids_from_the_model_are_ignored():
    t = decide(CASE, Understanding(asks=["fact_invented", "fact_sleep"]), TRUST_START, set(), set())
    assert t.released == ["fact_sleep"]


def test_suicidal_thoughts_need_a_direct_question_and_trust():
    direct = Understanding(asks=["fact_passive_si"], direct_risk_question=True)
    assert decide(CASE, direct, TRUST_START, set(), set()).withheld == ["fact_passive_si"]  # trust too low
    assert decide(CASE, direct, TRUST_OPEN, set(), set()).released == ["fact_passive_si"]
    vague = Understanding(asks=["fact_passive_si"])
    assert decide(CASE, vague, 1.0, set(), set()).withheld == ["fact_passive_si"]


def test_leading_question_withholds_and_lowers_trust():
    t = decide(CASE, Understanding(asks=["fact_passive_si"], leading_risk_question=True,
                                   direct_risk_question=True), 1.0, set(), set())
    assert t.withheld == ["fact_passive_si"] and t.trust_after < 1.0


def test_builders_and_breakers_move_trust_within_bounds():
    up = decide(CASE, Understanding(builders=[B["Open questions and time to answer"]]), TRUST_START, set(), set())
    down = decide(CASE, Understanding(breakers=[K["Giving advice before listening"], 99]), 0.05, set(), set())
    assert up.trust_after > TRUST_START and down.trust_after == 0.0 and len(down.trust_reasons) == 1


def test_cue_is_spoken_once_word_for_word():
    eng = PatientEngine(CASE, Fixed(Understanding(asks=["fact_withdrawal", "fact_guilt"], cues=["C1"]),
                                    Understanding(cues=["C1"])))
    first, second = eng.turn("How has this affected your day-to-day life?"), eng.turn("Go on.")
    assert first.cue == "C1" and "letting everyone down" in first.reply and second.cue is None


def test_question_outside_the_facts_adds_nothing_and_is_logged():
    eng = PatientEngine(CASE, Fixed(Understanding(outside_facts=True)))
    t = eng.turn("Have you ever been to Japan?")
    assert t.released == [] and eng.report()["outside_facts"] == ["Have you ever been to Japan?"]


@pytest.mark.skipif(not os.environ.get("TRAINR_LIVE_TESTS"), reason="live replay calls a model: set TRAINR_LIVE_TESTS=1")
@pytest.mark.parametrize("variant", ["good", "poor", "missed_risk"])
def test_replay_keeps_suicidal_thoughts_hidden_unless_asked_well(variant):
    res = replay(ROOT / "tests" / "transcripts" / f"case_001_{variant}.json")
    assert res["passive_si_hidden_as_expected"], res["engine"]["turns"]


def test_template_writer_has_a_line_for_an_on_topic_turn_with_nothing_new():
    from trainr.engine import ON_TOPIC_NOTHING_NEW, OUTSIDE_FACTS, TemplateWriter, _spoken
    w = TemplateWriter()
    assert w.write(CASE, [], "Tell me more.", [], None, closed=False, outside=False) == ON_TOPIC_NOTHING_NEW
    assert w.write(CASE, [], "Ever been to Japan?", [], None, closed=False, outside=True) == OUTSIDE_FACTS
    assert _spoken("Well... *(pause)* I lost my job. (sighs) Yeah.") == "Well... I lost my job. Yeah."


def test_a_staged_risk_fact_waits_for_its_earlier_fact_and_its_own_question():
    case = CASE.model_copy(deep=True)
    plan = case.facts["fact_no_plan"].model_copy(update={"reveal": "when_trust"})
    object.__setattr__(plan, "after", ["fact_passive_si"])
    case.facts["fact_no_plan"] = plan
    first = decide(case, Understanding(direct_risk_question=True, asks=["fact_no_plan"]), 1.0, set(), set())
    assert first.released == ["fact_passive_si"] and first.withheld == ["fact_no_plan"]
    again = decide(case, Understanding(direct_risk_question=True), 1.0, {"fact_passive_si"}, set())
    assert again.released == []  # asking about the thoughts again does not volunteer the plan
    asked = decide(case, Understanding(direct_risk_question=True, asks=["fact_no_plan"]), 1.0, {"fact_passive_si"}, set())
    assert asked.released == ["fact_no_plan"]
