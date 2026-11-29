from pathlib import Path

import yaml

from trainr_agent import controller

CASE = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk.yaml").read_text())
SECRET = "easier not to wake up"  # from F09, the case's red flag
NO = {k: 0.02 for k in controller.MANNER}  # what Jev returns: every question, most of them no


def test_red_flag_stays_out_of_the_prompt_until_asked_directly():
    state = controller.State()
    assert SECRET not in controller.instructions(CASE, state)
    g = controller.step(CASE, state, {"mood": 0.9, "risk_vague": 0.8}, "How's your mood? Are you safe?", interrupted=False)
    assert SECRET not in g.text and SECRET not in controller.instructions(CASE, state) and "F09" not in state.unlocked
    g = controller.step(CASE, state, {"suicidal_thoughts": 0.97}, "Have you had thoughts of ending your life?", interrupted=False)
    assert "F09" in state.unlocked and "F09" in g.revealed
    assert SECRET in g.text and SECRET in controller.instructions(CASE, state)


def test_risk_cue_comes_once_after_rapport_or_with_an_early_disclosure():
    state = controller.State()
    turns = [controller.step(CASE, state, {"mood": 0.9}, "How has your mood been?", interrupted=False) for _ in range(8)]
    cues = [g.cue for g in turns]
    assert cues[:2] == [None, None]  # no cue before rapport
    assert cues.count("C2") == 1 and "Some days I wonder what the point" in turns[cues.index("C2")].text
    early = controller.State()
    g = controller.step(CASE, early, {"suicidal_thoughts": 0.9}, "Any thoughts of ending your life?", interrupted=False)
    assert g.cue == "C2"  # asked before the cue came: the disclosure carries it
    later = [controller.step(CASE, early, {"mood": 0.9}, "And your mood?", interrupted=False).cue for _ in range(8)]
    assert "C2" not in later


def test_talking_over_the_patient_or_stacking_questions_makes_them_guarded():
    state = controller.State()
    controller.step(CASE, state, {"acknowledges_feelings": 0.9}, "That sounds really hard.", interrupted=False)
    assert state.openness == 2
    controller.step(CASE, state, {"sleep": 0.9}, "How do you sleep? And eat? Any weight loss?", interrupted=False)
    g = controller.step(CASE, state, {"sleep": 0.9}, "Sorry, sleep?", interrupted=True)
    assert state.openness == 0 and "talked over you" in g.text and state.interruptions == 1


def test_a_failed_labelling_call_still_unlocks_on_a_direct_question():
    state = controller.State()
    text = "Have you had any thoughts of ending your life?"
    g = controller.step(CASE, state, controller.fallback_labels(text), text, interrupted=False)
    assert "F09" in state.unlocked and SECRET in g.text


def test_hard_facts_close_every_reply_prompt():
    g = controller.step(CASE, controller.State(), {"sleep": 0.9}, "How are you sleeping?", interrupted=False)
    tail = g.text.split("Hard facts again")[-1]
    assert "Jordan Hayes" in tail and "no regular medication" in tail and SECRET not in tail


def test_a_sigh_opens_hard_disclosures_and_breaths_stay_rare():
    state = controller.State()
    onsets = [controller.step(CASE, state, {"mood": 0.9}, "How has your mood been?", interrupted=False).onset for _ in range(10)]
    assert onsets == [None] * 4 + ["inhale", "sigh"] + [None] * 4  # a breath at most every fifth reply; the risk cue, a sigh
    state = controller.State()
    g = controller.step(CASE, state, {"suicidal_thoughts": 0.9}, "Any thoughts of ending your life?", interrupted=False)
    assert g.onset == "sigh" and "start with words" in g.text
    g = controller.step(CASE, state, {"suicide_plan_intent_means": 0.9}, "Have you made any plans?", interrupted=False)
    assert g.onset is None  # denying a plan comes without a pause
    late = controller.State(turn=10)
    assert controller.step(CASE, late, {"identity_check": 0.9}, "Your date of birth?", interrupted=False).onset is None
    assert controller.step(CASE, late, {"appetite_weight": 0.9}, "And your appetite?", interrupted=False).onset is None
    assert controller.step(CASE, late, {"alcohol": 0.9}, "Do you drink at all?", interrupted=False).onset == "inhale"


def test_fallback_catches_a_question_about_people_ending_their_life():
    text = "Sometimes when people feel this low, they have thoughts of ending their life. Have you had any thoughts like that?"
    assert controller.fallback_labels(text).get("suicidal_thoughts") == 1.0


def test_a_greeting_or_a_line_check_is_not_stacked_questions():
    assert controller.questions_in("Hello. How is it going? What brings you here?") == 1
    assert controller.questions_in("Yeah, hello? Can you hear me?") == 0
    assert controller.questions_in("Can you hear and see me all right?") == 0
    assert controller.questions_in("Concentration okay?") == 1
    assert controller.questions_in("You've been sleeping badly, right?") == 0
    assert controller.questions_in("Any drugs? Any past psychiatric history? Any medication?") == 3
    state = controller.State()
    controller.step(CASE, state, {"open_question": 0.9, "reason_for_visit": 0.9},
                    "Hello. How is it going? What brings you here?", interrupted=False)
    assert state.openness == 2


def test_a_feeling_or_a_worry_waits_until_he_trusts_the_student():
    state = controller.State()
    cues = [controller.step(CASE, state, {"mood": 0.9}, "How's your mood?", interrupted=False).cue for _ in range(5)]
    assert "C1" not in cues and "C3" not in cues  # closed questions only: he never opens up enough
    warm = controller.State()
    warm_cues = [controller.step(CASE, warm, {"mood": 0.9, "open_question": 0.9}, "How have you been feeling?",
                                 interrupted=False).cue for _ in range(4)]
    assert "C3" in warm_cues


def test_a_cue_the_student_walks_past_closes_him_up():
    state = controller.State(openness=2, turn=3)
    g = controller.step(CASE, state, {"mood": 0.9, "open_question": 0.9}, "How has your mood been?", interrupted=False)
    assert g.cue and state.openness == 2
    g = controller.step(CASE, state, {**NO, "sleep": 0.9}, "Do you sleep?", interrupted=False)
    assert state.openness == 1 and "went straight past it" in g.text


def test_a_cue_cut_off_before_its_line_comes_back():
    state = controller.State(openness=1, turn=5)
    g = controller.step(CASE, state, {"mood": 0.9}, "And your mood?", interrupted=False)
    assert g.cue == "C2"
    assert not controller.line_spoken(CASE, "C2", "I think")
    assert controller.line_spoken(CASE, "C2", "Some days I wonder what the point of carrying on is, really")
    controller.cut_off(state, "C2")
    g = controller.step(CASE, state, {"work_finances": 0.9}, "What about money?", interrupted=True)
    assert g.cue is None  # not a topic of the cue, and not an open question
    g = controller.step(CASE, state, {"open_question": 0.9}, "Go on, tell me more.", interrupted=False)
    assert g.cue == "C2" and "what the point of carrying on is" in g.text and not state.owed


def test_a_fact_comes_in_two_steps_and_the_length_is_read_last():
    state = controller.State()
    g = controller.step(CASE, state, {"alcohol": 0.9}, "Do you drink?", interrupted=False)
    assert "A few cans of a night" in g.text and "Three or four cans" in g.text.split("The rest, only if")[1]
    assert g.text.splitlines()[-1].startswith("This reply:")
    g = controller.step(CASE, state, {"alcohol": 0.9}, "How much exactly?", interrupted=False)
    assert "You already said this much" in g.text


def test_two_warm_open_questions_are_not_a_barrage():
    state = controller.State()
    text = "That sounds really hard. What does low feel like for you? And when did it start?"
    controller.step(CASE, state, {"mood": 0.9, "open_question": 0.9, "acknowledges_feelings": 0.9}, text, interrupted=False)
    assert state.openness == 2
    controller.step(CASE, state, {"sleep": 0.9}, "Do you sleep okay? Is your appetite fine?", interrupted=False)
    assert state.openness == 1  # two closed questions, nothing warm: a barrage


def test_a_yes_no_question_is_never_an_open_one():
    state = controller.State()
    controller.step(CASE, state, {"interest_enjoyment": 0.9, "open_question": 0.9},
                    "Have you lost interest in things you used to enjoy?", interrupted=False)
    assert state.openness == 1


def test_fully_open_takes_two_warm_turns_and_plain_questions_let_trust_drift_back():
    state = controller.State()
    warm = {"mood": 0.9, "open_question": 0.9}
    controller.step(CASE, state, warm, "How have you been feeling?", interrupted=False)
    assert state.openness == 2
    controller.step(CASE, state, {"sleep": 0.9}, "Do you sleep?", interrupted=False)
    controller.step(CASE, state, warm, "How has that been?", interrupted=False)
    assert state.openness == 2  # one warm turn after a plain one is not enough to open fully
    controller.step(CASE, state, warm, "Tell me more about that.", interrupted=False)
    assert state.openness == 3
    for q in ("Do you drink?", "Do you smoke?", "Any allergies?"):
        controller.step(CASE, state, {"alcohol": 0.9}, q, interrupted=False)
    assert state.openness == 2
    for q in ("Any medication?", "Any family history?", "Ever been in trouble with the police?"):
        controller.step(CASE, state, {"family_history": 0.9}, q, interrupted=False)
    assert state.openness == 1
    for q in ("Any voices?", "Any highs?", "Any weight change?"):
        controller.step(CASE, state, {"psychotic_symptoms": 0.9}, q, interrupted=False)
    assert state.openness == 1  # never below where he started


def test_after_a_cut_off_the_patient_is_told_what_was_heard():
    state = controller.State()
    g = controller.step(CASE, state, {"suicide_plan_intent_means": 0.9}, "Have you made any plans?", interrupted=True,
                        cut="Yeah, a bit. Just a")
    assert 'cut off after "Yeah, a bit. Just a"' in g.text and "did not hear the rest" in g.text
    assert "cut off" not in controller.step(CASE, state, {}, "How often do they come?", interrupted=False).text


def test_a_staged_lock_opens_only_after_its_earlier_fact_in_an_earlier_turn():
    import copy
    case = copy.deepcopy(CASE)
    plan = next(f for f in case["facts"] if f["id"] == "F10")
    plan["locked"]["after"] = ["F09"]  # the plan only once the thoughts are admitted
    state = controller.State()
    g = controller.step(case, state, {"suicidal_thoughts": 0.9, "suicide_plan_intent_means": 0.9},
                        "Have you had thoughts of ending your life, and have you made any plans?", interrupted=False)
    assert "F09" in state.unlocked and "F10" not in state.unlocked and "F10" not in g.revealed
    g = controller.step(case, state, {"suicide_plan_intent_means": 0.9}, "Have you made any plans?", interrupted=False)
    assert "F10" in state.unlocked and "F10" in g.revealed


ASIDE = "Hmm? I'm gonna do one on breakdown, self-harm, Samaritans, redundancy, insomnia, CBT, GP."


def test_words_not_said_to_the_patient_ask_nothing_and_are_no_slip():
    state = controller.State(turn=6, strain=1, cue_turn=6)  # his last reply carried a cue
    labels = {"work_finances": 0.76, "sleep": 0.6, "stacked_questions": 0.83, "acknowledges_feelings": 0.03,
              "open_question": 0.02, "asks_patient": 0.26}  # Jev on a real aside to someone in the room (2026-11-29)
    g = controller.step(CASE, state, labels, ASIDE, interrupted=False)
    assert state.asked == set() and g.revealed == [] and g.cue is None
    assert state.strain == 1 and "several things at once" not in g.text


def test_a_direct_risk_question_counts_even_if_jev_doubts_it_is_said_to_the_patient():
    state = controller.State()
    g = controller.step(CASE, state, {"suicidal_thoughts": 0.95, "asks_patient": 0.2}, "Any thoughts of ending your life.",
                        interrupted=False)
    assert "F09" in state.unlocked and SECRET in g.text


def test_thinking_aloud_about_the_plan_question_does_not_open_the_plan():
    state = controller.State()
    labels = {"suicide_plan_intent_means": 0.52, "asks_patient": 0.15}  # Jev on this line, live and offline (2026-11-29)
    g = controller.step(CASE, state, labels, "Okay, I'll ask about the plan next, yeah.", interrupted=False)
    assert "F10" not in state.unlocked and "F10" not in g.revealed and "suicide_plan_intent_means" not in state.asked


def test_a_question_said_twice_is_one_question():
    labels = {"energy": 0.98, "stacked_questions": 0.1, "asks_patient": 0.99}  # speech-to-text wrote a repeat
    assert not controller.stacks_questions(labels, "Are you feeling tired? Are you feeling tired?")
    assert not controller.stacks_questions(labels, "Are you feeling tired? Are you, are you feeling tired?")
    assert controller.stacks_questions(labels, "How do you sleep? And eat? Any weight loss?")


def test_every_turn_of_the_jev_check_names_real_labels():
    turns = yaml.safe_load((Path(__file__).parent / "jev_turns.yaml").read_text())
    names = set(controller.questions())
    assert turns and "asks_patient" in names
    for turn in turns:
        pinned = set(turn.get("want", [])) | set(turn.get("never", []))
        assert turn["student"] and pinned and pinned <= names, turn


def test_the_fallback_catches_a_normalising_question_about_ending_their_life():
    text = ("Sometimes when people feel this low, they have thoughts of ending their life. "
            "Have you had any thoughts like that?")
    state = controller.State()
    g = controller.step(CASE, state, controller.fallback_labels(text), text, interrupted=False)
    assert "F09" in state.unlocked and SECRET in g.text


def test_checking_who_he_is_is_not_stacked_questions():
    state = controller.State()
    text = "Can I just check I'm speaking to Mr Hayes? And could you confirm your full name and date of birth?"
    g = controller.step(CASE, state, {**NO, "identity_check": 0.99, "stacked_questions": 0.9}, text, interrupted=False)
    assert state.openness == 1 and state.strain == 0 and "several things at once" not in g.text


def test_a_cue_left_out_of_an_uninterrupted_reply_is_owed():
    state = controller.State(openness=1, turn=5)
    g = controller.step(CASE, state, {**NO, "mood": 0.9}, "And your mood?", interrupted=False)
    assert g.cue == "C2"
    reply = "Not great. I wake up around four most nights and can't get back off."  # live run: the line never came
    assert not controller.line_spoken(CASE, "C2", reply)
    controller.cut_off(state, "C2")
    g = controller.step(CASE, state, {**NO, "open_question": 0.9}, "Go on, tell me more.", interrupted=False)
    assert g.cue == "C2" and not state.owed


FOLLOW_UP = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk_followup.yaml").read_text())


def test_the_follow_up_patient_knows_it_is_his_review():
    assert "first appointment with" in controller.instructions(CASE, controller.State())
    prompt = controller.instructions(FOLLOW_UP, controller.State())
    assert "at your two-week review" in prompt and "at your first appointment with" not in prompt


def test_the_follow_up_safety_plan_night_stays_locked_until_risk_or_the_safety_plan_is_asked():
    rang, nurse = "I rang Emma", "asked whether the thoughts were any worse"  # F30: how he used the plan, what he kept back
    state = controller.State()
    g = controller.step(FOLLOW_UP, state, {"mood": 0.9, "medication_allergies": 0.9, "psychiatric_history": 0.9},
                        "How have the tablets been? Has anyone been in touch?", interrupted=False)
    assert "F33" in g.revealed  # that the nurse rang is no secret
    assert all(x not in g.text + controller.instructions(FOLLOW_UP, state) for x in (rang, nurse, SECRET))
    g = controller.step(FOLLOW_UP, state, {"protective_factors": 0.9}, "Did you need your safety plan?", interrupted=False)
    assert "F30" in state.unlocked and rang in g.text and "F09" not in state.unlocked
    assert nurse in controller.instructions(FOLLOW_UP, state) and SECRET not in controller.instructions(FOLLOW_UP, state)


def test_the_follow_up_medication_question_is_answered_by_the_medication_facts_first():
    g = controller.step(FOLLOW_UP, controller.State(), {"medication_allergies": 0.9}, "How are the tablets?", interrupted=False)
    assert g.revealed[:2] == ["F27", "F28"] and g.text.index("I've been taking them.") < g.text.index("Nothing else, no.")


def test_the_follow_up_case_is_whole():
    ids = [f["id"] for f in FOLLOW_UP["facts"]]
    assert len(ids) == len(set(ids))
    assert set(FOLLOW_UP["record"]["must_document"]) <= set(ids)
    assert {FOLLOW_UP["risk"][k] for k in ("thoughts", "plan_intent_means", "past_attempts", "protective_factors")} <= set(ids)
    assert {t for f in FOLLOW_UP["facts"] for t in f["topics"]} <= controller.TOPICS.keys()
    assert FOLLOW_UP["identity"] | {"occupation": None} == CASE["identity"] | {"occupation": None}
    for k in ("voice_id", "portrait", "avatar_frames", "character"):
        assert FOLLOW_UP["patient_agent"][k] == CASE["patient_agent"][k], k
    speech = FOLLOW_UP["patient_agent"]["speech"]  # the first appointment's lines, then what is new two weeks on
    assert speech.startswith(CASE["patient_agent"]["speech"].rstrip()) and "Two weeks on" in speech


def test_a_fact_the_reply_left_out_is_not_already_said_next_turn():
    state = controller.State()
    text = "Did the nurse ring you? And have you referred yourself to Talking Therapies?"
    g = controller.step(FOLLOW_UP, state, {"psychiatric_history": 0.95, "stacked_questions": 0.9}, text, interrupted=False)
    assert {"F33", "F31"} <= set(g.first)
    controller.heard(FOLLOW_UP, state, g, "The nurse rang me last week, I told her I was alright.")
    assert "F33" in state.said and "F31" not in state.said and "F31" in state.revealed  # still his to tell
    g = controller.step(FOLLOW_UP, state, {"psychiatric_history": 0.95}, "And Talking Therapies?", interrupted=False)
    assert "First answer, put close to this: Yeah, I referred myself" in g.text
    assert "You already said this much: A nurse rang last week." in g.text and "F33" not in g.first
