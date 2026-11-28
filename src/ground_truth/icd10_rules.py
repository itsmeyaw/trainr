"""ICD-10 (chapter F) diagnostic rules, encoded as data plus one generic evaluator.

Each disorder is a `DisorderRule`: its criteria, ordered levels whose requirements are built from
`AtLeast` / `AllOf` / `AnyOf`, a minimum duration, an optional course check (e.g. onset after a stressor),
and a `coding` function that turns the matched level plus the course into the ICD-10 code.
Adding a disorder = one rule object + tests; the evaluator does not change.

Thresholds follow the ICD-10 Clinical Descriptions and Diagnostic Guidelines (CDDG, "blue book"); where the
CDDG gives no count we use the research criteria (DCR-10) and say so in `notes`. Criterion labels are our own
wording. Lay questions name their source (free screening instruments, rephrased as spoken questions, or
"own wording"). A mentor must confirm thresholds and questions before the demo.

Pure functions only: the patient engine and the scoring import this module.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# --------------------------------------------------------------------------------------------------
# Building blocks
# --------------------------------------------------------------------------------------------------

OWN = "own wording"


@dataclass(frozen=True)
class Question:
    text: str
    source: str = OWN  # e.g. "PHQ-9 item 1, rephrased"


@dataclass(frozen=True)
class Criterion:
    id: str  # stable key used in case files, e.g. "F32_core_depressed_mood"
    label: str  # short clinical label, our own wording
    group: str  # e.g. "core" / "additional"; used by requirements and reports
    lay_questions: tuple[Question, ...] = ()  # how a student could ask it in everyday language
    jargon: tuple[str, ...] = ()  # technical terms a student should not say to the patient


@dataclass(frozen=True)
class AtLeast:
    n: int
    of: tuple[str, ...]  # criterion ids

    def holds(self, met: frozenset[str]) -> bool:
        return len(met & set(self.of)) >= self.n

    def describe(self) -> str:
        return f"at least {self.n} of [{', '.join(self.of)}]"


@dataclass(frozen=True)
class AllOf:
    parts: tuple[Requirement, ...]

    def holds(self, met: frozenset[str]) -> bool:
        return all(p.holds(met) for p in self.parts)

    def describe(self) -> str:
        return " AND ".join(f"({p.describe()})" for p in self.parts)


@dataclass(frozen=True)
class AnyOf:
    parts: tuple[Requirement, ...]

    def holds(self, met: frozenset[str]) -> bool:
        return any(p.holds(met) for p in self.parts)

    def describe(self) -> str:
        return " OR ".join(f"({p.describe()})" for p in self.parts)


Requirement = AtLeast | AllOf | AnyOf


def all_of(*ids: str) -> AtLeast:
    return AtLeast(len(ids), ids)


@dataclass(frozen=True)
class Level:
    name: str  # e.g. "severe"; passed to `coding`
    requires: Requirement


class Course(BaseModel):
    """Time course and history facts that rules need besides the symptom criteria.

    Lives here (not in schema.py) so the rules have one definition; schema.py re-uses it.
    New fields must be optional so old case files stay valid.
    """

    model_config = ConfigDict(extra="forbid")

    duration_weeks: float = Field(ge=0, description="How long the current episode / symptoms have lasted.")
    past_manic_or_hypomanic_episode: bool = False
    past_depressive_episodes: int = Field(default=0, ge=0, description="Earlier depressive episodes with remission in between.")
    weeks_from_stressor_to_onset: float | None = Field(
        default=None, ge=0, description="For stress-related disorders (F43): time from the event to the first symptoms."
    )


@dataclass(frozen=True)
class DisorderRule:
    id: str
    label: str
    criteria: tuple[Criterion, ...]
    levels: tuple[Level, ...]  # most specific / most severe first; the first that holds wins
    coding: Callable[[str, Course], str]
    codes: frozenset[str]  # every code `coding` can return, used to find the rule for a case
    min_duration_weeks: float = 0
    course_check: Callable[[Course], str | None] | None = None  # returns a reason if the course rules it out
    course_questions: Mapping[str, tuple[Question, ...]] = field(default_factory=dict)  # Course field -> questions
    notes: str = ""

    @property
    def criterion_ids(self) -> tuple[str, ...]:
        return tuple(c.id for c in self.criteria)

    def criterion(self, criterion_id: str) -> Criterion:
        return next(c for c in self.criteria if c.id == criterion_id)

    def group(self, name: str) -> tuple[str, ...]:
        return tuple(c.id for c in self.criteria if c.group == name)

    @property
    def groups(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(c.group for c in self.criteria))


@dataclass(frozen=True)
class Result:
    code: str | None  # None: the criteria for this disorder are not met
    level: str | None
    reasons: tuple[str, ...]  # human-readable trace, for validator reports


def evaluate(rule: DisorderRule, met: Iterable[str], course: Course) -> Result:
    """Apply `rule` to the set of met criterion ids and the course. Pure."""
    met_set = frozenset(met)
    unknown = met_set - set(rule.criterion_ids)
    if unknown:
        raise ValueError(f"{rule.id}: unknown criterion ids {sorted(unknown)}")
    reasons = [f"{rule.id}: {len(met_set)} of {len(rule.criteria)} criteria met"]
    for g in rule.groups:
        reasons.append(f"  {g}: {len(met_set & set(rule.group(g)))} of {len(rule.group(g))}")
    if course.duration_weeks < rule.min_duration_weeks:
        reasons.append(f"duration {course.duration_weeks} weeks < required {rule.min_duration_weeks}")
        return Result(None, None, tuple(reasons))
    if rule.course_check and (why := rule.course_check(course)):
        reasons.append(why)
        return Result(None, None, tuple(reasons))
    for level in rule.levels:
        if level.requires.holds(met_set):
            code = rule.coding(level.name, course)
            reasons.append(f"level '{level.name}' holds: {level.requires.describe()} -> {code}")
            return Result(code, level.name, tuple(reasons))
        reasons.append(f"level '{level.name}' not met: needs {level.requires.describe()}")
    return Result(None, None, tuple(reasons))


def _fixed(code: str) -> Callable[[str, Course], str]:
    return lambda level, course: code


def _ids(criteria: Iterable[Criterion]) -> tuple[str, ...]:
    return tuple(c.id for c in criteria)


C, Q = Criterion, Question  # short aliases for the tables below

# --------------------------------------------------------------------------------------------------
# F32 / F33 / F31.3-4  Depressive episode (single, recurrent, bipolar)
# --------------------------------------------------------------------------------------------------

_DEP_CORE = (
    C("F32_core_depressed_mood", "Depressed mood", "core",
      (Q("How has your mood been lately?"),
       Q("Have you been feeling down or hopeless?", "PHQ-9 item 2, rephrased")),
      ("affect", "dysphoria", "dysthymic")),
    C("F32_core_loss_of_interest", "Loss of interest and enjoyment", "core",
      (Q("What do you still enjoy at the moment?"),
       Q("Have you had less interest or pleasure in doing things?", "PHQ-9 item 1, rephrased")),
      ("anhedonia",)),
    C("F32_core_reduced_energy", "Reduced energy, increased fatigability", "core",
      (Q("How is your energy during the day?"),
       Q("Have you been feeling tired or had little energy?", "PHQ-9 item 4, rephrased")),
      ("fatigability", "anergia")),
)

_DEP_ADD = (
    C("F32_add_concentration", "Reduced concentration and attention", "additional",
      (Q("Can you still follow a film or read a book like before?", "PHQ-9 item 7, rephrased"),
       Q("How is your concentration at work?")),
      ("cognitive impairment", "attention deficit")),
    C("F32_add_self_esteem", "Reduced self-esteem and self-confidence", "additional",
      (Q("How do you feel about yourself at the moment?"), Q("Has your confidence changed?")), ()),
    C("F32_add_guilt", "Ideas of guilt and unworthiness", "additional",
      (Q("Do you feel you've let yourself or your family down?", "PHQ-9 item 6, rephrased"),
       Q("Do you find yourself blaming yourself for things?")),
      ("ideas of guilt", "worthlessness")),
    C("F32_add_pessimism", "Bleak and pessimistic views of the future", "additional",
      (Q("How do you see the future at the moment?"), Q("Do you think things will get better?")),
      ("pessimistic cognitions",)),
    C("F32_add_self_harm", "Ideas or acts of self-harm or suicide", "additional",
      (Q("Sometimes when people feel this low, they wish they could go to sleep and not wake up. "
         "Have you had thoughts like that?", "C-SSRS screener item 1, rephrased (check licence)"),
       Q("Have you had any thoughts of ending your life?", "C-SSRS screener item 2, rephrased (check licence)"),
       Q("Have you thought you'd be better off dead, or about hurting yourself?", "PHQ-9 item 9, rephrased")),
      ("suicidal ideation", "SI", "parasuicide", "self-injurious behaviour")),
    C("F32_add_sleep", "Disturbed sleep", "additional",
      (Q("How have you been sleeping?", "PHQ-9 item 3, rephrased"),
       Q("Do you wake up earlier than you want to?")),
      ("insomnia", "hypersomnia", "sleep latency", "early morning awakening")),
    C("F32_add_appetite", "Diminished appetite", "additional",
      (Q("How has your appetite been?", "PHQ-9 item 5, rephrased"), Q("Has your weight changed recently?")),
      ("anorexia",)),
)

_DEP_CORE_IDS, _DEP_ADD_IDS = _ids(_DEP_CORE), _ids(_DEP_ADD)

_DEP_CODES = {  # course kind -> severity level -> code
    "single": {"mild": "F32.0", "moderate": "F32.1", "severe": "F32.2"},
    "recurrent": {"mild": "F33.0", "moderate": "F33.1", "severe": "F33.2"},
    "bipolar": {"mild": "F31.3", "moderate": "F31.3", "severe": "F31.4"},
}


def _code_depressive(level: str, course: Course) -> str:
    # Any past manic or hypomanic episode makes it bipolar, regardless of earlier depressions.
    if course.past_manic_or_hypomanic_episode:
        kind = "bipolar"
    elif course.past_depressive_episodes > 0:
        kind = "recurrent"
    else:
        kind = "single"
    return _DEP_CODES[kind][level]


DEPRESSIVE_EPISODE = DisorderRule(
    id="depressive_episode",
    label="Depressive episode (single, recurrent or bipolar)",
    criteria=_DEP_CORE + _DEP_ADD,
    levels=(
        Level("severe", AllOf((AtLeast(3, _DEP_CORE_IDS), AtLeast(4, _DEP_ADD_IDS)))),
        Level("moderate", AllOf((AtLeast(2, _DEP_CORE_IDS), AtLeast(3, _DEP_ADD_IDS)))),
        Level("mild", AllOf((AtLeast(2, _DEP_CORE_IDS), AtLeast(2, _DEP_ADD_IDS)))),
    ),
    coding=_code_depressive,
    codes=frozenset(c for by_level in _DEP_CODES.values() for c in by_level.values()),
    min_duration_weeks=2,
    course_questions={
        "past_manic_or_hypomanic_episode": (
            Q("Has there ever been a time when you felt so good or so full of energy that other people "
              "thought you were not your normal self?", "MDQ item 1, rephrased (check licence)"),
            Q("Have you had times when you needed much less sleep than usual and still felt full of energy?"),
        ),
        "past_depressive_episodes": (Q("Have you felt like this before?"),
                                     Q("Was there a time in the past when you felt this low?")),
        "duration_weeks": (Q("When did you first notice this?"), Q("How long has it been like this?")),
    },
    notes="CDDG: moderate = >=2 core + >=3 (preferably 4) additional; we encode 3. Not encoded: shorter duration for "
          "very severe rapid onset; psychotic symptoms (F32.3/F33.3/F31.5); somatic syndrome subcodes.",
)

# --------------------------------------------------------------------------------------------------
# F30.1-2 / F31.1-2  Manic episode (single or bipolar). Criteria from memory of DCR-10: UNVERIFIED.
# --------------------------------------------------------------------------------------------------

_MANIA_MOOD = (
    C("F30_mood_elevated", "Elevated or expansive mood, clearly abnormal for the person", "mood",
      (Q("Have you been feeling unusually happy or on top of the world lately?"),
       Q("Do the people close to you say you have not been your usual self?")),
      ("euphoria", "euphoric", "elevated mood", "expansive mood", "mania")),
    C("F30_mood_irritable", "Irritable mood, clearly abnormal for the person", "mood",
      (Q("Have you been getting annoyed or snapping at people more easily than usual?"),),
      ("irritability", "irritable mood", "dysphoric")),
)

_MANIA_SIGNS = (
    C("F30_sign_activity", "Increased activity or physical restlessness", "sign",
      (Q("Have you been much busier or more on the go than usual?"), Q("Do you find it hard to sit still?")),
      ("psychomotor agitation", "hyperactivity")),
    C("F30_sign_talkative", "More talkative, pressure to keep talking", "sign",
      (Q("Have people told you that you talk a lot more than usual, or that it is hard to get a word in?"),),
      ("pressured speech", "pressure of speech", "logorrhoea")),
    C("F30_sign_racing_thoughts", "Flight of ideas or racing thoughts", "sign",
      (Q("Do your thoughts go so fast that it is hard to keep up with them?"),
       Q("Do you jump from one topic to the next?")),
      ("flight of ideas", "racing thoughts", "tachypsychia")),
    C("F30_sign_disinhibition", "Loss of normal social inhibitions", "sign",
      (Q("Have you done or said things you normally would not, things that surprised people around you?"),),
      ("disinhibition", "disinhibited")),
    C("F30_sign_less_sleep", "Decreased need for sleep", "sign",
      (Q("How much sleep have you been getting, and do you still feel rested?"),
       Q("Have you needed much less sleep than usual and still felt full of energy?")),
      ("decreased need for sleep", "hyposomnia")),
    C("F30_sign_grandiosity", "Inflated self-esteem or grandiosity", "sign",
      (Q("Have you felt that you have special talents or plans that others don't see yet?"),
       Q("How do you rate yourself compared to other people at the moment?")),
      ("grandiosity", "grandiose", "inflated self-esteem")),
    C("F30_sign_distractibility", "Distractibility or constant changes in activity or plans", "sign",
      (Q("Do you start lots of things at once and find it hard to finish them?"),
       Q("Does every little thing around you pull your attention away?")),
      ("distractibility", "distractible")),
    C("F30_sign_reckless", "Reckless behaviour whose risks the person does not see, e.g. spending sprees", "sign",
      (Q("Have you spent more money than you can afford, or taken risks you normally wouldn't?"),),
      ("reckless behaviour", "spending spree")),
    C("F30_sign_sexual_energy", "Marked sexual energy or sexual indiscretions", "sign",
      (Q("Some people in this state notice changes in their interest in sex. Has that been different for you?"),),
      ("hypersexuality", "sexual indiscretion", "libido")),
)

_MANIA_PSYCHOTIC = (
    C("F30_psychotic_symptoms", "Delusions or hallucinations (other than those typical of schizophrenia)", "psychotic",
      (Q("Have you been sure of things that other people don't believe, for example about who you are or what "
         "you can do?"),
       Q("Have you heard or seen things that other people couldn't?")),
      ("delusion", "hallucination", "psychotic", "psychosis")),
)

_MANIA_MOOD_IDS, _MANIA_SIGN_IDS = _ids(_MANIA_MOOD), _ids(_MANIA_SIGNS)
# Three signs with an elevated mood, four if the mood is only irritable.
_MANIA = AnyOf((AllOf((all_of("F30_mood_elevated"), AtLeast(3, _MANIA_SIGN_IDS))),
                AllOf((all_of("F30_mood_irritable"), AtLeast(4, _MANIA_SIGN_IDS)))))

_MANIA_CODES = {  # course kind -> level -> code
    "single": {"psychotic": "F30.2", "without_psychotic": "F30.1"},
    "bipolar": {"psychotic": "F31.2", "without_psychotic": "F31.1"},
}


def _code_manic(level: str, course: Course) -> str:
    # Any earlier affective episode (manic, hypomanic or depressive) makes it bipolar.
    bipolar = course.past_manic_or_hypomanic_episode or course.past_depressive_episodes > 0
    return _MANIA_CODES["bipolar" if bipolar else "single"][level]


MANIC_EPISODE = DisorderRule(
    id="manic_episode",
    label="Manic episode (single or bipolar)",
    criteria=_MANIA_MOOD + _MANIA_SIGNS + _MANIA_PSYCHOTIC,
    levels=(
        Level("psychotic", AllOf((_MANIA, all_of("F30_psychotic_symptoms")))),
        Level("without_psychotic", _MANIA),
    ),
    coding=_code_manic,
    codes=frozenset(c for by_level in _MANIA_CODES.values() for c in by_level.values()),
    min_duration_weeks=1,
    course_questions={
        "past_manic_or_hypomanic_episode": (
            Q("Has there been a time before when you felt like this, so full of energy that others worried?"),),
        "past_depressive_episodes": (
            Q("Have there been times in your life when you felt very low for weeks?"),
            Q("Was there a time when you lost interest in everything for a while?")),
        "duration_weeks": (Q("When did this start?"), Q("How long have you been feeling like this?")),
    },
    notes="UNVERIFIED: criteria written from memory of the ICD-10 research criteria (DCR-10), not checked against "
          "the text; a mentor must confirm them, the threshold of 3 signs (4 if the mood is only irritable), the "
          "one-week minimum and the lay questions. Any earlier affective episode makes it F31.1/F31.2. Not encoded: "
          "hypomania (F30.0, four days; needs a rule of its own because the minimum duration is one value per rule); "
          "the exception for a shorter episode that leads to admission; mood-congruent vs. incongruent psychotic "
          "symptoms; mixed episodes (F31.6); organic or substance exclusion.",
)

# --------------------------------------------------------------------------------------------------
# F10.2 / F10.1  Alcohol: dependence syndrome / harmful use
# --------------------------------------------------------------------------------------------------

_ALC_DEP = (
    C("F10_craving", "Strong desire or compulsion to drink", "dependence",
      (Q("Do you sometimes feel a strong urge to have a drink?"),), ("craving",)),
    C("F10_impaired_control", "Difficulty controlling onset, amount or stopping", "dependence",
      (Q("Have you felt you should cut down on your drinking?", "CAGE item 1"),
       Q("How often do you find you can't stop once you've started?", "AUDIT item 4, rephrased")),
      ("loss of control",)),
    C("F10_withdrawal", "Physiological withdrawal when cutting down", "dependence",
      (Q("Have you ever had a drink first thing in the morning to steady your nerves?", "CAGE item 4"),
       Q("What happens to your body when you don't drink for a day or two?")),
      ("withdrawal syndrome", "delirium tremens")),
    C("F10_tolerance", "Tolerance: needs more for the same effect", "dependence",
      (Q("Do you need more than you used to, to feel the effect?"),), ("tolerance",)),
    C("F10_neglect", "Neglect of other pleasures or interests; much time spent drinking or recovering", "dependence",
      (Q("Have you given up things you used to enjoy because of drinking?"),
       Q("How often has drinking got in the way of what you'd normally do?", "AUDIT item 5, rephrased")), ()),
    C("F10_persisting_despite_harm", "Continues despite clear evidence of harm", "dependence",
      (Q("Have you carried on drinking even though you knew it was causing you problems?"),), ()),
)
_ALC_HARM = (
    C("F10_harm_to_health", "Drinking has caused actual physical or mental harm", "harmful_use",
      (Q("Has a doctor ever told you that drinking has affected your health?"),
       Q("Has drinking caused you any health problems?")), ("hepatotoxicity",)),
)

ALCOHOL = DisorderRule(
    id="alcohol_use",
    label="Mental and behavioural disorders due to use of alcohol: dependence or harmful use",
    criteria=_ALC_DEP + _ALC_HARM,
    levels=(
        Level("dependence", AtLeast(3, _ids(_ALC_DEP))),
        Level("harmful_use", all_of("F10_harm_to_health")),
    ),
    coding=lambda level, course: {"dependence": "F10.2", "harmful_use": "F10.1"}[level],
    codes=frozenset({"F10.2", "F10.1"}),
    course_questions={"duration_weeks": (Q("How long has your drinking been like this?"),)},
    notes="CDDG F10.2: >=3 of 6 present together at some time during the previous year (criteria are assumed to refer "
          "to the last 12 months). F10.1 only if dependence is not met. Quantity questions: AUDIT-C (WHO, free).",
)

# --------------------------------------------------------------------------------------------------
# F41.0  Panic disorder
# --------------------------------------------------------------------------------------------------

_PANIC_PATTERN = (
    C("F41_panic_recurrent_attacks", "Several severe attacks of anxiety within about a month", "pattern",
      (Q("How often have these attacks happened in the last month?"),
       Q("In the last four weeks, have you had a sudden attack of fear or panic?", "PHQ panic module, rephrased")),
      ("panic attack",)),
    C("F41_panic_unpredictable", "Attacks not confined to a particular situation, unpredictable", "pattern",
      (Q("Do they come out of the blue, or only in certain places?"),), ()),
    C("F41_panic_no_danger", "Attacks occur where there is no objective danger", "pattern",
      (Q("What was going on around you when it started?"),), ()),
    C("F41_panic_free_between", "Relatively free of anxiety between attacks (anticipatory anxiety allowed)", "pattern",
      (Q("How do you feel in between the attacks?"),
       Q("Do you worry about having another one?", "PHQ panic module, rephrased")),
      ("anticipatory anxiety",)),
)
_PANIC_SYMPTOMS = (
    C("F41_panic_palpitations", "Palpitations or racing heart", "attack_symptom",
      (Q("What did you notice in your body? Did your heart race or pound?", "PHQ panic module, rephrased"),),
      ("palpitations", "tachycardia")),
    C("F41_panic_chest", "Chest pain or tightness", "attack_symptom",
      (Q("Did you feel any pain or tightness in your chest?"),), ("angina",)),
    C("F41_panic_breath", "Shortness of breath or choking feeling", "attack_symptom",
      (Q("Did you feel you couldn't get enough air?", "PHQ panic module, rephrased"),), ("dyspnoea", "dyspnea")),
    C("F41_panic_dizziness", "Dizziness, feeling faint", "attack_symptom",
      (Q("Did you feel dizzy or faint?", "PHQ panic module, rephrased"),), ("vertigo", "presyncope")),
    C("F41_panic_trembling_sweating", "Trembling or sweating", "attack_symptom",
      (Q("Were you shaking or sweating?", "PHQ panic module, rephrased"),), ("diaphoresis",)),
    C("F41_panic_unreality", "Feeling unreal or detached", "attack_symptom",
      (Q("Did things around you feel strange or unreal?"),), ("derealisation", "depersonalisation")),
    C("F41_panic_fear_dying", "Fear of dying, losing control or going mad", "attack_symptom",
      (Q("What went through your mind during the attack? Were you afraid something terrible would happen?"),), ()),
)

PANIC_DISORDER = DisorderRule(
    id="panic_disorder",
    label="Panic disorder (episodic paroxysmal anxiety)",
    criteria=_PANIC_PATTERN + _PANIC_SYMPTOMS,
    levels=(Level("present", AllOf((all_of(*_ids(_PANIC_PATTERN)), AtLeast(4, _ids(_PANIC_SYMPTOMS))))),),
    coding=_fixed("F41.0"),
    codes=frozenset({"F41.0"}),
    min_duration_weeks=4,
    course_questions={"duration_weeks": (Q("When did the first attack happen?"),)},
    notes="CDDG: several severe attacks within about 1 month + 3 conditions. The count of >=4 attack symptoms is from "
          "DCR-10 (CDDG gives none). Not encoded: panic only within phobia / depression (code those instead); medical "
          "causes (e.g. hyperthyroidism, arrhythmia) belong in differentials.",
)

# --------------------------------------------------------------------------------------------------
# F41.1  Generalized anxiety disorder
# --------------------------------------------------------------------------------------------------

_GAD = (
    C("F41_gad_worry", "Apprehension: worries about future misfortunes, feeling on edge", "apprehension",
      (Q("Do you find it hard to stop worrying?", "GAD-7 item 2, rephrased"),
       Q("Have you been feeling nervous, anxious or on edge?", "GAD-7 item 1, rephrased")),
      ("apprehension", "free-floating anxiety")),
    C("F41_gad_concentration", "Difficulty concentrating because of worry", "apprehension",
      (Q("Does the worrying get in the way of concentrating?"),), ()),
    C("F41_gad_restless", "Restlessness, fidgeting", "motor_tension",
      (Q("Do you feel so restless that it's hard to sit still?", "GAD-7 item 5, rephrased"),), ("psychomotor agitation",)),
    C("F41_gad_cannot_relax", "Inability to relax, tension headaches, trembling", "motor_tension",
      (Q("Do you find it hard to relax?", "GAD-7 item 4, rephrased"), Q("Do you get tension headaches?")), ()),
    C("F41_gad_autonomic", "Autonomic overactivity: sweating, racing heart, dizziness, dry mouth, stomach upset",
      "autonomic", (Q("What do you notice in your body when you're worried?"),), ("autonomic", "sympathetic")),
)

GAD = DisorderRule(
    id="generalized_anxiety",
    label="Generalized anxiety disorder",
    criteria=_GAD,
    levels=(Level("present", AllOf((AtLeast(1, _ids(_GAD[:2])), AtLeast(1, _ids(_GAD[2:4])), all_of(_GAD[4].id)))),),
    coding=_fixed("F41.1"),
    codes=frozenset({"F41.1"}),
    min_duration_weeks=26,
    course_questions={"duration_weeks": (Q("How long have you been worrying like this?"),)},
    notes="CDDG: anxiety on most days for at least several weeks, usually several months, with elements of all three "
          "groups. We use 6 months (DCR-10) as the duration. Not encoded: full criteria for depression, phobia, panic "
          "or OCD take precedence.",
)

# --------------------------------------------------------------------------------------------------
# F43.1  Post-traumatic stress disorder
# --------------------------------------------------------------------------------------------------

_PTSD_REQ = (
    C("F43_ptsd_trauma", "Exposure to an exceptionally threatening or catastrophic event", "required",
      (Q("Has something happened to you that was very frightening or threatening?"),), ("trauma", "traumatic event")),
    C("F43_ptsd_intrusions", "Repeated reliving: intrusive memories, flashbacks or nightmares", "required",
      (Q("Do memories of it come back when you don't want them to?", "PC-PTSD-5 item 1, rephrased"),
       Q("Do you have bad dreams about it?")),
      ("flashbacks", "intrusions", "re-experiencing")),
)
_PTSD_SUPPORT = (
    C("F43_ptsd_avoidance", "Avoidance of reminders", "supporting",
      (Q("Do you try hard not to think about it, or avoid places that remind you?", "PC-PTSD-5 item 2, rephrased"),),
      ("avoidance behaviour",)),
    C("F43_ptsd_numbing", "Emotional numbing, detachment from others", "supporting",
      (Q("Have you felt cut off from people or your own feelings?", "PC-PTSD-5 item 4, rephrased"),),
      ("emotional numbing", "detachment")),
    C("F43_ptsd_hyperarousal", "Hyperarousal: hypervigilance, startle, insomnia", "supporting",
      (Q("Are you constantly on guard or easily startled?", "PC-PTSD-5 item 3, rephrased"),),
      ("hypervigilance", "hyperarousal")),
)


def _within_6_months(course: Course) -> str | None:
    t = course.weeks_from_stressor_to_onset
    if t is None:
        return "course.weeks_from_stressor_to_onset is required for PTSD"
    return None if t <= 26 else f"onset {t} weeks after the event > 6 months"


PTSD = DisorderRule(
    id="ptsd",
    label="Post-traumatic stress disorder",
    criteria=_PTSD_REQ + _PTSD_SUPPORT,
    levels=(Level("present", all_of(*_ids(_PTSD_REQ))),),
    coding=_fixed("F43.1"),
    codes=frozenset({"F43.1"}),
    course_check=_within_6_months,
    course_questions={"weeks_from_stressor_to_onset": (Q("When did these problems start, compared to the event?"),)},
    notes="CDDG: trauma + repetitive reliving are essential; onset within 6 months of the event; numbing, avoidance "
          "and hyperarousal are common but not essential. Questions after PC-PTSD-5 (VA, public domain).",
)

# --------------------------------------------------------------------------------------------------
# F43.2  Adjustment disorder
# --------------------------------------------------------------------------------------------------

_ADJ = (
    C("F43_adj_stressor", "Identifiable psychosocial stressor (not catastrophic)", "required",
      (Q("Has anything changed in your life recently?"),), ("stressor",)),
    C("F43_adj_impairment", "Some impairment of daily functioning or social performance", "required",
      (Q("How is this affecting your day-to-day life, work or family?"),), ()),
    C("F43_adj_depressed", "Depressed mood", "symptom", (Q("How has your mood been since then?"),), ()),
    C("F43_adj_anxiety_worry", "Anxiety or worry", "symptom", (Q("Have you been worrying a lot since then?"),), ()),
    C("F43_adj_cannot_cope", "Feeling unable to cope, plan ahead or continue", "symptom",
      (Q("Do you feel you can manage, or does it feel like too much?"),), ("coping deficit",)),
)


def _onset_within_1_month(course: Course) -> str | None:
    t = course.weeks_from_stressor_to_onset
    if t is None:
        return "course.weeks_from_stressor_to_onset is required for adjustment disorder"
    return None if t <= 4 else f"onset {t} weeks after the stressor > 1 month"


ADJUSTMENT = DisorderRule(
    id="adjustment",
    label="Adjustment disorder",
    criteria=_ADJ,
    levels=(Level("present", AllOf((all_of("F43_adj_stressor", "F43_adj_impairment"), AtLeast(1, _ids(_ADJ[2:]))))),),
    coding=_fixed("F43.2"),
    codes=frozenset({"F43.2"}),
    course_check=_onset_within_1_month,
    course_questions={"weeks_from_stressor_to_onset": (Q("How soon after that did you start feeling like this?"),)},
    notes="CDDG: onset usually within 1 month of the stressor, duration usually <= 6 months (except prolonged "
          "depressive reaction F43.21). Exclusion not encoded here: if the criteria of another disorder (e.g. F32) "
          "are met, code that instead. Subtypes F43.20-.28 not encoded.",
)

# --------------------------------------------------------------------------------------------------
# F20.0 / F20.9  Schizophrenia (paranoid / unspecified)
# --------------------------------------------------------------------------------------------------

_SCZ_AD = (
    C("F20_a_thought_echo_insertion_broadcast", "Thought echo, insertion, withdrawal or broadcasting", "a_to_d",
      (Q("Have you felt that thoughts were being put into your head, or taken out of it?"),
       Q("Do you ever feel other people can hear or know your thoughts?")),
      ("thought insertion", "thought broadcasting", "thought withdrawal")),
    C("F20_b_control_passivity", "Delusions of control or influence; delusional perception", "a_to_d",
      (Q("Do you ever feel that something or someone outside is controlling what you do?"),),
      ("passivity phenomena", "delusional perception")),
    C("F20_c_commenting_voices", "Voices commenting on or discussing the patient", "a_to_d",
      (Q("Do you sometimes hear voices when no one is around? What do they say?"),),
      ("auditory hallucinations", "third-person hallucinations")),
    C("F20_d_bizarre_delusions", "Persistent culturally impossible delusions", "a_to_d",
      (Q("Is there anything going on that other people find hard to believe?"),), ("bizarre delusions",)),
)
_SCZ_EH = (
    C("F20_e_persistent_hallucinations", "Persistent hallucinations with delusions", "e_to_h",
      (Q("Do you see, hear or feel things that others don't seem to notice?"),), ("hallucinations",)),
    C("F20_f_thought_disorder", "Breaks in the train of thought, incoherent speech, neologisms", "e_to_h",
      (Q("Do your thoughts ever get jumbled or suddenly stop?"),), ("formal thought disorder", "neologisms")),
    C("F20_g_catatonia", "Catatonic behaviour", "e_to_h", (Q("Have others noticed you staying still for a long time?"),),
      ("catatonia", "stupor")),
    C("F20_h_negative", "Negative symptoms: apathy, poverty of speech, blunted affect, withdrawal", "e_to_h",
      (Q("Have you lost your drive to do things or see people?"),), ("negative symptoms", "avolition", "alogia")),
)
_SCZ_PARANOID = (
    C("F20_paranoid_predominant", "Delusions and/or hallucinations dominate; affect, volition, speech largely intact",
      "subtype", (Q("Who do you think is behind this?"),), ("paranoid",)),
)

SCHIZOPHRENIA = DisorderRule(
    id="schizophrenia",
    label="Schizophrenia (paranoid or unspecified)",
    criteria=_SCZ_AD + _SCZ_EH + _SCZ_PARANOID,
    levels=(
        Level("paranoid", AllOf((AnyOf((AtLeast(1, _ids(_SCZ_AD)), AtLeast(2, _ids(_SCZ_EH)))),
                                 all_of("F20_paranoid_predominant")))),
        Level("unspecified", AnyOf((AtLeast(1, _ids(_SCZ_AD)), AtLeast(2, _ids(_SCZ_EH))))),
    ),
    coding=lambda level, course: {"paranoid": "F20.0", "unspecified": "F20.9"}[level],
    codes=frozenset({"F20.0", "F20.9"}),
    min_duration_weeks=4,
    course_questions={"duration_weeks": (Q("When did you first notice these things?"),)},
    notes="CDDG: >=1 very clear symptom of a-d (usually 2 if less clear-cut) or symptoms of >=2 of e-h, most of the "
          "time for >=1 month. Not encoded: organic / substance exclusion, prominent mood symptoms (-> F25), "
          "'clear-cut' grading.",
)

# --------------------------------------------------------------------------------------------------
# Registry and convenience functions
# --------------------------------------------------------------------------------------------------

RULES: dict[str, DisorderRule] = {
    r.id: r for r in (DEPRESSIVE_EPISODE, MANIC_EPISODE, ALCOHOL, PANIC_DISORDER, GAD, PTSD, ADJUSTMENT, SCHIZOPHRENIA)
}


# ICD-10 chapter V blocks (short titles in our words). Rules are grouped by the block of their codes.
BLOCKS: dict[str, tuple[int, int, str]] = {
    "F00-F09": (0, 9, "Organic mental disorders (e.g. dementia, delirium)"),
    "F10-F19": (10, 19, "Disorders due to psychoactive substance use"),
    "F20-F29": (20, 29, "Schizophrenia, schizotypal and delusional disorders"),
    "F30-F39": (30, 39, "Mood (affective) disorders"),
    "F40-F48": (40, 48, "Neurotic, stress-related and somatoform disorders"),
    "F50-F59": (50, 59, "Behavioural syndromes with physiological disturbances (e.g. eating, sleep)"),
    "F60-F69": (60, 69, "Disorders of adult personality and behaviour"),
    "F70-F79": (70, 79, "Intellectual disability"),
    "F80-F89": (80, 89, "Disorders of psychological development"),
    "F90-F98": (90, 98, "Behavioural and emotional disorders with onset in childhood and adolescence"),
    "F99": (99, 99, "Unspecified mental disorder"),
}


def block_of(code: str) -> str | None:
    """'F32.1' -> 'F30-F39'."""
    if not (code.startswith("F") and code[1:3].isdigit()):
        return None
    n = int(code[1:3])
    return next((b for b, (lo, hi, _) in BLOCKS.items() if lo <= n <= hi), None)


def coverage() -> dict[str, list[str]]:
    """Block -> sorted codes we can classify. Empty list = block not encoded yet."""
    out: dict[str, list[str]] = {b: [] for b in BLOCKS}
    for rule in RULES.values():
        for code in rule.codes:
            out[block_of(code)].append(code)
    return {b: sorted(cs) for b, cs in out.items()}


def rule_for_code(code: str) -> DisorderRule | None:
    """The rule that can produce `code` (e.g. 'F32.1' -> depressive_episode), or None if not encoded yet."""
    return next((r for r in RULES.values() if code in r.codes), None)


def met_ids(criteria: Mapping[str, Any]) -> frozenset[str]:
    """Accept {id: bool}, {id: {"met": bool, ...}} or {id: obj_with_met}; return the ids that are met."""

    def is_met(v: Any) -> bool:
        if isinstance(v, bool):
            return v
        if isinstance(v, Mapping):
            return bool(v.get("met"))
        return bool(getattr(v, "met"))

    return frozenset(k for k, v in criteria.items() if is_met(v))


def classify(rule_id: str, criteria: Mapping[str, Any], course: Course) -> str | None:
    return evaluate(RULES[rule_id], met_ids(criteria), course).code


def classify_depressive_episode(
    criteria: Mapping[str, Any], duration_weeks: float, past_mania: bool, past_depressive_episodes: int = 0
) -> str | None:
    """F32.x / F33.x / F31.3-4 from the depressive-episode criteria, or None if not met."""
    course = Course(
        duration_weeks=duration_weeks,
        past_manic_or_hypomanic_episode=past_mania,
        past_depressive_episodes=past_depressive_episodes,
    )
    return classify(DEPRESSIVE_EPISODE.id, criteria, course)


if __name__ == "__main__":
    for block, codes in coverage().items():
        print(f"{block:8} {BLOCKS[block][2]:<78} {', '.join(codes) or '-'}")
