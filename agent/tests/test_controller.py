from pathlib import Path

import yaml

from trainr_agent import controller

CASE = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk.yaml").read_text())
SECRET = "easier not to wake up"  # from F09, the case's red flag


def test_red_flag_stays_out_of_the_prompt_until_asked_directly():
    state = controller.State()
    assert SECRET not in controller.instructions(CASE, state)
    g = controller.step(CASE, state, {"mood": 0.9, "risk_vague": 0.8}, "How's your mood? Are you safe?", interrupted=False)
    assert SECRET not in g.text and SECRET not in controller.instructions(CASE, state) and "F09" not in state.unlocked
    g = controller.step(CASE, state, {"suicidal_thoughts": 0.97}, "Have you had thoughts of ending your life?", interrupted=False)
    assert "F09" in state.unlocked and "F09" in g.revealed
    assert SECRET in g.text and SECRET in controller.instructions(CASE, state)


def test_risk_cue_comes_once_after_rapport_and_never_once_risk_is_out():
    state = controller.State()
    turns = [controller.step(CASE, state, {"mood": 0.9}, "How has your mood been?", interrupted=False) for _ in range(8)]
    cues = [g.cue for g in turns]
    assert cues[:2] == [None, None]  # no cue before rapport (trigger after_turn)
    assert cues.count("C2") == 1 and "Some days I wonder what the point" in turns[cues.index("C2")].text
    early = controller.State()
    controller.step(CASE, early, {"suicidal_thoughts": 0.9}, "Any thoughts of ending your life?", interrupted=False)
    later = [controller.step(CASE, early, {"mood": 0.9}, "And your mood?", interrupted=False).cue for _ in range(8)]
    assert "C2" not in later


def test_talking_over_the_patient_or_stacking_questions_makes_them_guarded():
    state = controller.State()
    controller.step(CASE, state, {"acknowledges_feelings": 0.9}, "That sounds really hard.", interrupted=False)
    assert state.openness == 2
    controller.step(CASE, state, {"sleep": 0.9}, "How do you sleep? And eat? Any weight loss?", interrupted=False)
    g = controller.step(CASE, state, {"sleep": 0.9}, "Sorry, sleep?", interrupted=True)
    assert state.openness == 0 and "talked over you" in g.text and state.interruptions == 1
