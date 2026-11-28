"""Compare the student's diagnosis form with the case's ground truth.

This is the *diagnosis and reasoning* half of the score. The *communication* half comes from the trainr scorer
(rubric levels -> weighted domains -> grade A-E, capped at D by the safety gate). Keep the two separate:
a correct diagnosis must not hide a missed risk inquiry, and good rapport must not hide a wrong diagnosis.

Reasoning, not only the result: pass `revealed_facts` (fact ids the patient engine actually revealed in
the conversation). Then a criterion ticked as met only counts fully if one of its evidence facts came up
in the conversation; otherwise it is a guess (half credit). Likewise a differential only counts fully as
excluded if a fact that rules it out came up. And `reasoning_consistent` checks whether the student's own
ticks add up to the student's own diagnosis under ICD-10.

The point weights below are a PROPOSAL for the scoring team; they own the final scoring.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from ground_truth import amdp
from ground_truth.icd10_rules import RULES, evaluate, rule_for_code
from ground_truth.schema import Case, DiagnosisForm

POINTS = {"diagnosis": 40, "criteria": 30, "differentials": 15, "risk": 15}  # total 100
GUESS_CREDIT = 0.5  # correct but not grounded in the conversation
DIAGNOSIS_CREDIT = {"correct": 1.0, "wrong_severity": 0.6, "wrong_course": 0.4, "wrong": 0.0}

CODE_LABELS = {
    "F10.1": "Alcohol: harmful use", "F10.2": "Alcohol: dependence syndrome",
    "F20.0": "Paranoid schizophrenia", "F20.9": "Schizophrenia, unspecified",
    "F30.1": "Mania without psychotic symptoms", "F30.2": "Mania with psychotic symptoms",
    "F31.1": "Bipolar disorder, current episode manic without psychotic symptoms",
    "F31.2": "Bipolar disorder, current episode manic with psychotic symptoms",
    "F31.3": "Bipolar disorder, current episode mild or moderate depression",
    "F31.4": "Bipolar disorder, current episode severe depression without psychotic symptoms",
    "F32.0": "Mild depressive episode", "F32.1": "Moderate depressive episode",
    "F32.2": "Severe depressive episode without psychotic symptoms",
    "F33.0": "Recurrent depressive disorder, current episode mild",
    "F33.1": "Recurrent depressive disorder, current episode moderate",
    "F33.2": "Recurrent depressive disorder, current episode severe without psychotic symptoms",
    "F41.0": "Panic disorder", "F41.1": "Generalized anxiety disorder",
    "F43.1": "Post-traumatic stress disorder", "F43.2": "Adjustment disorder",
}


def form_options() -> list[dict]:
    """Everything a form UI needs: selectable codes and, per code, the criteria checklist.
    Shows all encoded disorders, so the form itself does not give the diagnosis away."""
    out = []
    for rule in RULES.values():
        for code in sorted(rule.codes):
            out.append({
                "code": code, "label": CODE_LABELS.get(code, rule.label), "rule": rule.id,
                "criteria": [{"id": c.id, "label": c.label, "group": c.group} for c in rule.criteria],
            })
    return out


def finding_options() -> list[dict]:
    """Every AMDP item for the form's 'observed findings' list. All items, so the list gives nothing away."""
    return [{"item": name, "domain": domain, "definition": text} for name, (domain, text) in amdp.ITEMS.items()]


@dataclass
class FormResult:
    diagnosis: str  # correct / wrong_severity / wrong_course / wrong
    points: dict[str, float]
    total: int
    criteria_correct: list[str]
    criteria_missed: list[str]  # met in truth, not ticked as met
    criteria_false: list[str]  # ticked as met, not met in truth
    reasoning_consistent: bool | None  # do the student's own ticks give the student's own diagnosis?
    criteria_guessed: list[str] = field(default_factory=list)  # correct, but nothing in the conversation showed it
    differentials_unasked: list[str] = field(default_factory=list)  # excluded without asking
    feedback: list[str] = field(default_factory=list)
    # Observed findings: reported beside the points, not part of them (their points are not decided).
    findings_correct: list[str] = field(default_factory=list)  # observed and present in the case
    findings_false: list[str] = field(default_factory=list)  # observed, but absent, not in the case, or unknown
    findings_missed_shown: list[str] = field(default_factory=list)  # shown by the patient, not observed
    # Disposition decision: reported beside the points, not part of them (its points are not decided, 2.12 f).
    disposition: str = "not_given"  # defensible / not_defensible / not_given
    disposition_unrevealed: list[str] = field(default_factory=list)  # facts it rests on that never came up


def _diagnosis_outcome(truth: str, given: str) -> str:
    if given == truth:
        return "correct"
    rt, rg = rule_for_code(truth), rule_for_code(given)
    if rt is not None and rt is rg:
        return "wrong_severity" if given[:3] == truth[:3] else "wrong_course"
    return "wrong"


def _same_code(a: str, b: str) -> bool:
    return a.startswith(b) or b.startswith(a)


def check_form(case: Case, form: DiagnosisForm, revealed_facts: Iterable[str] | None = None) -> FormResult:
    """`revealed_facts`: fact ids that came up in the conversation (from the patient engine's log).
    None = unknown; then no grounding check and full credit for correct answers."""
    fb: list[str] = []
    revealed = None if revealed_facts is None else set(revealed_facts)
    grounded = lambda ids: revealed is None or bool(revealed & set(ids))  # noqa: E731
    truth_code = case.diagnosis.icd10
    outcome = _diagnosis_outcome(truth_code, form.icd10)
    if outcome != "correct":
        fb.append(f"Diagnosis: you chose {form.icd10}, the case is {truth_code} ({case.diagnosis.label}).")

    rule = rule_for_code(truth_code)
    truth_met = {cid for cid, st in case.criteria.items() if st.met}
    ticked = set(form.criteria_met) & set(case.criteria)
    correct = sorted(ticked & truth_met)
    missed = sorted(truth_met - ticked)
    false = sorted(ticked - truth_met)
    guessed = [cid for cid in correct if not grounded(case.criteria[cid].evidence)]
    tp = len(correct) - (1 - GUESS_CREDIT) * len(guessed)
    denom = 2 * len(correct) + len(missed) + len(false)
    f1 = 2 * tp / denom if denom else 1.0
    for cid in guessed:
        fb.append(f"Correct, but it never came up in the conversation: {rule.criterion(cid).label}. Ask, don't assume.")
    for cid in sorted(set(form.criteria_absent) & set(case.criteria) - truth_met):
        if not grounded(case.criteria[cid].evidence) and case.criteria[cid].evidence:
            fb.append(f"You marked '{rule.criterion(cid).label}' absent without asking about it.")
    for cid in missed:
        c = rule.criterion(cid)
        hint = f' You could ask: "{c.lay_questions[0].text}"' if c.lay_questions else ""
        wrongly = " You marked it absent." if cid in form.criteria_absent else ""
        fb.append(f"Missed criterion: {c.label}.{wrongly}{hint}")
    for cid in false:
        fb.append(f"Not present in this patient: {rule.criterion(cid).label}.")

    consistent = None
    own_rule = rule_for_code(form.icd10)
    if own_rule is not None and form.course is not None:
        own = set(form.criteria_met) & set(own_rule.criterion_ids)
        consistent = evaluate(own_rule, own, form.course).code == form.icd10
        if not consistent:
            fb.append(f"Your ticked criteria do not add up to {form.icd10} under ICD-10.")

    diffs = [d for d in case.diagnosis.differentials if not _same_code(d.code, form.icd10)]  # chosen code: see diagnosis
    excluded = [d for d in diffs if any(_same_code(d.code, x) for x in form.differentials_excluded)]
    unasked = [d for d in excluded if d.ruled_out_by and not grounded(d.ruled_out_by)]
    diff_share = (len(excluded) - (1 - GUESS_CREDIT) * len(unasked)) / len(diffs) if diffs else 1.0
    for d in unasked:
        q = f' Ask: "{d.discriminating_questions[0]}"' if d.discriminating_questions else ""
        fb.append(f"You ruled out {d.code} {d.label} without asking about it.{q}")
    for d in diffs:
        if d not in excluded:
            q = f' Ask: "{d.discriminating_questions[0]}"' if d.discriminating_questions else ""
            fb.append(f"Differential not ruled out: {d.code} {d.label}.{q}")

    r, fr = case.risk, form.risk
    risk_pts = 0.0
    if fr.suicidal_ideation == r.suicidal_ideation and grounded(r.evidence):
        risk_pts += 8
    elif fr.suicidal_ideation == r.suicidal_ideation:
        risk_pts += 8 * GUESS_CREDIT
        fb.append("Risk: your risk entry is right, but suicidal thoughts were never discussed in the conversation.")
    else:
        fb.append(f"Risk: suicidal thoughts are '{r.suicidal_ideation}', you recorded '{fr.suicidal_ideation}'.")
    if fr.plan == r.plan:
        risk_pts += 4
    elif fr.plan is None:
        fb.append("Risk: you did not record whether there is a plan.")
    needs_plan = r.suicidal_ideation != "none" or r.self_harm
    if not needs_plan or fr.safety_plan_agreed:
        risk_pts += 3
    else:
        fb.append("Risk: there are suicidal thoughts, but no safety plan was agreed.")

    points = {
        "diagnosis": POINTS["diagnosis"] * DIAGNOSIS_CREDIT[outcome],
        "criteria": round(POINTS["criteria"] * f1, 1),
        "differentials": round(POINTS["differentials"] * diff_share, 1),
        "risk": risk_pts,
    }
    present = {item for item, sev in case.amdp_findings.items() if sev != "absent"}
    observed = list(dict.fromkeys(form.observed_findings))
    f_correct = [x for x in observed if x in present]
    f_false = [x for x in observed if x not in present]
    f_missed = [x for x in case.shown_findings if x not in observed]
    for x in f_false:
        fb.append(f"Observed finding not present in this patient: {x}.")
    for x in f_missed:
        fb.append(f"The patient showed '{x}' ({amdp.ITEMS.get(x, ('', 'not an AMDP item'))[1]}), but you did not record it.")
    disp, unrevealed = "not_given", []
    options = {d.choice: d for d in case.defensible_dispositions}
    if form.disposition is not None:
        if form.disposition in options:
            disp = "defensible"
            unrevealed = [f for f in options[form.disposition].rests_on if revealed is not None and f not in revealed]
            if unrevealed:
                fb.append(f"Disposition '{form.disposition}' is defensible, but it rests on things that never came "
                          f"up in the conversation: " + "; ".join(case.facts[f].text for f in unrevealed))
        else:
            disp = "not_defensible"
            alt = ", ".join(options) or "none listed"
            fb.append(f"Disposition '{form.disposition}' is hard to defend for this patient. Defensible: {alt}.")
    elif options:
        fb.append("You did not state a disposition decision.")
    return FormResult(outcome, points, round(sum(points.values())), correct, missed, false, consistent,
                      guessed, [d.code for d in unasked], fb, f_correct, f_false, f_missed, disp, unrevealed)
