from pathlib import Path

import yaml

from agent_sim import Agent, labels, weak_interview
from trainr_server import drills, replay

CASE = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk.yaml").read_text())


def test_replay_gives_back_the_agents_state_and_guidance():
    a = Agent(CASE)
    weak_interview(a)
    w = replay.walk(CASE, a.turns)
    assert w.state == a.state.to_dict() and replay.problems(CASE, w, a.state.to_dict()) == []
    assert [s.cue for s in w.steps if s.cue] == a.state.cues
    assert not any(s.fallback for s in w.steps)


def test_replay_reports_a_state_it_cannot_reproduce():
    a = Agent(CASE)
    weak_interview(a)
    a.turns[2]["labels"] = labels("suicidal_thoughts")  # as if the case file or a label changed since
    w = replay.walk(CASE, a.turns)
    assert replay.problems(CASE, w, a.state.to_dict())


def test_interruptions_and_missing_student_times_replay_as_the_agent_saw_them():
    a = Agent(CASE)
    a.student("How has your mood been?", "mood", cut_off=True)
    a.student("Sorry, go on.", "open_question", times=False)
    a.student("Have you had thoughts of ending your life?", lab={"suicidal_thoughts": 1.0})  # keyword fallback
    w = replay.walk(CASE, a.turns)
    assert w.state == a.state.to_dict() and a.state.interruptions == 1
    assert [s.interrupted for s in w.steps] == [False, True, False]
    assert [s.fallback for s in w.steps] == [False, False, True]
    out = replay.outcome(CASE, w.steps, w.start)
    assert "F09" in out["opened"] and "F09" in {f["id"] for f in out["told"]} and out["fallback"] == 1


def test_a_moment_is_a_reply_that_said_its_cue_line():
    a = Agent(CASE)
    weak_interview(a)
    w = replay.walk(CASE, a.turns)
    ms = drills.moments(CASE, w)
    assert {m["cue"]["id"] for m in ms} == set(a.state.cues)
    # the agent tags every item of one reply: two items carry C2, one Moment
    c2 = next(m for m in ms if m["cue"]["id"] == "C2")
    step = w.steps[c2["step"]]
    a2 = Agent(CASE)
    weak_interview(a2)
    i = next(i for i, t in enumerate(a2.turns) if t["id"] == c2["turn"]["id"])
    a2.turns.insert(i + 1, {**a2.turns[i], "id": 999, "text": "And I just lie there."})
    assert len([m for m in drills.moments(CASE, replay.walk(CASE, a2.turns)) if m["cue"]["id"] == "C2"]) == 1
    # a cue the agent planned but the patient never said is no Moment
    a3 = Agent(CASE)
    weak_interview(a3)
    for t in a3.turns:
        if "C2" in t["cues"]:
            t["text"] = "I don't know really."
    assert "C2" not in {m["cue"]["id"] for m in drills.moments(CASE, replay.walk(CASE, a3.turns))}
    assert step.cue == "C2"


def test_start_data_resumes_after_the_cue_and_before_the_line():
    a = Agent(CASE)
    weak_interview(a)
    w = replay.walk(CASE, a.turns)
    m = next(m for m in drills.moments(CASE, w) if m["cue"]["id"] == "C2")
    r = drills.start_data(CASE, a.turns, w, m, 120)
    assert "C2" in r["state"]["cues"] and r["cue"] == "C2"
    assert r["state"]["turn"] == sum(role == "user" for role, _ in r["history"])
    assert r["replies"] == sum(role == "assistant" for role, _ in r["history"])
    assert r["opening"] == m["turn"]["text"] and r["history"][-1][0] == "user"
    assert drills._opening("Low. Some days I wonder what the point of carrying on is, I mean", m["cue"]["patient_line"],
                           True) == "Low. Some days I wonder what the point of carrying on is."
