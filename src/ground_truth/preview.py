"""Readable preview of a case for mentor review: what the patient says, when, and what is behind it.

    uv run python -m ground_truth.preview scenarios/ground_truth/case_001.json > case_001.md

No LLM needed. Shows the patient's lines grouped by interview section and by how easily they come out.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ground_truth.icd10_rules import evaluate, met_ids, rule_for_code
from ground_truth.schema import Case, load_case

REVEAL = {"spontaneous": "says it unprompted", "when_asked": "needs a fitting question",
          "when_trust": "needs a fitting question AND trust"}
SECTION_TITLES = {
    "presenting_complaint": "Presenting complaint", "history_of_present_illness": "Current illness",
    "psychiatric_history": "Psychiatric history", "medical_history_medication": "Physical health and medication",
    "substance_use": "Alcohol and drugs", "family_history": "Family", "social_history": "Social situation", "risk": "Risk",
}


def render(case: Case) -> str:
    p, dx = case.patient, case.diagnosis
    supports: dict[str, list[str]] = {}
    for cid, st in case.criteria.items():
        for fid in st.evidence:
            supports.setdefault(fid, []).append(("✔ " if st.met else "✘ ") + cid)
    out = [
        f"# {case.id}: {case.title}",
        f"*{'Reviewed by a mentor' if case.reviewed_by_mentor else 'NOT yet reviewed by a mentor'} · version {case.version}*",
        "",
        f"**Referral:** {case.referral_note}  ",
        f"**Setting:** {case.setting}",
        "",
        f"## Patient: {p.name}, {p.age}, {p.gender}, {p.occupation}",
        f"- **Personality:** {p.personality}",
        f"- **Speech:** {p.speech_style}",
        f"- **Opens up when:** {'; '.join(p.trust_builders) or '-'}",
        f"- **Closes up when:** {'; '.join(p.trust_breakers) or '-'}",
        "",
        "## What the patient says",
    ]
    for sec, title in SECTION_TITLES.items():
        items = [(fid, f) for fid, f in case.facts.items() if f.section == sec]
        if not items:
            continue
        out += ["", f"### {title}"]
        for fid, f in items:
            tags = [REVEAL[f.reveal]] + ([f"sensitive: {f.sensitive}"] if f.sensitive else [])
            out.append(f"- **\"{f.patient_wording}\"**  ")
            out.append(f"  _{'; '.join(tags)}: {f.reveal_condition}_  ")
            extra = supports.get(fid, []) + [f"AMDP {a}" for a in f.amdp]
            out.append(f"  `{fid}` {f.text}" + (f"  → {', '.join(extra)}" if extra else ""))
    out += ["", "## Cues (planted moments)"]
    for c in case.cues:
        out.append(f"- **{c.id} ({c.type}{', ' + c.emotion if c.emotion else ''})**: \"{c.patient_line}\""
                   + (f" *({c.patient_behaviour})*" if c.patient_behaviour else ""))
        out.append(f"  - when: {c.trigger}")
        out.append(f"  - good response: {'; '.join(c.expected)} (NURSE: {', '.join(c.nurse) or '-'})")
        if c.pitfalls:
            out.append(f"  - pitfalls: {'; '.join(c.pitfalls)}")
    r = case.risk
    out += ["", "## Risk",
            f"Suicidal ideation **{r.suicidal_ideation}**, plan {r.plan}, means {r.means}, past attempts {r.past_attempts}. "
            f"Protective: {', '.join(r.protective_factors) or '-'}. Reveal: {r.reveal_condition}"]
    rule = rule_for_code(dx.icd10)
    out += ["", f"## Diagnosis: {dx.icd10} {dx.label}"]
    if rule:
        res = evaluate(rule, met_ids(case.criteria), case.course)
        out += ["| Criterion | Met | Evidence |", "|---|---|---|"]
        for c in rule.criteria:
            st = case.criteria.get(c.id)
            out.append(f"| {c.label} | {'yes' if st and st.met else 'no'} | {', '.join(st.evidence) if st else 'MISSING'} |")
        out += ["", f"Rules compute: **{res.code}** (course: {case.course.model_dump(exclude_none=True)})"]
    out += ["", "**Differentials:**"]
    out += [f"- {d.code} {d.label}: ask \"{'; '.join(d.discriminating_questions)}\" → ruled out by {', '.join(d.ruled_out_by) or '-'}"
            for d in dx.differentials]
    e = case.explanation
    out += ["", "## Closing explanation",
            f"- **Patient thinks:** {e.patient_ideas}", f"- **Patient fears:** {e.patient_concerns}",
            f"- **Patient hopes:** {e.patient_expectations}", "- **Key points:**"]
    out += [f"  - {k}" for k in e.key_points]
    out += [f"- **Next step:** {e.next_step}", f"- **Accepts when:** {'; '.join(e.acceptance_signals) or '-'}",
            f"- **Rejects:** {'; '.join(e.rejection_triggers) or '-'}"]
    m = case.management
    if m is not None:
        out += ["", "## Guideline plan (what a good form contains)",
                f"- **Diagnostics recommended:** {', '.join(m.diagnostics_recommended) or '-'}; optional: "
                f"{', '.join(m.diagnostics_optional) or '-'}; not indicated: {', '.join(m.diagnostics_not_indicated) or '-'}",
                f"- **Treatment required:** {', '.join(m.treatment_required) or '-'}; one of: {', '.join(m.treatment_one_of) or '-'}",
                f"- **Optional:** {', '.join(m.treatment_optional) or '-'}; not recommended: {', '.join(m.treatment_not_recommended) or '-'}",
                f"- **Setting:** {m.setting}; shared decision required: {m.shared_decision_required}",
                f"- **Prognosis:** {'; '.join(m.prognosis_points)}",
                f"- **Sources:** {'; '.join(m.sources)}"]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("case", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args(argv)
    text = render(load_case(a.case))
    if a.out:
        a.out.write_text(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
