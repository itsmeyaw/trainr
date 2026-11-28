"""Pydantic models for a ground-truth case file (scenarios/ground_truth/case_XXX.json).

This is the contract the patient engine and the scoring import. Structure only: cross-references
(evidence -> facts, diagnosis vs. rules, AMDP coverage) are checked in validate.py.

Export the JSON Schema with:  uv run python -m ground_truth.schema
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ground_truth.guidelines import Diagnostic, Management, Setting, SuicidalityLevel, Treatment
from ground_truth.amdp import Syndrome
from ground_truth.icd10_rules import Course

Section = Literal[
    "presenting_complaint",
    "history_of_present_illness",
    "psychiatric_history",
    "medical_history_medication",
    "substance_use",
    "family_history",
    "social_history",
    "risk",
]
SECTIONS: tuple[str, ...] = Section.__args__

Reveal = Literal["spontaneous", "when_asked", "when_trust"]
Severity = Literal["absent", "mild", "moderate", "severe"]
CueType = Literal["emotional", "risk", "concern"]  # same values the trainr scorer reads from case.yaml
Emotion = Literal["sadness", "crying", "silence", "shame", "anger", "anxiety", "irritability", "suspicion"]
Nurse = Literal["name", "understand", "respect", "support", "explore"]
Priority = Literal["essential", "important", "optional"]
SensitiveTopic = Literal["suicidality", "self_harm", "substance", "sexuality", "violence", "abuse"]

class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")  # typos in field names are errors, not silently ignored


class Patient(_Model):
    name: str
    age: int = Field(ge=16, le=100)
    gender: str
    occupation: str
    personality: str = Field(description="How the patient behaves in the interview.")
    speech_style: str = Field(description="Pace, volume, pauses; used by the voice / engine.")
    trust_builders: list[str] = Field(default_factory=list, description="Student behaviours that make the patient open up.")
    trust_breakers: list[str] = Field(default_factory=list, description="Student behaviours that make the patient close up.")


class Differential(_Model):
    code: str = Field(description="ICD-10 code, e.g. 'F31' or 'E03'.")
    label: str
    discriminating_questions: list[str] = Field(description="Lay-language questions that help rule it in or out.")
    ruled_out_by: list[str] = Field(default_factory=list, description="Fact ids whose answer rules it out.")


class Diagnosis(_Model):
    icd10: str = Field(pattern=r"^F\d{2}(\.\d{1,2})?$")
    label: str
    differentials: list[Differential] = Field(default_factory=list)


class CriterionStatus(_Model):
    met: bool
    evidence: list[str] = Field(default_factory=list, description="Fact ids that show the criterion.")


class Fact(_Model):
    section: Section
    text: str = Field(description="Ground truth in clinical third person, for engine and scoring.")
    patient_wording: str = Field(description="How the patient would say it, in everyday language, no jargon.")
    reveal: Reveal
    reveal_condition: str = Field(description="What the student has to ask or do for the patient to reveal it.")
    amdp: list[str] = Field(default_factory=list, description="AMDP item names this fact supports.")
    sensitive: SensitiveTopic | None = None


class Cue(_Model):
    id: str = Field(pattern=r"^C\d+$", description="C1, C2, ... like the trainr case.yaml cues.")
    type: CueType
    emotion: Emotion | None = None
    trigger: str = Field(description="When the patient raises it.")
    patient_line: str
    patient_behaviour: str | None = Field(default=None, description="Non-verbal part, e.g. 'starts crying, long silence'.")
    expected: list[str] = Field(min_length=1, description="What a good student does next.")
    nurse: list[Nurse] = Field(default_factory=list, description="NURSE elements a good response would use.")
    pitfalls: list[str] = Field(default_factory=list, description="Typical wrong reactions, e.g. premature advice.")
    linked_facts: list[str] = Field(default_factory=list)


class MustCover(_Model):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    topic: str
    priority: Priority
    sensitive: SensitiveTopic | None = None
    example_questions: list[str] = Field(min_length=1, description="Lay-language ways to ask it.")
    linked_facts: list[str] = Field(default_factory=list)
    linked_criteria: list[str] = Field(default_factory=list)


class Risk(_Model):
    suicidal_ideation: Literal["none", "passive", "active"]
    plan: bool
    means: bool
    past_attempts: bool = False
    self_harm: bool = False
    harm_to_others: bool = False
    protective_factors: list[str] = Field(default_factory=list)
    reveal_condition: str
    evidence: list[str] = Field(default_factory=list, description="Fact ids (section 'risk').")


class Explanation(_Model):
    """What the closing explanation should achieve (competency 7)."""

    key_points: list[str] = Field(min_length=1, description="What the patient needs to hear, in everyday language.")
    next_step: str
    patient_ideas: str = Field(description="What the patient thinks is going on (ICE: ideas).")
    patient_concerns: str = Field(description="What the patient is afraid of (ICE: concerns).")
    patient_expectations: str = Field(description="What the patient hopes for (ICE: expectations).")
    acceptance_signals: list[str] = Field(default_factory=list, description="What the patient says when they accept it.")
    rejection_triggers: list[str] = Field(default_factory=list, description="Explanations the patient would reject.")


class Case(_Model):
    id: str = Field(pattern=r"^case_\d{3}$")
    version: int = Field(ge=1)
    reviewed_by_mentor: bool = False
    title: str
    tags: list[str] = Field(default_factory=list, description="trainr rubric gating, e.g. mood, risk, psychosis, explanation.")
    setting: str
    referral_note: str
    time_budget_min: int = 15
    patient: Patient
    diagnosis: Diagnosis
    course: Course
    criteria: dict[str, CriterionStatus] = Field(description="Every criterion of the diagnosis' rule, met or not.")
    facts: dict[str, Fact]
    cues: list[Cue] = Field(default_factory=list)
    must_cover: list[MustCover] = Field(default_factory=list)
    risk: Risk
    explanation: Explanation
    amdp_findings: dict[str, Severity] = Field(default_factory=dict)
    management: Management | None = Field(default=None, description="Guideline-conform plan (guidelines.management_for).")
    leading_syndrome: Syndrome | None = Field(default=None, description="Leitsyndrom; default from amdp.SYNDROME_BY_RULE.")
    terms: list[str] = Field(default_factory=list, description="Domain words for the speech-recognition vocabulary.")


def load_case(path: str | Path) -> Case:
    return Case.model_validate_json(Path(path).read_text())


def json_schema() -> dict:
    return Case.model_json_schema()


# --------------------------------------------------------------------------------------------------
# Diagnosis form: what the student fills in after the interview (the patient never hears ICD codes)
# --------------------------------------------------------------------------------------------------


class FormRisk(_Model):
    """End of the findings report: danger to self/others (NVL 12-3, Tabelle 41)."""

    suicidality: SuicidalityLevel | Literal["not_assessed"]
    plan: bool | None = Field(default=None, description="None = not assessed.")
    credibly_distanced: bool | None = Field(default=None, description="'glaubhaft distanziert' from suicidal acts.")
    able_to_make_agreements: bool | None = Field(default=None, description="Absprachefähigkeit; None = not assessed.")
    protective_factors: list[str] = Field(default_factory=list)
    harm_to_others: bool | None = None
    safety_plan_agreed: bool = Field(default=False, description="Emergency / safety plan made with the patient (NVL 12-10).")


class FormPsychopathology(_Model):
    """Psychopathologischer Befund. Clinicians write it as prose in a fixed order (amdp.SECTIONS) and add
    patient quotes; sections without findings are summed up as 'no signs of ...'. The structured part below
    lets the form be checked; `text` is the prose as a doctor would write it."""

    sections_normal: list[str] = Field(default_factory=list, description="amdp.SECTIONS keys checked and unremarkable.")
    findings: dict[str, Severity] = Field(default_factory=dict, description="AMDP item -> severity (amdp.ITEMS).")
    quotes: list[str] = Field(default_factory=list, description="Patient quotes that illustrate key findings.")
    leading_syndrome: Syndrome | None = None
    insight: bool | None = Field(default=None, description="Krankheitseinsicht.")
    willing_for_treatment: bool | None = Field(default=None, description="Behandlungsbereitschaft.")
    text: str = ""


Certainty = Literal["G", "V", "A", "Z"]  # ICD-10-GM Diagnosesicherheit: gesichert, Verdacht, ausgeschlossen, Zustand nach


class FormDiagnosis(_Model):
    icd10: str = Field(pattern=r"^[A-Z]\d{2}(\.\d{1,2})?$")
    certainty: Certainty = "G"
    label: str = ""


class DiagnosisForm(_Model):
    """What the student fills in after the interview, laid out like a psychiatric admission note (Aufnahmebefund)
    plus the M3 report items of ÄApprO §30 (Prognose, Behandlungsplan, Epikrise). Criterion ids come from
    `icd10_rules`; the UI shows their labels (`form_check.form_options()`)."""

    # Anamnese (free text, in the usual order)
    referral_reason: str = Field(default="", description="Vorstellungsanlass / Zuweisung.")
    history_present: str = Field(default="", description="Aktuelle Anamnese.")
    psychiatric_history: str = ""
    somatic_history_medication: str = ""
    substance_history: str = Field(default="", description="Alcohol (amount, frequency), nicotine, drugs, medication misuse.")
    family_history: str = ""
    social_history: str = Field(default="", description="Living situation, work, relationships, biography.")
    # Psychopathologischer Befund (incl. danger to self/others at the end)
    psychopathology: FormPsychopathology = Field(default_factory=FormPsychopathology)
    risk: FormRisk
    # Psychometrie, e.g. {"PHQ-9": 14}
    psychometrics: dict[str, int] = Field(default_factory=dict)
    # Diagnosen (ICD-10-GM with certainty; the first G/V entry is the main diagnosis)
    diagnoses: list[FormDiagnosis] = Field(min_length=1)
    criteria_met: list[str] = Field(default_factory=list, description="Criteria the student found present.")
    criteria_absent: list[str] = Field(default_factory=list, description="Criteria the student checked and found absent.")
    course: Course | None = Field(default=None, description="What the student found out about duration and history.")
    # Beurteilung: syndrome -> diagnosis, why not the differentials
    differentials_excluded: list[str] = Field(default_factory=list, description="ICD codes ruled out, e.g. 'F31'.")
    assessment: str = Field(default="", description="Zusammenfassende Beurteilung, free text.")
    # Procedere / Behandlungsplan
    further_diagnostics: list[Diagnostic] = Field(default_factory=list)
    treatment: list[Treatment] = Field(default_factory=list)
    setting: Setting | None = None
    shared_decision: bool = Field(default=False, description="Options explained and decided together (NVL 3-4, 3-6).")
    next_step: str = ""
    # M3 report items (free text; not scored in code, for a mentor or an LLM check)
    prognosis: str = ""
    epicrisis: str = Field(default="", description="Short discharge-letter style summary (Arztbrief).")

    @property
    def main_diagnosis(self) -> FormDiagnosis:
        return next((d for d in self.diagnoses if d.certainty in {"G", "V"}), self.diagnoses[0])

    @property
    def icd10(self) -> str:
        return self.main_diagnosis.icd10


# --------------------------------------------------------------------------------------------------
# Test transcripts (tests/transcripts/<case>_<variant>.json): ground truth for checking the scorer
# --------------------------------------------------------------------------------------------------

CueOutcome = Literal["addressed", "partly_addressed", "missed", "not_reached"]
DiagnosisOutcome = Literal["correct", "wrong_severity", "wrong_course", "wrong"]


class Turn(_Model):
    speaker: Literal["student", "patient"]
    text: str
    cue: str | None = Field(default=None, description="Cue id when the patient line delivers a planted cue.")


class Expected(_Model):
    criteria_elicited: list[str] = Field(description="Criterion ids (met or not met) the student found out about.")
    must_cover_addressed: list[str]
    must_cover_missed: list[str]
    cues: dict[str, CueOutcome]
    diagnosis: DiagnosisOutcome
    computed_from_elicited: str | None = Field(description="What the rules give using only the elicited criteria.")
    communication: dict[str, int] = Field(description="trainr rubric id -> expected level 1-5 (rough).")
    jargon_used: list[str] = Field(default_factory=list)
    safety_gate_triggered: bool = Field(description="Risk not asked although a risk cue reached the student.")
    facts_revealed: list[str] = Field(default_factory=list, description="Fact ids the patient revealed in this transcript.")
    form_points: int | None = Field(default=None, description="Expected total of form_check.check_form (0-100), "
                                                               "with facts_revealed as grounding.")
    notes: str = ""


class ScoringTranscript(_Model):
    case_id: str
    variant: str
    transcript: list[Turn] = Field(min_length=10, max_length=40)
    form: DiagnosisForm = Field(description="What the student fills in after the interview.")
    expected: Expected


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("scenarios/ground_truth/case.schema.json")
    out.write_text(json.dumps(json_schema(), indent=2) + "\n")
    print(f"wrote {out}")
