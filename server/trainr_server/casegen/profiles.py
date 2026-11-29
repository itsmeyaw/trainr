"""What the generator knows per diagnosis: the rule, how its criteria map onto the app, its sources, its fact slots.

Only a first depressive episode (F32.0-F32.2) for now: the record grader's checklist and the patient's topics are
F32-only (server/trainr_server/record.py, agent/trainr_agent/controller.py). A new diagnosis is a new Profile here
plus the app changes it needs.
"""

from __future__ import annotations

import importlib.util
import random
import sys
from dataclasses import dataclass, field
from functools import cache

from .. import config
from . import rules


@cache
def controller():
    """The live patient's controller (pure Python), loaded by path: the agent is a separate uv project."""
    p = config.REPO / "agent" / "trainr_agent" / "controller.py"
    spec = importlib.util.spec_from_file_location("trainr_agent_controller", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses look their module up here
    spec.loader.exec_module(mod)
    return mod


def topics() -> tuple[str, ...]:
    return tuple(controller().TOPICS)


@dataclass(frozen=True)
class Slot:
    """One fact the case must have. `kind`: criterion (a met rule criterion: cite), negative (an absent criterion or
    pertinent negative: no citation, must state the absence), clinical (cite), persona (invented, must not carry a
    clinical claim), any (the writer says clinical or persona; clinical ones are cited)."""
    id: str
    topics: tuple[str, ...]
    kind: str
    description: str  # what the fact must say
    icd10: str | None = None  # record.py symptom key, for met criteria
    locked: bool = False
    red_flag: bool = False
    pause: bool = False
    must_document: bool = True
    required: bool = True  # the case is not valid without it


@dataclass(frozen=True)
class Profile:
    rule_id: str
    codes: frozenset[str]
    criteria: dict[str, tuple[str, str]]  # rule criterion id -> (record.py symptom key, patient topic)
    statpearls: tuple[tuple[str, str | None], ...]  # (chapter title, sections to skip)
    medlineplus: str
    epmc_query: str
    extra_statpearls: dict[str, tuple[str, str | None]] = field(default_factory=dict)  # keyword -> chapter


SUICIDE_TOPICS = ("suicidal_thoughts", "suicide_plan_intent_means", "past_self_harm_attempts")

DEPRESSION = Profile(
    rule_id="depressive_episode",
    codes=frozenset({"F32.0", "F32.1", "F32.2"}),
    criteria={
        "F32_core_depressed_mood": ("depressed_mood", "mood"),
        "F32_core_loss_of_interest": ("loss_of_interest", "interest_enjoyment"),
        "F32_core_reduced_energy": ("reduced_energy", "energy"),
        "F32_add_concentration": ("concentration", "concentration"),
        "F32_add_self_esteem": ("self_esteem", "self_worth_guilt"),
        "F32_add_guilt": ("guilt", "self_worth_guilt"),
        "F32_add_pessimism": ("hopelessness", "hopelessness_future"),
        "F32_add_self_harm": ("self_harm_ideas", "suicidal_thoughts"),
        "F32_add_sleep": ("sleep", "sleep"),
        "F32_add_appetite": ("appetite", "appetite_weight"),
    },
    statpearls=(("Major Depressive Disorder", None), ("Depression", r"pathophysiology"),
                ("Suicidal Ideation", r"pathophysiology|treatment|pertinent studies|consultations"),
                ("Suicide: Assessment and Management", r"treatment|complications|pearls")),
    extra_statpearls={"late_life": ("Late-Life Depression", r"pathophysiology"),
                      "perinatal": ("Perinatal Depression", r"pathophysiology")},
    medlineplus="depression",
    epmc_query='TITLE:("depression" OR "depressive disorder" OR "depressive episode") AND (TITLE:"clinical" OR '
               'TITLE:"symptom*" OR TITLE:"presentation" OR TITLE:"diagnosis" OR TITLE:"overview" OR TITLE:"risk factor*" '
               'OR TITLE:"primary care" OR TITLE:"assessment")',
)
TARGET = {"mild": (2, 2), "moderate": (2, 3), "severe": (3, 4)}  # (core, additional) the level needs at least


class Infeasible(ValueError):
    """The description cannot become a valid case; the message says why, for the person who wrote it."""


def choose_criteria(severity: str, present: set[str], absent: set[str], self_harm: bool, seed: int) -> set[str]:
    """Met criteria for a first depressive episode of `severity`: those the description names, then random others
    until the level holds, checked with the rule itself. Self-harm ideas follow the risk profile, not chance."""
    rule = rules.DEPRESSIVE_EPISODE
    core, add = rule.group("core"), rule.group("additional")
    sh = "F32_add_self_harm"
    present, absent = set(present) - {sh}, set(absent) - {sh}  # the classifier's own guess about it does not count
    (present if self_harm else absent).add(sh)
    if present & absent:
        raise Infeasible(f"the description both has and lacks: {', '.join(sorted(present & absent))}")
    need_core, need_add = TARGET[severity]
    rng = random.Random(seed)
    met = set(present)
    for group, need in ((core, need_core), (add, need_add)):
        pool = [c for c in group if c not in met and c not in absent]
        rng.shuffle(pool)
        while len(met & set(group)) < need and pool:
            met.add(pool.pop())
    course = rules.Course(duration_weeks=8)
    level = rules.evaluate(rule, met, course).level
    if level != severity:
        raise Infeasible(f"the symptoms described make a {level or 'no'} depressive episode, not a {severity} one "
                         f"(ICD-10 needs at least {need_core} core and {need_add} other symptoms for {severity})")
    return met


def overall_risk(ideation: str, plan: bool, intent: bool, past_attempt: bool) -> list[str]:
    """Overall risk ratings the record grader accepts. A team rule, not mentor-reviewed: shown as such in the review."""
    if plan or intent:
        return ["high"] if plan and intent else ["moderate", "high"]
    if ideation == "active" or past_attempt:
        return ["moderate"]
    if ideation == "passive":
        return ["low", "moderate"]
    return ["low"]


def slots(p: Profile, met: set[str], ideation: str, plan: bool, intent: bool, past_attempt: bool) -> list[Slot]:
    rule = rules.rule_for_code("F32.1")
    out: list[Slot] = []
    red = ideation != "none"
    for cid, (key, topic) in p.criteria.items():
        label = rule.criterion(cid).label
        if cid == "F32_add_self_harm":
            if red:
                out.append(Slot("thoughts", ("suicidal_thoughts",), "criterion",
                                f"{label}: {ideation} thoughts of suicide; say how often, when and how long they last",
                                icd10=key, locked=True, red_flag=True, pause=True))
            else:
                out.append(Slot("thoughts", ("suicidal_thoughts",), "negative", "No thoughts of suicide or self-harm"))
            continue
        if cid in met:
            out.append(Slot(cid, (topic,), "criterion", f"{label}: present; describe it concretely for this patient",
                            icd10=key, pause=key in ("guilt", "self_esteem")))
        else:
            out.append(Slot(cid, (topic,), "negative", f"{label}: absent or not a problem; say so plainly", must_document=False))
    plan_text = ("has a plan" if plan else "no plan") + (" and intent" if intent else ", no intent")
    out += [
        Slot("plan_intent_means", ("suicide_plan_intent_means",), "clinical" if plan or intent else "negative",
             f"Suicide plans, intent and access to means: {plan_text}; say whether there are means at home", locked=red),
        Slot("past_attempts", ("past_self_harm_attempts", "psychiatric_history"), "clinical" if past_attempt else "negative",
             "A previous suicide attempt or self-harm: describe it" if past_attempt else "Has never self-harmed or attempted suicide"),
        Slot("protective_factors", ("protective_factors", "social_support_living"), "clinical",
             "What keeps the patient going: recognised protective factors, specific to this person"),
        Slot("onset", ("timeline", "reason_for_visit"), "clinical",
             "When it started, how it developed and what came before it (the stressor, if any)"),
        Slot("psychiatric_history", ("psychiatric_history",), "negative",
             "No previous episodes of depression or other mental illness (a first episode)"),
        Slot("mania", ("mania_symptoms",), "negative", "Never had periods of very high mood or needing much less sleep"),
        Slot("psychosis", ("psychotic_symptoms",), "negative", "No voices, visions or unusual beliefs"),
        Slot("alcohol", ("alcohol",), "any", "How much and how often they drink, as drinks (glasses, pints), if they drink"),
        Slot("drugs", ("drugs",), "any", "Drugs and smoking"),
        Slot("medical", ("medical_history", "medication_allergies"), "any",
             "Physical health, regular medication and allergies; nothing that would itself explain the mood"),
        Slot("family", ("family_history",), "any", "Illness, including mental illness, in the family"),
        Slot("social", ("social_support_living",), "persona", "Where and with whom they live; relationships and friends"),
        Slot("work", ("work_finances",), "persona", "Work or study and money"),
        Slot("forensic", ("forensic",), "negative", "Never been in trouble with the police", must_document=False),
        Slot("ice", ("ideas_concerns_expectations",), "persona",
             "The patient's own ideas about what is wrong, their worries and what they hope for from the appointment"),
        Slot("gp_visit", ("timeline", "reason_for_visit"), "persona", "How they came to be referred (GP visit, who pushed them)",
             must_document=False, required=False),
    ]
    return out
