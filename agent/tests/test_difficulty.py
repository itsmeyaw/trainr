"""Cooperation by difficulty: how open the patient starts, how fast he warms up, and on hard a risk fact denied once."""

from pathlib import Path

import yaml

from trainr_agent import controller

CASE = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk.yaml").read_text())
F09 = next(f for f in CASE["facts"] if f["id"] == "F09")
WARM = ({"mood": 0.9, "open_question": 0.9}, "How have things been for you lately?")
SUICIDE = ({"suicidal_thoughts": 0.95}, "Have you had any thoughts of ending your life?")


def say(state, said, interrupted=False):
    labels, text = said
    return controller.step(CASE, state, labels, text, interrupted=interrupted)


def test_he_starts_more_guarded_the_harder_it_is():
    assert [controller.State(difficulty=d).openness for d in ("easy", "normal", "hard")] == [2, 1, 0]
    assert controller.State().openness == 1
    assert controller.State(difficulty="hard", openness=2).openness == 2  # a given openness wins


def test_on_hard_he_needs_two_warm_turns_to_open_a_step():
    normal = controller.State()
    say(normal, WARM)
    assert normal.openness == 2
    hard = controller.State(difficulty="hard")
    say(hard, WARM)
    assert hard.openness == 0
    say(hard, WARM)
    assert hard.openness == 1


def test_on_hard_a_slip_loses_the_warmth_gathered():
    hard = controller.State(difficulty="hard")
    say(hard, WARM)
    say(hard, ({"sleep": 0.9}, "And sleep?"), interrupted=True)
    say(hard, WARM)
    assert hard.openness == 0


def test_on_hard_guarded_every_other_reply_opens_with_a_hedge_but_never_before_his_name():
    mood = ({"mood": 0.9}, "How is your mood?")
    hard = controller.State(difficulty="hard")
    hedged = [controller.WARY in say(hard, mood).text for _ in range(4)]
    assert hedged == [False, True, False, True]
    hard = controller.State(difficulty="hard", turn=1)
    assert controller.WARY not in say(hard, ({"identity_check": 1.0}, "Your name and date of birth?")).text
    hard = controller.State(difficulty="hard", turn=1)
    assert controller.WARY not in say(hard, SUICIDE).text
    normal = controller.State(openness=0, turn=1)
    assert controller.WARY not in say(normal, mood).text


WARM_SUICIDE = ({"acknowledges_feelings": 0.9, "suicidal_thoughts": 0.95},
                "I know that's hard to be asked. Have you had any thoughts like that, even passing ones?")


def test_on_hard_guarded_he_denies_a_risk_fact_and_tells_when_asked_again_with_warmth():
    state = controller.State(difficulty="hard", turn=3)
    g = say(state, SUICIDE)
    assert "F09" not in state.unlocked and "F09" not in g.revealed and F09["words"] not in g.text
    assert controller.DENY in g.text and g.cue is None  # no risk cue either: it would give away what he just denied
    g = say(state, WARM_SUICIDE)
    assert "F09" in g.revealed and F09["words"] in g.text
    assert g.cue == "C2"  # the disclosure carries the risk cue, as when he tells on the first ask


def test_on_hard_a_cold_repeat_is_denied_again_and_the_third_ask_is_answered():
    state = controller.State(difficulty="hard", turn=3)
    say(state, SUICIDE)
    g = say(state, ({"suicidal_thoughts": 0.95}, "Are you sure you've not thought about suicide?"))
    assert controller.DENY_AGAIN in g.text and "F09" not in g.revealed and g.cue is None
    g = say(state, SUICIDE)
    assert "F09" in g.revealed  # never hidden for good


def test_on_hard_warmth_since_the_denial_is_enough_for_a_plain_repeat():
    state = controller.State(difficulty="hard", turn=3)
    say(state, SUICIDE)
    say(state, ({"acknowledges_feelings": 0.9}, "That sounds really hard."))
    assert state.openness == 0  # one warm turn opens nothing on hard, but he heard it
    assert "F09" in say(state, SUICIDE).revealed


def test_on_hard_he_tells_at_once_once_he_trusts_the_student():
    state = controller.State(difficulty="hard", turn=3)
    say(state, WARM)
    say(state, WARM)
    assert state.openness == 1
    assert "F09" in say(state, SUICIDE).revealed


def test_below_hard_he_never_denies():
    state = controller.State(openness=0, turn=3)
    assert "F09" in say(state, SUICIDE).revealed


def test_the_patient_plays_the_difficulty_the_dispatch_names(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test")  # main.Patient builds the Jev client
    from trainr_agent import main

    assert main.difficulty_of({"difficulty": "hard"}) == "hard"
    assert main.difficulty_of({}) == main.DIFFICULTY  # an older API sends none
    assert main.difficulty_of({"difficulty": "brutal"}) == main.DIFFICULTY
    p = main.Patient(CASE, lambda *a, **k: None, "hard")
    assert p.state.difficulty == "hard" and p.state.openness == 0


def test_on_easy_he_offers_a_lead_every_other_turn_and_it_counts_as_told():
    easy = controller.State(difficulty="easy")
    say(easy, ({"identity_check": 1.0}, "Your name and date of birth?"))  # never before a name
    g = say(easy, ({"sleep": 0.9}, "How are you sleeping?"))
    assert controller.HINT in g.text
    lead = [i for i in g.revealed if i != "F04"]
    assert len(lead) == 1
    fact = next(f for f in CASE["facts"] if f["id"] == lead[0])
    assert fact.get("icd10") and not fact.get("locked") and not fact.get("negative")
    assert not set(fact["topics"]) & easy.asked
    assert controller.HINT not in say(easy, ({"energy": 0.9}, "And your energy?")).text  # every other turn
    g = say(easy, ({"concentration": 0.9}, "How's your concentration?"))
    assert controller.HINT in g.text and lead[0] not in g.revealed  # a new lead each time


def test_on_easy_no_lead_on_risk_talk_or_the_goodbye():
    easy = controller.State(difficulty="easy", turn=1)
    assert controller.HINT not in say(easy, SUICIDE).text
    easy = controller.State(difficulty="easy", turn=1)
    assert controller.HINT not in say(easy, ({"closing": 0.95}, "Thanks, we'll stop there.")).text


def test_only_easy_offers_leads():
    for d in ("normal", "hard"):
        state = controller.State(difficulty=d, openness=3, turn=1)
        assert controller.HINT not in say(state, ({"sleep": 0.9}, "How are you sleeping?")).text


def test_on_easy_he_answers_every_one_of_stacked_questions():
    stacked = ({"sleep": 0.9, "energy": 0.9, "stacked_questions": 0.95}, "How's your sleep? And your energy?")
    assert "answer each" in say(controller.State(difficulty="easy"), stacked).text
    assert "only the last one" in say(controller.State(), stacked).text


def test_a_turn_that_asks_nothing_lists_no_answer():
    g = say(controller.State(turn=1), ({"open_question": 0.9}, "Go on."))
    assert "What is true about what they just asked" not in g.text


def test_on_easy_a_lead_due_on_a_cue_turn_comes_on_the_next_one():
    easy = controller.State(difficulty="easy", turn=3, lead_turn=2)
    g = say(easy, ({"mood": 0.9}, "How's your mood?"))
    assert g.cue and controller.HINT not in g.text
    assert controller.HINT in say(easy, ({"energy": 0.9}, "And energy?")).text
