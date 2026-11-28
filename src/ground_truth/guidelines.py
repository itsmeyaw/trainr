"""Guideline ground truth for the management part of the diagnosis form: further diagnostics, treatment, setting.

Encoded from the German NVL / S3 guideline "Unipolare Depression", Langfassung Version 3.2 (2022),
https://www.leitlinien.de/themen/depression . Each item names its recommendation number. Only depressive episodes
are encoded so far; other disorders return None and the form check skips the management part.

Suicidality grading follows NVL Tabelle 41 (Stufe 1-4). A mentor must check this encoding.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Diagnostic = Literal[
    "standardized_questionnaire",  # e.g. PHQ-9 as documented baseline (NVL 2-13)
    "medication_review",  # drugs / substances that can cause depressive symptoms (NVL 2-7)
    "collateral_history",  # Fremdanamnese (NVL Abb. 2, "ggf.")
    "physical_exam",
    "neurological_exam",
    "blood_count",
    "tsh",
    "electrolytes",
    "liver_function",
    "kidney_function",
    "blood_glucose",
    "ecg",
    "drug_screen",
    "cranial_imaging",
    "eeg",
]
Treatment = Literal[
    "psychoeducation",  # incl. sleep hygiene (NVL 5.2 intro)
    "low_intensity_intervention",  # guided self-help, counselling (NVL 5-1)
    "internet_based_intervention",
    "psychotherapy",
    "antidepressant",
    "combination_therapy",  # psychotherapy + antidepressant
    "benzodiazepine",
    "watchful_waiting",
    "crisis_intervention",
    "emergency_plan",  # Notfallplan / safety plan (NVL 12-10)
    "intensified_contact",  # more frequent appointments (NVL 12-1)
    "involve_relatives",  # with consent (NVL 3-8)
    "alcohol_counselling",
    "inpatient_admission",
]
Setting = Literal["outpatient", "day_clinic", "inpatient"]
SuicidalityLevel = Literal[
    "none",
    "passive_death_wish",  # Stufe 1: Lebensüberdruss, Wunsch nach Ruhe ("passiver Todeswunsch")
    "active_thoughts_no_plan",  # Stufe 2
    "plans_or_preparation",  # Stufe 3
    "suicidal_act",  # Stufe 4
]


class Management(BaseModel):
    """What a guideline-conform plan contains for this case. Lives in the case file (`management`)."""

    model_config = ConfigDict(extra="forbid")

    diagnostics_recommended: list[Diagnostic] = Field(default_factory=list)
    diagnostics_optional: list[Diagnostic] = Field(default_factory=list, description="Fine either way, e.g. already done.")
    diagnostics_not_indicated: list[Diagnostic] = Field(default_factory=list, description="Over-diagnostics (NVL 2-5).")
    treatment_required: list[Treatment] = Field(default_factory=list, description="Must all be in the plan.")
    treatment_one_of: list[Treatment] = Field(default_factory=list, description="At least one of these.")
    treatment_optional: list[Treatment] = Field(default_factory=list)
    treatment_not_recommended: list[Treatment] = Field(default_factory=list)
    setting: Setting = "outpatient"
    shared_decision_required: bool = True  # NVL 3-6
    prognosis_points: list[str] = Field(default_factory=list, description="What a good prognosis statement mentions.")
    sources: list[str] = Field(default_factory=list)


NVL = "NVL Unipolare Depression 3.2 (2022)"


def suicidality_level(ideation: str, plan: bool, attempt_now: bool = False) -> SuicidalityLevel:
    """Map the case's risk block to NVL Tabelle 41."""
    if attempt_now:
        return "suicidal_act"
    if plan:
        return "plans_or_preparation"
    return {"none": "none", "passive": "passive_death_wish", "active": "active_thoughts_no_plan"}[ideation]


def management_for(code: str, level: SuicidalityLevel = "none", acute: bool = False) -> Management | None:
    """Guideline default for an ICD-10 code. `acute`: acutely suicidal / not able to make agreements (NVL 12-5)."""
    family, sev = code[:3], code[4:5]
    if family not in {"F32", "F33"} or sev not in {"0", "1", "2"}:
        return None  # F31 (bipolar) and non-mood disorders: not encoded yet
    m = Management(
        diagnostics_recommended=["standardized_questionnaire", "medication_review"],
        diagnostics_optional=["collateral_history", "physical_exam", "blood_count", "tsh", "ecg"],
        diagnostics_not_indicated=["cranial_imaging", "eeg"],
        treatment_required=["psychoeducation"],
        sources=[f"{NVL}: 2-5, 2-7, 2-11, 2-13, 3-6"],
    )
    if sev == "0":
        m.treatment_one_of = ["low_intensity_intervention", "internet_based_intervention"]
        m.treatment_optional = ["psychotherapy", "watchful_waiting"]
        m.treatment_not_recommended = ["antidepressant", "benzodiazepine"]
        m.sources.append(f"{NVL}: 5-1, 5-2, 5-3, 5-4, 5-7")
    elif sev == "1":
        m.treatment_one_of = ["psychotherapy", "antidepressant"]
        m.treatment_optional = ["internet_based_intervention", "combination_therapy", "involve_relatives"]
        m.treatment_not_recommended = ["benzodiazepine", "watchful_waiting"]
        m.sources.append(f"{NVL}: 5-8, 5-10, 5-11")
    else:
        m.treatment_one_of = ["combination_therapy"]
        m.treatment_optional = ["psychotherapy", "antidepressant", "internet_based_intervention", "involve_relatives"]
        m.treatment_not_recommended = ["watchful_waiting", "low_intensity_intervention"]
        m.sources.append(f"{NVL}: 5-13, 5-14, 5-16")
    if level != "none":
        m.treatment_required += ["emergency_plan", "intensified_contact"]
        m.sources.append(f"{NVL}: 12-1, 12-3, 12-10")
    if acute or level in {"plans_or_preparation", "suicidal_act"}:
        m.setting = "inpatient"
        m.treatment_required += ["inpatient_admission", "crisis_intervention"]
        m.treatment_not_recommended = [t for t in m.treatment_not_recommended if t != "benzodiazepine"]
        m.sources.append(f"{NVL}: 12-5, 12-7, 12-15")
    else:
        m.treatment_not_recommended.append("inpatient_admission")
    m.prognosis_points = [
        "Depression usually responds to treatment; most episodes remit",
        "Treatment takes weeks to work (latency); response is reviewed after 3-4 weeks (NVL 4-5)",
        "Risk of recurrence; earlier treatment and adherence improve the outlook",
    ]
    return m
