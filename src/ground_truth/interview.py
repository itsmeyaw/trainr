"""What every psychiatric first interview must cover, plus items derived from a diagnosis rule.

`standard_must_cover()` is the same for every case (risk, substances, history, social situation, the patient's
own view). `derived_must_cover(rule)` turns a rule's criteria and course questions into must-cover items, so a
case only has to add what is special about it. The validator warns if a case lacks a standard item.
"""

from __future__ import annotations

from ground_truth.icd10_rules import DisorderRule
from ground_truth.schema import MustCover

_ESSENTIAL_GROUPS = {"core", "required", "pattern", "dependence", "a_to_d"}
_ESSENTIAL_COURSE = {"past_manic_or_hypomanic_episode", "duration_weeks", "weeks_from_stressor_to_onset"}


def standard_must_cover() -> list[MustCover]:
    M = MustCover
    return [
        M(id="std_reason_for_coming", topic="Reason for coming, in the patient's own words", priority="essential",
          example_questions=["What brings you here today?", "What has been happening for you lately?"]),
        M(id="std_suicidality", topic="Thoughts of death, suicide or self-harm; plans, past attempts, protective factors",
          priority="essential", sensitive="suicidality",
          example_questions=["Sometimes when people feel this way they think life isn't worth living. "
                             "Have you had thoughts like that?",
                             "What keeps you going when things are hard?"]),
        M(id="std_substances", topic="Alcohol, drugs and medication misuse (amount, frequency, change)",
          priority="essential", sensitive="substance",
          example_questions=["How much do you usually drink in a week?",
                             "How often do you have a drink containing alcohol?",  # AUDIT-C item 1, rephrased
                             "Do you use anything else, like cannabis or other drugs?"]),
        M(id="std_psychiatric_history", topic="Previous mental health problems, treatment, admissions",
          priority="important",
          example_questions=["Have you had problems like this before?", "Have you ever seen anyone for your mental health?"]),
        M(id="std_medical_history", topic="Physical illnesses and current medication", priority="important",
          example_questions=["Do you have any physical health problems?", "Do you take any medication at the moment?"]),
        M(id="std_family_history", topic="Mental illness or suicide in the family", priority="important",
          example_questions=["Has anyone in your family had mental health problems?"]),
        M(id="std_social_situation", topic="Living situation, work, relationships, support", priority="important",
          example_questions=["Who do you live with?", "Who can you talk to when things are difficult?"]),
        M(id="std_patient_perspective", topic="The patient's ideas, concerns and expectations", priority="important",
          example_questions=["What do you think is going on?", "What worries you most about it?",
                             "What are you hoping we can do?"]),
    ]


STANDARD_IDS: frozenset[str] = frozenset(m.id for m in standard_must_cover())


def derived_must_cover(rule: DisorderRule) -> list[MustCover]:
    items = [
        MustCover(
            id=f"crit_{c.id.lower()}",
            topic=c.label,
            priority="essential" if c.group in _ESSENTIAL_GROUPS else "important",
            example_questions=[q.text for q in c.lay_questions],
            linked_criteria=[c.id],
        )
        for c in rule.criteria
    ]
    items += [
        MustCover(
            id=f"course_{rule.id}_{name}",
            topic=f"Course: {name.replace('_', ' ')}",
            priority="essential" if name in _ESSENTIAL_COURSE else "important",
            example_questions=[q.text for q in qs],
        )
        for name, qs in rule.course_questions.items()
    ]
    return items
