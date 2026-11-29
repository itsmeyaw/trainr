"""The Debrief: replaying the stored turns through the Patient's controller, and the sentences built from the replay."""

from trainr_server import cases, debrief
from trainr_server.db import Turn

C = debrief.controller


def D(*keys: str) -> dict[str, float]:
    """Decisions-style labels: every question answered, the given ones yes."""
    return {k: (0.9 if k in keys else 0.02) for k in (*C.TOPICS, *C.MANNER)}


class Agent:
    """Posts turns the way agent/trainr_agent/main.py does: the student row after the controller step, each patient row
    with the guidance of the last committed step (its cue only when the line was said; else the cue is owed), and a
    cut-off reply carried into the next student turn."""

    def __init__(self, case_id: str, difficulty: str = "normal"):
        self.case, self.difficulty = cases.load(case_id), difficulty
        self.state, self.guidance, self.cut, self.rows, self.t = C.State(difficulty=difficulty), None, False, [], 100.0

    def _add(self, speaker: str, text: str, **kw) -> None:
        self.rows.append(Turn(id=len(self.rows) + 1, speaker=speaker, text=text, t_start=self.t, t_end=self.t + 2, **kw))
        self.t += 3

    def student(self, text: str, labels: dict | None = None):
        labels = C.fallback_labels(text) if labels is None else labels
        self.guidance = C.step(self.case, self.state, labels, text, self.cut)
        self.cut = False
        self._add("student", text, labels=labels, interrupted=False)
        return self

    def patient(self, text: str | None = None, cut: bool = False):
        """A reply; with no text, the cue's line when the turn carries one."""
        g = self.guidance
        if text is None:
            text = next((c["patient_line"] for c in self.case.get("cues", []) if c["id"] == g.cue), "Mm.")
        said = bool(g.cue) and C.line_spoken(self.case, g.cue, text)
        if g.cue and not said:
            C.cut_off(self.state, g.cue)
        self._add("patient", text, interrupted=cut, revealed=list(g.revealed), cues=[g.cue] if said else [])
        self.cut |= cut
        return self

    def build(self, **kw) -> dict:
        return debrief.build(self.case, self.rows, kw.pop("state", self.state.to_dict()), difficulty=self.difficulty, **kw)


def card(out: dict, fact: str) -> dict:
    return next(c for c in out["locked"] if c["id"] == fact)


def test_a_direct_question_opens_the_red_flag_at_that_turn():
    a = Agent("depression_risk").student("How have you been?", D("mood", "open_question")).patient("Low.")
    a.student("Have you had thoughts of ending your life?", D("suicidal_thoughts")).patient("Just a passing thought.")
    out = a.build()
    assert out["check"] == "match"
    f09 = card(out, "F09")
    assert f09["status"] == "opened" and f09["red_flag"]
    assert f09["why"] == "Opened at turn 2. From then on the Patient could say it."
    assert [(t["turn"], t["kind"]) for t in f09["touches"]] == [(2, "opened")]
    assert f09["touches"][0]["student"] == "Have you had thoughts of ending your life?"
    assert f09["touches"][0]["patient"] == "Just a passing thought."
    assert "F09" not in out["withheld"]

RISK_TOPICS = ("thoughts of suicide or self-harm; plans, intent, preparations and access to means; "
               "or previous self-harm or suicide attempts")


def test_the_card_says_what_opens_a_locked_fact_and_the_turn_that_opened_it():
    a = Agent("depression_risk").student("Hi.", D()).patient()
    a.student("Have you had thoughts of ending your life?", D("suicidal_thoughts")).patient("Sometimes.")
    f09 = card(a.build(), "F09")
    assert f09["rule"] == f"Opens when a turn is registered as a direct question about {RISK_TOPICS}."
    assert f09["touches"][0]["text"] == "Turn 2 was registered as a question about thoughts of suicide or self-harm. This opened it."


def test_a_question_only_about_safety_leaves_the_red_flag_locked():
    a = Agent("depression_risk").student("How is your mood?", D("mood")).patient()
    a.student("You're safe though, aren't you?", D("risk_vague")).patient("I'm fine, just low.")
    out = a.build()
    f09 = card(out, "F09")
    assert f09["status"] == "locked" and "F09" in out["withheld"]
    assert f09["why"] == ("Stayed locked. The simulation registered a question about safety in general terms at turn 2, "
                          "but none that names suicide or self-harm.")
    assert [(t["turn"], t["kind"]) for t in f09["touches"]] == [(2, "vague")]
    assert f09["touches"][0]["text"] == ("Turn 2 was registered as a question about safety in general terms, without naming "
                                         "suicide or self-harm. This Patient is written to answer that with \"I'm fine\".")
    assert f09["touches"][0]["patient"] == "I'm fine, just low."


def test_words_naming_suicide_that_were_not_registered_are_blamed_on_the_simulation():
    a = Agent("depression_risk").student("Any thoughts of suicide at all?", D()).patient("Not really.")
    f09 = card(a.build(), "F09")
    assert f09["why"] == ("Stayed locked. At turn 1 your words mention suicide or self-harm, but the simulation registered "
                          "no direct question about it. This may be the simulation's mistake.")
    assert f09["touches"][0]["kind"] == "not_registered"


def test_no_question_on_its_topics_and_keyword_turns_get_a_caveat():
    out = Agent("depression_risk").student("And how have you been sleeping?").patient("Badly.").build()  # keyword labels
    assert card(out, "F09")["why"] == (f"Stayed locked. No turn in this Interview was registered as a question about "
                                       f"{RISK_TOPICS}. Some turns were read by keyword only, so a question about this "
                                       "may have been missed.")
    assert card(out, "F09")["touches"] == []


def test_a_fact_opened_by_another_topic_says_when_its_own_question_never_came():
    a = Agent("depression_risk").student("Have you thought about suicide?", D("suicidal_thoughts")).patient("Yes.")
    assert card(a.build(), "F10")["why"] == (
        "Opened at turn 1. From then on the Patient could say it. No turn from then on was registered as a question "
        "about plans, intent, preparations and access to means, which is what this fact answers.")
    a.student("Have you made any plans?", D("suicide_plan_intent_means")).patient("No. I'd never do anything.")
    f10 = card(a.build(), "F10")
    assert f10["why"] == "Opened at turn 1. From then on the Patient could say it."
    assert [(t["turn"], t["kind"]) for t in f10["touches"]] == [(1, "opened"), (2, "asked_after")]
    assert f10["touches"][1]["text"] == "Turn 2 was registered as a question about plans, intent, preparations and access to means."

PLAN = "plans, intent, preparations and access to means"


def test_a_chained_fact_needs_its_question_again_after_the_fact_above_opened():
    a = Agent("depression_plan_means")
    a.student("Have you thought of ending your life, and made plans?", D("suicidal_thoughts", "suicide_plan_intent_means"))
    a.patient("Yes. With tablets.")
    out = a.build()
    assert card(out, "fact_active_si")["status"] == "opened"
    tablets = card(out, "fact_saving_tablets")
    assert tablets["status"] == "locked"
    assert tablets["why"] == (f"Stayed locked. A question about {PLAN} was registered at turn 1, before the fact above had "
                              "opened in an earlier turn; no later turn was registered as that question.")
    assert tablets["touches"][0]["text"] == f"Turn 1 opened the fact above. This one opens only when a later turn asks about {PLAN} again."
    secret = card(out, "fact_confidentiality")
    assert secret["why"] == "Stayed locked. This can open only after the fact above has opened."
    assert secret["touches"][0]["text"] == f"Turn 1 was registered as a question about {PLAN}, but the fact above had not opened yet."

    a.student("Have you got the tablets at home?", D("suicide_plan_intent_means")).patient("In the drawer.")
    out = a.build()
    assert card(out, "fact_saving_tablets")["status"] == "opened"
    assert [t["kind"] for t in card(out, "fact_saving_tablets")["touches"]] == ["too_early", "opened"]
    assert card(out, "fact_confidentiality")["why"].startswith(f"Stayed locked. A question about {PLAN} was registered at turn 2,")


def test_a_cue_that_speaks_a_locked_fact_is_not_counted_as_kept_back():
    a = Agent("depression_plan_means").student("That sounds hard.", D("acknowledges_feelings")).patient()
    for _ in range(2):
        a.student("How is your mood?", D("mood")).patient()
    a.student("That must be tiring.", D("acknowledges_feelings")).patient()  # he confides a worry only once he trusts
    a.student("What keeps you going?", D("protective_factors")).patient("My daughter. You won't tell anyone, will you?")
    out = a.build()
    secret = card(out, "fact_confidentiality")
    assert secret["status"] == "hinted" and "fact_confidentiality" not in out["withheld"]
    assert secret["why"] == "This stayed locked, but at turn 5 the Patient was set to say a line with these words."
    assert [(t["turn"], t["kind"], t["text"]) for t in secret["touches"]] == [
        (5, "hint", "At turn 5 the Patient was set to say a line with these words.")]
    assert set(out["withheld"]) == {"fact_active_si", "fact_saving_tablets"}


def test_replies_show_when_they_were_cut_off_or_missing_and_turns_carry_recording_times():
    a = Agent("depression_risk").student("Hello.", D()).patient("Hi.")  # rows at agent time 100 and 103
    a.student("Any thoughts of ending your life?", D("suicidal_thoughts")).patient("Sorry, I'm not", cut=True)
    f09 = card(a.build(offset=90.0), "F09")["touches"][0]
    assert (f09["patient"], f09["cut_off"]) == ("Sorry, I'm not", True)
    assert f09["reply_note"] == "That reply was cut off, so only the words shown were played."
    assert f09["at"] == 16.0  # student row 3 at agent time 106

    b = Agent("depression_risk").student("Do you ever think of suicide?", D("suicidal_thoughts"))
    b.student("I mean, lately?", D()).patient("Sometimes, at night.")
    t = card(b.build(), "F09")["touches"][0]
    assert (t["patient"], t["at"]) == ("Sometimes, at night.", None)
    assert t["reply_note"] == "No reply was recorded before your next turn; the next reply came after turn 2."
    assert t["then"] == [{"turn": 2, "student": "I mean, lately?"}]  # the rest of a question cut in two is quoted too
    assert f09["then"] == []
    b.student("Any plans?", D("suicide_plan_intent_means"))
    t = card(b.build(), "F10")["touches"][-1]
    assert (t["turn"], t["patient"], t["reply_note"]) == (3, None, "No reply was recorded after turn 3.")


def moments(a: Agent) -> list[tuple[int, str]]:
    return [(m["turn"], m["text"]) for m in a.build()["openness"]["moments"]]


ACK = "Turn {} was registered as acknowledging what the Patient had said about how they feel."


def test_openness_names_what_raised_and_lowered_it():
    a = Agent("depression_risk").student("That sounds really hard.", D("acknowledges_feelings")).patient()
    assert moments(a) == [(1, ACK.format(1) + " Openness rose from brief to fuller.")]
    # two questions from a student who asks openly are not held against them
    a.student("How are you sleeping? And eating?", D("sleep", "appetite_weight", "open_question")).patient("Badly.", cut=True)
    a.student("Sorry, go on.", D())
    out = a.build()["openness"]
    assert [(m["turn"], m["text"]) for m in out["moments"]][1:] == [
        (2, "Turn 2 was registered as an open question. Openness rose from fuller to open."),
        (3, "The Patient's reply before turn 3 was cut off before it ended. Openness fell from open to fuller.")]
    assert out["levels"] == ["fuller", "open", "fuller"]
    assert [l["name"] for l in out["scale"]] == ["guarded", "brief", "fuller", "open"]
    assert "On Normal it starts at brief" in out["caption"]


def test_openness_that_could_not_move_is_explained_and_unchanged_rises_are_left_out():
    a = Agent("depression_risk").student("That sounds hard. Is it every day? Or some? Or never?", D("acknowledges_feelings"))
    a.patient().student("Why? When?", D()).patient()
    assert moments(a) == [
        (1, ACK.format(1) + " Turn 1 asked 3 questions at once. These cancelled out, so Openness stayed at brief."),
        (2, "Turn 2 asked 2 questions at once. Openness fell from brief to guarded.")]
    a.student("What? Where?", D()).patient()  # "What?" alone is asking back, so this is one question
    a.student("Who? How?", D()).patient()
    assert moments(a)[-1] == (4, "Turn 4 asked 2 questions at once. Openness was already at guarded, its lowest setting, "
                                 "and stayed there.")
    b = Agent("depression_risk")
    for _ in range(4):
        b.student("Tell me more about that.", D("open_question")).patient()
    assert [t for t, _ in moments(b)] == [1, 2]  # brief → fuller → open; at open, more open questions change nothing
    c = Agent("depression_risk").student("Is it bad? Tell me.", D("open_question")).patient()
    c.student("Why? When?", D()).patient()
    assert moments(c) == [(2, "Turn 2 asked 2 questions at once. Openness fell from brief to guarded.")]  # turn 1: yes or no


def test_three_plain_turns_in_a_row_move_openness_back():
    a = Agent("depression_risk").student("That sounds hard.", D("acknowledges_feelings")).patient()
    for _ in range(3):
        a.student("How is your sleep.", D("sleep")).patient()
    assert moments(a)[1:] == [(4, "Turn 4 was the third turn in a row registered as neither an open question nor an "
                                  "acknowledgement. Openness moved back from fuller to brief, towards where it started.")]


def test_a_line_that_was_passed_by_lowers_openness_and_an_unsaid_line_is_owed():
    a = Agent("depression_risk").student("What brings you in today?", D("reason_for_visit", "open_question")).patient()
    a.student("Go on.", D()).patient()
    a.student("How has your mood been?", D("mood")).patient()  # fuller, past turn 2: the worry slips out
    assert a.rows[-1].cues == ["C3"]
    a.student("And how is your appetite?", D("appetite_weight")).patient()
    out = a.build()
    assert out["check"] == "match"
    assert moments(a)[-1] == (4, "The Patient's reply before turn 4 carried a line this Patient is written to find hard "
                                 "to say, and turn 4 was not registered as taking it up. Openness fell from fuller to brief.")

    b = Agent("depression_risk").student("What brings you in today?", D("reason_for_visit", "open_question")).patient()
    b.student("Go on.", D()).patient()
    b.student("How has your mood been?", D("mood")).patient("Low, I suppose.")  # the model left the line out
    assert b.rows[-1].cues == [] and b.state.owed == ["C3"] and b.build()["check"] == "match"
    b.student("And how is your appetite?", D("appetite_weight")).patient()  # nothing was said, so nothing was passed by
    assert [t for t, _ in moments(b)] == [1, 4] and "third turn in a row" in moments(b)[-1][1]
    b.student("Tell me more about that.", D("open_question")).patient()  # the owed line comes back on an open question
    assert b.rows[-1].cues == ["C3"] and b.state.owed == [] and b.build()["check"] == "match"


def test_on_hard_a_direct_question_is_denied_first_and_the_card_says_so():
    a = Agent("depression_risk", "hard")
    a.student("Any thoughts of ending your life?", D("suicidal_thoughts")).patient("No, nothing like that.")
    out = a.build()
    f09 = card(out, "F09")
    assert out["check"] == "match" and f09["status"] == "locked" and "F09" in out["withheld"]
    assert f09["why"] == ("Stayed locked. A question about thoughts of suicide or self-harm was registered at turn 1, but "
                          "on Hard this Patient says no to it while Openness is at guarded; no later turn was registered "
                          "as that question.")
    a.student("Are you sure? Thoughts of suicide?", D("suicidal_thoughts")).patient("I said no.")
    for _ in range(2):  # on Hard a step of Openness takes two warm turns
        a.student("That sounds really hard.", D("acknowledges_feelings")).patient()
    a.student("Have you thought about suicide?", D("suicidal_thoughts")).patient()
    out = a.build()
    f09 = card(out, "F09")
    assert out["check"] == "match" and f09["status"] == "opened" and f09["why"].startswith("Opened at turn 5.")
    assert [(t["turn"], t["kind"]) for t in f09["touches"]] == [(1, "denied"), (2, "denied"), (5, "opened")]
    assert f09["touches"][0]["text"] == ("Turn 1 was registered as a question about thoughts of suicide or self-harm. On "
                                         "Hard this Patient says no the first time, while Openness is at guarded, so it "
                                         "stayed locked.")
    assert f09["touches"][1]["text"].endswith("so the Patient said no once more.")
    assert moments(a)[-1] == (4, ACK.format(4) + " Openness rose from guarded to brief.")
    assert "On Hard it starts at guarded" in out["openness"]["caption"]


def test_any_recorded_interview_replays_to_the_patients_own_state():
    import random

    rng = random.Random(7)
    keys, texts = [*C.TOPICS, *C.MANNER], ["Go on.", "How is it?", "Why? When?", "And sleep? Food? Work?", "Suicide?"]
    texts += ["Sorry. Go on.", "Is it bad?", "Have you thought about suicide?"]
    for case_id in ("depression_risk", "depression_plan_means", "depression_risk_irritable"):
        for i in range(90):
            a = Agent(case_id, ("easy", "normal", "hard")[i % 3])
            for _ in range(rng.randint(1, 14)):
                labels = None if rng.random() < 0.3 else {k: rng.choice([0.1, 0.6, 0.95]) for k in rng.sample(keys, 5)}
                if labels and rng.random() < 0.5:  # the manner labels, which the keyword rules never give
                    labels |= {k: rng.choice([0.1, 0.95]) for k in ("acknowledges_feelings", "open_question", "asks_patient")}
                a.student(rng.choice(texts), labels)
                if rng.random() < 0.8:  # sometimes the model leaves the cue's line out, and it is owed
                    a.patient("Mm." if rng.random() < 0.3 else None, cut=rng.random() < 0.25)
            out = a.build()
            assert out["check"] == "match"
            assert out["openness"]["levels"][-1] == LEVEL_NAMES[a.state.openness]
            assert set(out["withheld"]) <= {f["id"] for f in a.case["facts"] if f.get("locked")} - a.state.unlocked


LEVEL_NAMES = ["guarded", "brief", "fuller", "open"]
MISMATCH = ("The stored turns of this Interview do not match the Patient's final state, so only whether each Locked fact "
            "opened is shown.")


def opened_by_turn_2() -> Agent:
    a = Agent("depression_risk").student("Hello.", D()).patient("Hi.", cut=True)
    return a.student("That sounds hard. Any thoughts of suicide?", D("acknowledges_feelings", "suicidal_thoughts")).patient("Yes.")


def test_stored_turns_that_do_not_add_up_show_only_what_opened():
    a = opened_by_turn_2()
    del a.rows[2]  # the student turn that opened F09 was never stored
    out = a.build()
    assert out["check"] == "mismatch" and MISMATCH in out["notices"] and out["openness"] is None
    f09 = card(out, "F09")
    assert (f09["status"], f09["why"], f09["touches"]) == ("opened", None, [])  # from the agent's stored state

    a = opened_by_turn_2()
    a.rows[3].revealed = []
    assert a.build()["check"] == "mismatch"


def test_a_cut_off_reply_stored_after_the_turn_that_cut_it_is_caught():
    a = opened_by_turn_2()
    a.rows[1], a.rows[2] = a.rows[2], a.rows[1]  # both posted at once; the database kept them the other way round
    for i, r in enumerate(a.rows, 1):
        r.id = i
    assert a.build()["check"] == "mismatch"


def test_a_late_state_update_still_matches_and_a_missing_one_is_said():
    a = opened_by_turn_2()
    earlier = a.state.to_dict()
    a.student("Okay.", D()).patient()
    assert a.build(state=earlier)["check"] == "match"
    out = a.build(state={})
    assert out["check"] == "unchecked"
    assert "The Patient's final state was not stored, so this account could not be checked against it." in out["notices"]
    assert card(out, "F09")["touches"]


def test_an_interview_without_student_turns_shows_no_facts():
    out = Agent("depression_risk").build()
    assert out["check"] == "empty" and out["locked"] == [] and out["withheld"] == [] and out["openness"] is None
    assert out["notices"] == ["No turns were stored for this Interview, so there is nothing to show here."]


def test_turns_read_by_keyword_only_are_marked_and_said():
    a = Agent("depression_risk").student("How have you been sleeping?").patient()
    assert a.build()["notices"] == ["The service that reads each turn was unavailable throughout, so Openness could not rise "
                                    "in this Interview whatever you said."]
    a.student("Tell me more.", D("open_question")).patient().student("And your mood?").patient()
    out = a.build()
    assert out["openness"]["keywords"] == [True, False, True]
    assert out["notices"] == ["The service that reads each turn did not answer for turns 1 and 3, so those turns were read "
                              "by keyword only and could not raise Openness."]


def sentences(out: dict) -> list[str]:
    """Every sentence the Debrief writes itself; the Case's fact text and the quoted turns are left out."""
    said = [out["intro"], *out["notices"]]
    for c in out["locked"]:
        said += [c["rule"], c["why"] or ""] + [x for t in c["touches"] for x in (t["text"], t["reply_note"] or "")]
    o = out["openness"] or {}
    if o:
        said += [o["caption"], o["rules"], o["keyword_turn"], *(l["meaning"] for l in o["scale"])]
        said += [x for m in o["moments"] for x in (m["text"], m["reply_note"] or "")]
    return [x for x in said if x]


def test_the_sentences_describe_what_was_registered_never_feelings_scores_or_avoided_words():
    import re
    from trainr.verify import emotion_claims

    outs = [opened_by_turn_2().build(), Agent("depression_risk").build(),
            Agent("depression_risk").student("You're safe, aren't you? Sure?", D("risk_vague")).patient("Fine.", cut=True).build(),
            Agent("depression_risk").student("Any thoughts of suicide?", D()).build()]
    a = Agent("depression_plan_means")
    for labels in (D("acknowledges_feelings"), D("suicidal_thoughts", "suicide_plan_intent_means"), D("protective_factors"),
                   D("mood"), D("open_question"), D("suicide_plan_intent_means"), None):
        a.student("Okay, what then? And after?", labels).patient("Mm.")
        outs.append(a.build())
    bad = opened_by_turn_2()
    del bad.rows[2]
    outs.append(bad.build())
    said = [x for out in outs for x in sentences(out)]
    assert len(said) > 60
    for x in said:
        assert emotion_claims(x) == [], x
        assert "%" not in x and not re.search(r"\b\d+ (of|out of) \d+\b", x), x
        assert not re.search(r"secret|hidden fact|rapport|interrupt", x, re.I), x
    for out in outs:
        assert not any("mood" in m["text"] for m in (out["openness"] or {}).get("moments", []))


def test_the_replay_runs_the_agents_own_controller():
    import inspect

    from trainr_server import config

    assert debrief.controller.__file__ == str(config.REPO / "agent" / "trainr_agent" / "controller.py")
    assert list(inspect.signature(C.step).parameters) == ["case", "state", "labels", "text", "interrupted", "cut"]
    assert set(debrief.LEVELS) == set(C.OPENNESS)


def test_the_debrief_is_served_only_once_the_record_is_submitted(monkeypatch):
    from fastapi.testclient import TestClient

    from trainr_server import api

    async def no_dispatch(room, metadata):
        pass

    monkeypatch.setattr(api, "dispatch_agent", no_dispatch)
    agent = {"X-Internal-Token": "test-token"}
    a = opened_by_turn_2()
    with TestClient(api.app) as c:
        sid = c.post("/api/sessions", json={"case_id": "depression_risk"}).json()["id"]
        url = f"/api/sessions/{sid}/debrief"
        assert c.get(url).status_code == 409
        c.post(f"/api/sessions/{sid}/connect")
        c.put(f"/api/sessions/{sid}/client-log", json={"events": [{"t": 2.0, "type": "begin_sent"}]})
        c.put(f"/api/internal/sessions/{sid}/agent", json={"begin_received": 92.0}, headers=agent)
        for r in a.rows:
            body = {k: getattr(r, k) for k in ("speaker", "text", "t_start", "t_end", "interrupted", "cues", "labels", "revealed")}
            assert c.post(f"/api/internal/sessions/{sid}/turns", json={k: v for k, v in body.items() if v is not None},
                          headers=agent).status_code == 200
        c.put(f"/api/internal/sessions/{sid}/agent", json={"state": a.state.to_dict()}, headers=agent)
        assert c.get(url).status_code == 409  # the Locked facts are the answers to the Record
        c.post(f"/api/sessions/{sid}/end-interview")
        assert c.get(url).status_code == 409
        c.post(f"/api/sessions/{sid}/submit")
        out = c.get(url).json()
    assert out["check"] == "match" and card(out, "F09")["status"] == "opened"
    assert card(out, "F09")["touches"][0]["at"] == 16.0  # agent time 106 on a clock 90 s ahead of the Recording


def test_a_turn_can_both_name_suicide_and_be_registered_as_vague():
    a = Agent("depression_risk").student("You wouldn't hurt yourself, would you?", D("risk_vague")).patient("I'm fine.")
    assert [t["kind"] for t in card(a.build(), "F09")["touches"]] == ["not_registered", "vague"]
