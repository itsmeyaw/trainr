import importlib.util
import itertools
import re
import sys
from pathlib import Path

import yaml
from test_record import _fake_llm, _note

from trainr_server import asked, cases, record
from trainr_server.db import Turn

ROOT = Path(__file__).resolve().parents[2]


def _controller():
    """The agent's controller, loaded by path: its keyword rules label a turn when the Jev call fails."""
    spec = importlib.util.spec_from_file_location("trainr_agent_controller", ROOT / "agent/trainr_agent/controller.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses look the module up while it loads
    spec.loader.exec_module(mod)
    return mod


def _script_turns(name: str) -> list[Turn]:
    """A team Script as stored turns, each student line labelled by the keyword rules alone."""
    rules = _controller().fallback_labels
    lines = yaml.safe_load((ROOT / "scenarios/scripts" / f"{name}.yaml").read_text())["lines"]
    return [Turn(speaker="student", text=x["student"], labels=rules(x["student"])) if "student" in x
            else Turn(speaker="patient", text=x["patient"]) for x in lines]


def _jev(**hits):
    """Labels shaped like a Jev answer: a probability for every question."""
    return {t: hits.get(t, 0.02) for t in asked.TOPICS} | {"open_question": 0.4, "acknowledges_feelings": 0.1, "closing": 0.01}


def _judge_llm(**answers):
    """Stands in for the judge model. Each topic gets a (status, quote), or a list of them for the 1st, 2nd, 3rd call;
    other topics are absent. Keeps the last system prompt."""
    calls = itertools.count()

    def llm(system, prompt, schema):
        n, llm.system, out = next(calls), system, []
        for topic in re.findall(r"^- (\w+):", prompt, re.M):
            a = answers.get(topic, ("absent", ""))
            status, quote = a[min(n, len(a) - 1)] if isinstance(a, list) else a
            out.append({"check": topic, "status": status, "quotes": [quote] if quote else [], "note": "One turn."})
        return {"results": out}
    return llm


def test_a_question_the_keyword_rules_miss_is_not_reported_as_not_asked():
    said = "What keeps you safe when those thoughts come?"  # no keyword rule matches it
    got = asked.judge(_script_turns("depression_risk-strong"), llm=_judge_llm(protective_factors=("present", said)))
    rep = record.grade(_note(), cases.load("depression_risk"), got, llm=_fake_llm(absent={"F12"}))
    line = next(f for f in rep["feedback"] if "Biscuit" in f["text"])
    assert line["text"].startswith("You asked about protective factors but the note does not record") and line["quote"] == said
    assert next(f for f in rep["facts"] if f["id"] == "F12")["asked_quote"] == said


def test_not_asked_needs_every_run_and_no_jev_label():
    rules = _controller().fallback_labels
    turns = [Turn(speaker="student", text="Any plans for the weekend?", labels=rules("Any plans for the weekend?")),
             Turn(speaker="patient", text="Not really."),
             Turn(speaker="student", text="Do you drink at all?", labels=_jev(alcohol=0.9, drugs=0.7))]
    got = asked.judge(turns, llm=_judge_llm(alcohol=[("present", "Do you drink at all?")] * 2 + [("absent", "")]))
    assert got["alcohol"]["asked"] is True and got["alcohol"]["quote"] == "Do you drink at all?"
    assert got["drugs"]["asked"] is None  # every run says no, but the Jev label says yes
    assert got["suicide_plan_intent_means"]["asked"] is False  # a keyword hit cannot stop a "not asked"
    assert got["family_history"] == {"asked": False, "quote": "", "votes": ["absent"] * 3}
    one = asked.judge(turns, llm=_judge_llm(alcohol=[("present", "Do you drink at all?")] + [("absent", "")] * 2))
    assert one["alcohol"]["asked"] is None and one["alcohol"]["quote"] == "Do you drink at all?"


def test_a_misheard_question_is_unverified_and_quoted_as_heard():
    turns = [Turn(speaker="student", text="What tips you going at the moment?"),
             Turn(speaker="patient", text="Sorry, what was that?")]
    got = asked.judge(turns, llm=_judge_llm(protective_factors=("not_observable", "What tips you going at the moment?")))
    assert got["protective_factors"] == {"asked": None, "quote": "What tips you going at the moment?",
                                         "votes": ["not_observable"] * 3}


def test_a_quote_must_be_the_students_own_words():
    turns = [Turn(speaker="student", text="How are things at home?"),
             Turn(speaker="patient", text="My sister checks on me every day."),
             Turn(speaker="student", text="Sleep?")]
    got = asked.judge(turns, llm=_judge_llm(social_support_living=("present", "My sister checks on me every day"),
                                            mood=("present", "things"), sleep=("present", "Sleep")))
    assert got["social_support_living"]["asked"] is None  # the patient's words
    assert got["mood"]["asked"] is None  # one word of a longer turn matches too much
    assert got["sleep"]["asked"] is True  # a one-word turn


def test_one_question_split_over_two_rows_is_one_turn():
    turns = [Turn(speaker="student", text="Sometimes when people feel this low, they have thoughts of ending their life."),
             Turn(speaker="student", text="Have you had any thoughts like that?"),
             Turn(speaker="patient", text="Sometimes, at night.", played_text="Sometimes,")]
    llm = _judge_llm(suicidal_thoughts=("present", "thoughts of ending their life. Have you had any thoughts like that?"))
    assert asked.judge(turns, llm=llm)["suicidal_thoughts"]["asked"] is True
    assert llm.system.endswith("\nS1: Sometimes when people feel this low, they have thoughts of ending their life. "
                               "Have you had any thoughts like that?\nP: Sometimes,")


def test_without_turns_or_a_judge_every_topic_is_unverified():
    def broken(system, prompt, schema):
        raise RuntimeError("Bedrock is unavailable")

    calls = []
    for got in (asked.judge([Turn(speaker="student", text="How is your sleep?")], llm=broken),
                asked.judge([Turn(speaker="patient", text="Hello.")], llm=lambda *a: calls.append(a))):
        assert got == asked.unknown()
    assert not calls


def test_keyword_labels_are_told_apart_from_jev_labels():
    rules = _controller().fallback_labels
    assert asked.fallback(Turn(speaker="student", text="", labels=rules("Have you made any plans to act on them?")))
    assert asked.fallback(Turn(speaker="student", text="", labels={}))
    assert not asked.fallback(Turn(speaker="student", text="", labels=_jev(sleep=1.0)))


def test_the_topics_are_the_agents():
    assert asked.TOPICS == _controller().TOPICS
    for p in sorted((ROOT / "scenarios/cases").glob("*.yaml")):
        topics = {t for f in yaml.safe_load(p.read_text()).get("facts") or [] for t in f["topics"]}
        assert topics <= set(asked.TOPICS), p.name
    assert set(record.SYMPTOM_TOPIC.values()) <= set(asked.TOPICS)


def test_the_judge_is_told_a_reflection_counts_as_the_patient_agent_counts_it():
    # agent/trainr_agent/controller.py GATE["asks_patient"] passes reflections and summaries; the two must agree,
    # or a Student who reflects well sees "Unverified" next to what the Patient told them
    assert "reflect" in _controller().GATE["asks_patient"]
    assert "Reflecting back or summing up" in asked.RULES and "Giving information or advice" in asked.RULES
