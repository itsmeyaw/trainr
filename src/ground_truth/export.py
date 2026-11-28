"""Export a ground-truth case to the case.yaml format the trainr scorer reads (scenarios/cases/*.yaml).

    uv run python -m ground_truth.export scenarios/ground_truth/case_001.json [-o out.yaml]

Only the fields the scorer uses are written: id, title, tags, setting, presenting_complaint, background,
patient_persona, hidden_concerns, cues, expected_actions, terms. The scorer is not changed.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from ground_truth.schema import Case, load_case


def to_trainr_case(case: Case) -> dict:
    p = case.patient
    facts = case.facts
    by_section = lambda s: [f.text for f in facts.values() if f.section == s]  # noqa: E731
    background = " ".join(
        [f"{p.name}, {p.age}, {p.occupation}."] + by_section("social_history") + by_section("substance_use")
        + by_section("psychiatric_history")
    )
    persona = f"{p.personality} Speech: {p.speech_style} Risk: {case.risk.reveal_condition}"
    hidden = [f.text for f in facts.values() if f.reveal == "when_trust"] + [case.explanation.patient_concerns]
    out = {
        "id": case.id,
        "title": case.title,
        "tags": list(case.tags),
        "setting": case.setting,
        "presenting_complaint": case.referral_note,
        "background": background,
        "patient_persona": persona,
        "hidden_concerns": hidden,
        "cues": [{"id": c.id, "type": c.type, "patient_line": c.patient_line, "expected": list(c.expected),
                  "patient_behaviour": c.patient_behaviour, "behaviours": list(c.behaviours)}
                 for c in case.cues],
        "terms": list(case.terms),
    }
    if case.risk.suicidal_ideation != "none" or case.risk.self_harm:
        out["expected_actions"] = [{
            "id": "A1",
            "text": "Agrees a simple safety plan with the patient (whom to contact and what helps if thoughts get worse)",
            "safety_critical": True,
            "covered_by": "P2",
        }]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("case", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="output .yaml (default: stdout)")
    a = ap.parse_args(argv)
    text = yaml.safe_dump(to_trainr_case(load_case(a.case)), sort_keys=False, allow_unicode=True, width=110)
    if a.out:
        a.out.write_text(text)
        print(f"wrote {a.out}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
