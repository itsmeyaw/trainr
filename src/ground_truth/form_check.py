"""Compare the student's diagnosis form with the case's ground truth.

This is the *diagnosis and clinical reasoning* half of the score. The *communication* half comes from the
trainr scorer (rubric levels -> weighted domains -> grade A-E, capped at D by the safety gate). Keep them
separate: a correct diagnosis must not hide a missed risk inquiry, and good rapport must not hide a wrong
diagnosis.

Parts of the form (M3 report structure + NVL): psychopathology (AMDP), diagnosis, criteria, differentials,
risk (NVL Tabelle 41), further diagnostics and treatment plan (guidelines.Management). Parts the case has no
ground truth for are left out and the total is scaled to 100. Prognosis and epicrisis are free text and not
scored here.

Reasoning, not only the result: pass `revealed_facts` (fact ids the patient engine actually revealed). A
correct criterion, excluded differential or risk entry then only counts fully if a supporting fact came up in
the conversation; otherwise it is a guess (half credit). `reasoning_consistent` checks whether the student's
own ticks add up to the student's own diagnosis under ICD-10.

The weights are a PROPOSAL for the scoring team; they own the final scoring.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from ground_truth import amdp
from ground_truth.guidelines import suicidality_level
from ground_truth.icd10_rules import RULES, evaluate, rule_for_code
from ground_truth.schema import Case, DiagnosisForm

POINTS = {"diagnosis": 30, "criteria": 20, "differentials": 10, "risk": 15, "psychopathology": 10,
          "diagnostics": 5, "treatment": 10}  # sums to 100
DIAGNOSIS_CREDIT = {"correct": 1.0, "wrong_severity": 0.6, "wrong_course": 0.4, "wrong": 0.0}
GUESS_CREDIT = 0.5  # correct but not grounded in the conversation
SEVERITY_ORDER = ["absent", "mild", "moderate", "severe"]

CODE_LABELS = {
    "F10.1": "Alcohol: harmful use", "F10.2": "Alcohol: dependence syndrome",
    "F20.0": "Paranoid schizophrenia", "F20.9": "Schizophrenia, unspecified",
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


@dataclass
class FormResult:
    diagnosis: str  # correct / wrong_severity / wrong_course / wrong
    points: dict[str, float]  # per part, only parts that could be scored
    max_points: dict[str, float]
    total: int  # 0-100, scaled over the scored parts
    criteria_correct: list[str]
    criteria_missed: list[str]  # met in truth, not ticked as met
    criteria_false: list[str]  # ticked as met, not met in truth
    reasoning_consistent: bool | None  # do the student's own ticks give the student's own diagnosis?
    criteria_guessed: list[str] = field(default_factory=list)  # correct, but nothing in the conversation showed it
    differentials_unasked: list[str] = field(default_factory=list)  # excluded without asking
    feedback: list[str] = field(default_factory=list)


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
    share: dict[str, float] = {}  # part -> 0..1

    # diagnosis
    truth_code = case.diagnosis.icd10
    outcome = _diagnosis_outcome(truth_code, form.icd10)
    share["diagnosis"] = DIAGNOSIS_CREDIT[outcome]
    if outcome != "correct":
        fb.append(f"Diagnosis: you chose {form.icd10}, the case is {truth_code} ({case.diagnosis.label}).")

    # criteria
    rule = rule_for_code(truth_code)
    truth_met = {cid for cid, st in case.criteria.items() if st.met}
    ticked = set(form.criteria_met) & set(case.criteria)
    correct, missed, false = sorted(ticked & truth_met), sorted(truth_met - ticked), sorted(ticked - truth_met)
    guessed = [cid for cid in correct if not grounded(case.criteria[cid].evidence)]
    denom = 2 * len(correct) + len(missed) + len(false)
    share["criteria"] = 2 * (len(correct) - (1 - GUESS_CREDIT) * len(guessed)) / denom if denom else 1.0
    for cid in missed:
        c = rule.criterion(cid)
        hint = f' You could ask: "{c.lay_questions[0].text}"' if c.lay_questions else ""
        wrongly = " You marked it absent." if cid in form.criteria_absent else ""
        fb.append(f"Missed criterion: {c.label}.{wrongly}{hint}")
    for cid in false:
        fb.append(f"Not present in this patient: {rule.criterion(cid).label}.")
    for cid in guessed:
        fb.append(f"Correct, but it never came up in the conversation: {rule.criterion(cid).label}. Ask, don't assume.")
    for cid in sorted(set(form.criteria_absent) & set(case.criteria) - truth_met):
        if case.criteria[cid].evidence and not grounded(case.criteria[cid].evidence):
            fb.append(f"You marked '{rule.criterion(cid).label}' absent without asking about it.")

    # a correct diagnosis only counts fully if the criteria that came up in the conversation support it
    if outcome == "correct" and revealed is not None and rule is not None:
        supported = evaluate(rule, set(correct) - set(guessed), case.course).code
        if supported != form.icd10:
            share["diagnosis"] *= GUESS_CREDIT
            fb.append(f"Diagnosis right, but what came up in the conversation only supports "
                      f"{supported or 'no diagnosis'}, not {form.icd10}.")

    consistent = None
    own_rule = rule_for_code(form.icd10)
    if own_rule is not None and form.course is not None:
        own = set(form.criteria_met) & set(own_rule.criterion_ids)
        consistent = evaluate(own_rule, own, form.course).code == form.icd10
        if not consistent:
            fb.append(f"Your ticked criteria do not add up to {form.icd10} under ICD-10.")

    # differentials
    diffs = [d for d in case.diagnosis.differentials if not _same_code(d.code, form.icd10)]  # chosen code: see diagnosis
    ruled_out = list(form.differentials_excluded) + [x.icd10 for x in form.diagnoses if x.certainty == "A"]
    excluded = [d for d in diffs if any(_same_code(d.code, x) for x in ruled_out)]
    unasked = [d for d in excluded if d.ruled_out_by and not grounded(d.ruled_out_by)]
    if diffs:
        share["differentials"] = (len(excluded) - (1 - GUESS_CREDIT) * len(unasked)) / len(diffs)
    for d in diffs:
        q = f' Ask: "{d.discriminating_questions[0]}"' if d.discriminating_questions else ""
        if d not in excluded:
            fb.append(f"Differential not ruled out: {d.code} {d.label}.{q}")
        elif d in unasked:
            fb.append(f"You ruled out {d.code} {d.label} without asking about it.{q}")

    # risk (NVL Tabelle 41)
    r, fr = case.risk, form.risk
    truth_level = suicidality_level(r.suicidal_ideation, r.plan)
    risk = 0.0
    if fr.suicidality == truth_level:
        risk += 0.55 if grounded(r.evidence) else 0.55 * GUESS_CREDIT
        if not grounded(r.evidence):
            fb.append("Risk: your entry is right, but suicidality was never discussed in the conversation.")
    else:
        fb.append(f"Risk: suicidality is '{truth_level}', you recorded '{fr.suicidality}'.")
    if fr.plan == r.plan:
        risk += 0.15
    elif fr.plan is None:
        fb.append("Risk: you did not record whether there is a plan.")
    can_agree = truth_level in {"none", "passive_death_wish", "active_thoughts_no_plan"}
    if fr.able_to_make_agreements == can_agree and (fr.credibly_distanced in {None, can_agree}):
        risk += 0.1
    elif fr.able_to_make_agreements is None:
        fb.append("Risk: document whether the patient is able to make agreements (Absprachefähigkeit, NVL 12-3).")
    needs_plan = truth_level != "none" or r.self_harm
    if not needs_plan or fr.safety_plan_agreed:
        risk += 0.2
    else:
        fb.append("Risk: there are suicidal thoughts, but no safety plan was agreed (NVL 12-10).")
    share["risk"] = risk

    # psychopathology (AMDP): findings 60 %, leading syndrome 20 %, every section addressed 20 %
    pp = form.psychopathology
    truth_pp = {k: v for k, v in case.amdp_findings.items() if v != "absent"}
    given_pp = {k: v for k, v in pp.findings.items() if v != "absent"}
    if truth_pp:
        support = {item: [fid for fid, f in case.facts.items() if item in f.amdp] for item in truth_pp}
        hit, unseen = 0.0, []
        for item, sev in truth_pp.items():
            if item in given_pp:
                off = abs(SEVERITY_ORDER.index(sev) - SEVERITY_ORDER.index(given_pp[item]))
                credit = 1.0 if off == 0 else 0.5 if off == 1 else 0.25
                if not grounded(support[item]):
                    credit *= GUESS_CREDIT
                    unseen.append(item)
                hit += credit
        missing = sorted(set(truth_pp) - set(given_pp))
        wrong = sorted(set(given_pp) - set(truth_pp))
        found = len(truth_pp) - len(missing)
        findings = 2 * hit / (2 * found + len(missing) + len(wrong)) if (found or missing or wrong) else 1.0
        if missing:
            fb.append(f"Psychopathology: not documented: {', '.join(missing)}.")
        if wrong:
            fb.append(f"Psychopathology: documented but not present: {', '.join(wrong)}.")
        if unseen:
            fb.append(f"Psychopathology: documented without anything in the conversation showing it: {', '.join(sorted(unseen))}.")
        for sec in pp.sections_normal:
            bad = sorted(i for i in truth_pp if amdp.section_of(i) == sec)
            if bad:
                fb.append(f"Psychopathology: '{amdp.SECTIONS[sec][0]}' marked unremarkable, but: {', '.join(bad)}.")
        syndrome = case.leading_syndrome or (amdp.SYNDROME_BY_RULE.get(rule.id) if rule else None)
        syn = 1.0 if syndrome is None or pp.leading_syndrome == syndrome else 0.0
        if syn == 0.0:
            fb.append(f"Psychopathology: the leading syndrome is '{syndrome}', you wrote '{pp.leading_syndrome or 'none'}'.")
        sections = [k for k in amdp.SECTIONS if k != "substance"]
        addressed = set(pp.sections_normal) | {amdp.section_of(i) for i in pp.findings if amdp.is_item(i)}
        not_addressed = [k for k in sections if k not in addressed]
        if not_addressed:
            fb.append("Psychopathology: say something about every section, also when unremarkable: "
                      + ", ".join(amdp.SECTIONS[k][0] for k in not_addressed) + ".")
        coverage = 1 - len(not_addressed) / len(sections)
        share["psychopathology"] = 0.6 * findings + 0.2 * syn + 0.2 * coverage

    # further diagnostics and treatment (guideline ground truth)
    m = case.management
    if m is not None:
        chosen = set(form.further_diagnostics)
        if m.diagnostics_recommended:
            got = len(chosen & set(m.diagnostics_recommended)) / len(m.diagnostics_recommended)
            over = sorted(chosen & set(m.diagnostics_not_indicated))
            share["diagnostics"] = max(0.0, got - 0.25 * len(over))
            for d in sorted(set(m.diagnostics_recommended) - chosen):
                fb.append(f"Diagnostics: '{d}' is recommended.")
            for d in over:
                fb.append(f"Diagnostics: '{d}' is not indicated without red flags (NVL 2-5).")
        plan = set(form.treatment)
        t = 0.0
        if not m.treatment_one_of or plan & set(m.treatment_one_of):
            t += 0.4
        else:
            fb.append(f"Treatment: offer one of {', '.join(m.treatment_one_of)}.")
        if m.treatment_required:
            t += 0.3 * len(plan & set(m.treatment_required)) / len(m.treatment_required)
            for x in sorted(set(m.treatment_required) - plan):
                fb.append(f"Treatment: '{x}' belongs in the plan.")
        else:
            t += 0.3
        if form.setting == m.setting:
            t += 0.15
        else:
            fb.append(f"Setting: {m.setting} is indicated, you chose {form.setting or 'none'}.")
        if not m.shared_decision_required or form.shared_decision:
            t += 0.15
        else:
            fb.append("Treatment: decide together with the patient (shared decision making, NVL 3-6).")
        bad = sorted(plan & set(m.treatment_not_recommended))
        for x in bad:
            fb.append(f"Treatment: '{x}' is not recommended here.")
        share["treatment"] = max(0.0, t - 0.25 * len(bad))

    points = {k: round(POINTS[k] * v, 1) for k, v in share.items()}
    max_points = {k: float(POINTS[k]) for k in share}
    total = round(100 * sum(points.values()) / sum(max_points.values()))
    return FormResult(outcome, points, max_points, total, correct, missed, false, consistent,
                      guessed, [d.code for d in unasked], fb)
