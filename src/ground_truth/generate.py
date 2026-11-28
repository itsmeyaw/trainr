"""Generate a case diagnosis-first: code picks the met criteria and the course, the LLM writes the story.

    uv run python -m ground_truth.generate F41.0 [--personality "..."] [--seed 7] [--out path] [--dry-run]

1. `sample_diagnosis(code)` draws a random set of met criteria and a course that the ICD-10 rules classify
   as exactly `code` (rejection sampling, so it is always valid by construction).
2. The LLM gets the sampled criteria, the lay questions, the standard must-cover items, the AMDP item list,
   the JSON Schema and case_001 as a style example, and writes the case as JSON.
3. The criteria flags, course and diagnosis are overwritten with the sampled ones (the LLM cannot change the
   diagnosis), then the validator runs. On errors the report goes back to the LLM, at most 3 attempts.

The result always has reviewed_by_mentor = false.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ground_truth import amdp
from ground_truth.icd10_rules import Course, DisorderRule, evaluate, rule_for_code
from ground_truth.interview import derived_must_cover, standard_must_cover
from ground_truth.schema import json_schema
from ground_truth.validate import Report, validate_case

CASES_DIR = Path(__file__).parents[2] / "scenarios" / "ground_truth"
EXAMPLE = CASES_DIR / "case_001.json"


@dataclass(frozen=True)
class Sample:
    code: str
    rule: DisorderRule
    met: frozenset[str]
    course: Course


def _random_course(rule: DisorderRule, rng: random.Random) -> Course:
    """Randomise only the course fields this rule uses (its course_questions); others keep neutral defaults,
    so e.g. an alcohol case never gets a past hypomania by accident."""
    used = set(rule.course_questions) | {"duration_weeks"}
    lo = max(rule.min_duration_weeks, 1)
    values = {
        "duration_weeks": round(rng.uniform(lo, lo * 3 + 8)),
        "past_manic_or_hypomanic_episode": rng.random() < 0.3,
        "past_depressive_episodes": rng.choice([0, 0, 1, 2]),
        "weeks_from_stressor_to_onset": rng.choice([1, 2, 3, 6, 12, 30]),
    }
    return Course(**{k: v for k, v in values.items() if k in used})


def sample_diagnosis(code: str, seed: int | None = None, tries: int = 20000) -> Sample:
    rule = rule_for_code(code)
    if rule is None:
        raise ValueError(f"no rule for {code}; encoded codes are in icd10_rules.coverage()")
    rng = random.Random(seed)
    ids = rule.criterion_ids
    for _ in range(tries):
        p = rng.uniform(0.2, 0.9)
        met = frozenset(c for c in ids if rng.random() < p)
        course = _random_course(rule, rng)
        if evaluate(rule, met, course).code == code:
            return Sample(code, rule, met, course)
    raise RuntimeError(f"could not sample a valid criteria set for {code}")


def build_prompt(s: Sample, personality: str | None, feedback: Report | None = None) -> str:
    lines = [
        "You write a FICTIONAL patient case for a psychiatric first-interview training tool (medical students, English).",
        "The diagnosis and the criteria are FIXED below. Write the story to match them exactly. Do not add symptoms",
        "that would meet a criterion marked NOT MET; instead add a fact that shows it is absent.",
        "",
        f"Diagnosis: {s.code} ({s.rule.label})",
        f"Course (fixed): {s.course.model_dump_json()}",
        "Criteria (use exactly these keys in `criteria`):",
    ]
    for c in s.rule.criteria:
        status = "MET" if c.id in s.met else "NOT MET"
        qs = "; ".join(q.text for q in c.lay_questions)
        lines.append(f"- {c.id}: {status} - {c.label}. Students might ask: {qs}. Patient must not use: {', '.join(c.jargon) or '-'}")
    lines += [
        "",
        "Requirements:",
        "- Every MET criterion has >= 1 fact as evidence; NOT MET criteria should have a fact showing absence where natural.",
        "- Facts: clinical `text` + `patient_wording` in everyday language (no jargon), realistic `reveal` levels: "
        "sensitive topics (suicidality, substances, shame) are usually when_trust or when_asked.",
        "- Include facts in every section, including risk (suicidality asked even if absent), substance_use, family_history.",
        "- 3-4 cues C1..Cn (types: emotional, risk, concern) with NURSE elements and pitfalls; a risk cue if there is any risk.",
        "- `must_cover`: include ALL standard items below (same ids, add linked_facts) plus the derived items, plus case-specific ones.",
        "- `risk` must agree with the facts; `diagnosis.differentials` with discriminating questions and ruled_out_by fact ids.",
        "- `amdp_findings` keys only from this list; every non-absent finding needs a fact whose `amdp` lists it, and every "
        f"item a fact lists must be in amdp_findings: {', '.join(amdp.ITEMS)}",
        "- No real people, no real places that identify anyone. Set reviewed_by_mentor to false.",
        f"- Personality: {personality or 'choose one that makes the interview a realistic challenge'}",
        "",
        "Standard must_cover items: " + json.dumps([m.model_dump(exclude_none=True) for m in standard_must_cover()]),
        "Derived must_cover items: " + json.dumps([m.model_dump(exclude_none=True) for m in derived_must_cover(s.rule)]),
        "",
        "JSON Schema of the output: " + json.dumps(json_schema()),
    ]
    if EXAMPLE.exists():
        lines += ["", "Style example (a different case; copy the level of detail, not the content):", EXAMPLE.read_text()]
    if feedback is not None:
        lines += ["", "Your previous attempt failed validation. Fix these errors and return the full corrected JSON:",
                  "\n".join(f"- [{i.check}] {i.message}" for i in feedback.errors)]
    lines += ["", "Return only the JSON object."]
    return "\n".join(lines)


def _force_ground_truth(data: dict, s: Sample, case_id: str) -> dict:
    """The LLM writes prose; code owns the diagnosis. Overwrite what must not drift."""
    data["id"] = case_id
    data["reviewed_by_mentor"] = False
    data["course"] = s.course.model_dump()
    data.setdefault("diagnosis", {})["icd10"] = s.code
    from ground_truth.guidelines import management_for, suicidality_level

    risk = data.get("risk") or {}
    if risk.get("suicidal_ideation") in {"none", "passive", "active"}:
        m = management_for(s.code, suicidality_level(risk["suicidal_ideation"], bool(risk.get("plan"))))
        if m is not None:
            data["management"] = m.model_dump()  # guideline ground truth comes from code, not from the LLM
    crit = data.get("criteria") or {}
    data["criteria"] = {cid: {"met": cid in s.met, "evidence": (crit.get(cid) or {}).get("evidence", [])}
                        for cid in s.rule.criterion_ids}
    return data


def next_case_id(directory: Path = CASES_DIR) -> str:
    nums = [int(p.stem.split("_")[1]) for p in directory.glob("case_[0-9][0-9][0-9].json")]
    return f"case_{max(nums, default=0) + 1:03d}"


def generate(
    code: str,
    personality: str | None = None,
    seed: int | None = None,
    attempts: int = 3,
    model: str | None = None,
    case_id: str | None = None,
    sample: Sample | None = None,
    complete_fn: Callable[[str], str] | None = None,
) -> tuple[dict | None, Report | None, Sample]:
    """Returns (case_data or None, last report, sample). `complete_fn` lets tests replace the LLM."""
    from ground_truth.llm import complete, extract_json

    s = sample or sample_diagnosis(code, seed)
    call = complete_fn or (lambda prompt: complete(prompt, model=model, max_tokens=16000))
    cid = case_id or next_case_id()
    report: Report | None = None
    for _ in range(attempts):
        raw = call(build_prompt(s, personality, report))
        try:
            data = _force_ground_truth(extract_json(raw), s, cid)
        except (ValueError, json.JSONDecodeError) as e:
            report = Report(cid)
            report.error("json", f"output was not valid JSON: {e}")
            continue
        report = validate_case(data)
        if report.ok:
            return data, report, s
    return None, report, s


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("code", help="ICD-10 code, e.g. F32.1, F41.0, F10.2")
    ap.add_argument("--personality")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--model", default=None)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--dry-run", action="store_true", help="print the sampled criteria and the prompt, no LLM call")
    a = ap.parse_args(argv)
    s = sample_diagnosis(a.code, a.seed)
    print(f"sampled {s.code}: met = {sorted(s.met)}\ncourse = {s.course.model_dump()}", file=sys.stderr)
    if a.dry_run:
        print(build_prompt(s, a.personality))
        return 0
    data, report, _ = generate(a.code, a.personality, model=a.model, sample=s)
    if report:
        print(report.render(), file=sys.stderr)
    if data is None:
        return 1
    out = a.out or CASES_DIR / f"{data['id']}.json"
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {out} (reviewed_by_mentor = false: needs a mentor)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
