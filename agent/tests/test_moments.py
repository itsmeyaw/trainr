"""Anger moments: the patient snaps, briefly, at what the student just did (controller.MOMENTS)."""

from pathlib import Path

import yaml

from trainr_agent import controller, voice

CASE = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk.yaml").read_text())
MOMENT_IDS = {c["id"] for c in CASE["cues"] if "student" in c["when"]}
# What the Decisions API returns: every predicate, most of them no. The keyword fallback returns none of the manner ones.
NO = {k: 0.02 for k in controller.MANNER}


def neutral(state, n=2):
    for _ in range(n):
        controller.step(CASE, state, {"alcohol": 0.9}, "Do you drink at all?", interrupted=False)


def test_one_slip_is_forgiven_and_the_second_one_snaps():
    state = controller.State()
    neutral(state)
    g = controller.step(CASE, state, {"energy": 0.9}, "And energy?", interrupted=True)
    assert g.cue is None
    g = controller.step(CASE, state, {"energy": 0.9}, "How's your energy? Your appetite? Weight?", interrupted=False)
    assert g.cue == "M2" and state.moments == ["M2"] and state.strain == 0
    assert "Which one do you want me to answer?" in g.text
    assert g.revealed == [] and "F03" not in g.text  # he snaps instead of answering, so nothing is told
    assert voice.cue_tags(CASE)["M2"] == "[annoyed]"


def test_never_in_the_first_two_turns():
    state = controller.State()
    for _ in range(2):
        g = controller.step(CASE, state, {"energy": 0.9}, "Energy? Appetite?", interrupted=True)
        assert g.cue is None


def test_never_when_the_student_asks_about_risk():
    state = controller.State()
    neutral(state)
    controller.step(CASE, state, {"energy": 0.9}, "And energy?", interrupted=True)
    g = controller.step(CASE, state, {"suicidal_thoughts": 0.95}, "Sorry, have you had thoughts of ending your life?",
                        interrupted=True)
    assert g.cue not in MOMENT_IDS and "F09" in g.revealed


def test_easy_never_snaps_and_normal_snaps_at_most_twice_with_turns_between():
    easy = controller.State(difficulty="easy")
    neutral(easy)
    for _ in range(8):
        assert controller.step(CASE, easy, {"energy": 0.9}, "Energy? Appetite?", interrupted=True).cue is None
    state = controller.State()
    neutral(state)
    got = [controller.step(CASE, state, {"energy": 0.9}, "Energy? Appetite?", interrupted=True).cue for _ in range(12)]
    snaps = [i for i, c in enumerate(got) if c in MOMENT_IDS]
    assert len(snaps) == 2 and snaps[1] - snaps[0] > controller.COOLDOWN
    assert len({got[i] for i in snaps}) == 2  # each line once: the grader finds a Cue by its first reply


def test_walking_past_a_cue_is_a_slip_only_when_the_labels_can_tell():
    def after_c3(labels):
        state = controller.State(strain=1, openness=2, turn=2)  # he confides a worry only once he trusts the student
        g = controller.step(CASE, state, {"mood": 0.9}, "How's your mood been?", interrupted=False)
        assert g.cue == "C3"  # "I'm worried you'll think I'm just being weak."
        return controller.step(CASE, state, labels, "Okay. Do you drink?", interrupted=False)

    assert after_c3({**NO, "alcohol": 0.9}).cue == "M3"
    assert after_c3({"alcohol": 0.9}).cue is None  # the keyword fallback cannot see an acknowledgement
    assert after_c3({**NO, "alcohol": 0.9, "acknowledges_feelings": 0.9}).cue is None


def test_making_amends_opens_him_up_and_ignoring_it_closes_him():
    def snapped():
        state = controller.State(strain=1)
        neutral(state)
        assert controller.step(CASE, state, {"energy": 0.9}, "And energy?", interrupted=True).cue == "M1"
        return state

    state = snapped()
    before = state.openness
    g = controller.step(CASE, state, {**NO, "energy": 0.9}, "Sorry, go on. Your energy?", interrupted=False)
    assert state.openness == before + 1 and "let it go" in g.text
    state = snapped()
    before = state.openness
    g = controller.step(CASE, state, {**NO, "alcohol": 0.9}, "Right. Do you drink?", interrupted=False)
    assert state.openness == max(0, before - 1) and "still put out" in g.text


def test_sorry_while_talking_over_him_is_still_a_slip():
    state = controller.State(strain=1)
    neutral(state)
    g = controller.step(CASE, state, {**NO, "sleep": 0.9}, "Sorry, and how are you sleeping?", interrupted=True)
    assert g.cue == "M1"


def test_stacked_questions_count_without_question_marks():
    # speech-to-text often writes several questions as one: the Decisions label catches what the "?" count misses
    state = controller.State(strain=1)
    neutral(state)
    g = controller.step(CASE, state, {**NO, "energy": 0.9, "appetite_weight": 0.9, "stacked_questions": 0.9},
                        "How's your appetite and your energy", interrupted=False)
    assert g.cue == "M2"
    shaky = controller.State()
    controller.step(CASE, shaky, {**NO, "identity_check": 1.0, "stacked_questions": 0.61},
                    "Could you tell me your full name and date of birth, please", interrupted=False)
    assert shaky.strain == 0 and shaky.openness == 1


def test_a_cue_he_was_cut_off_before_saying_was_not_walked_past():
    state = controller.State(openness=2, turn=2)
    assert controller.step(CASE, state, {"mood": 0.9}, "How's your mood been?", interrupted=False).cue == "C3"
    g = controller.step(CASE, state, {**NO, "alcohol": 0.9}, "Right. Do you drink?", interrupted=True)
    assert g.cue is None and state.strain == 1  # the interruption counts, walking past it does not


def test_regular_cues_ignore_the_moments():
    state = controller.State(difficulty="easy")
    cues = [controller.step(CASE, state, {"mood": 0.9}, "How has your mood been?", interrupted=False).cue for _ in range(10)]
    assert not MOMENT_IDS & set(cues) and "C2" in cues


def test_a_snap_that_is_due_goes_before_a_feelings_cue_and_the_cue_comes_later():
    state = controller.State(openness=2, strain=1)  # he trusts the student enough to confide a feeling
    neutral(state, 2)
    g = controller.step(CASE, state, {**NO, "mood": 0.9}, "And your mood?", interrupted=True)
    assert g.cue == "M1" and state.cues == []  # C1 and C3 were due on mood: they wait
    g = controller.step(CASE, state, {**NO, "mood": 0.9, "acknowledges_feelings": 0.9}, "Sorry. How has your mood been?",
                        interrupted=False)
    assert g.cue in ("C1", "C3")


def test_a_risk_cue_still_goes_before_a_snap():
    state = controller.State(strain=1, turn=5, cues=["C1", "C3"])
    g = controller.step(CASE, state, {**NO, "sleep": 0.9}, "And sleep?", interrupted=True)
    assert g.cue == "C2" and state.moments == []
