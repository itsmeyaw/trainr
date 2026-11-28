"""Validate a ground-truth case file and print a report. Exit code 1 if there are errors.

    uv run python -m ground_truth.validate scenarios/ground_truth/case_001.json [--llm]

Errors: schema; criteria complete and evidenced; diagnosis equals what the ICD-10 rules compute; AMDP
findings consistent with facts (or shown, see `shown_findings`); every reference points to an existing fact / criterion; risk block consistent
with the self-harm criterion; a file with `same_case_as` has the clinical content of the file it names.
Warnings: contradictions between facts (LLM, only with --llm); empty sections; missing standard must-cover
items; jargon in the patient's wording; unreferenced facts; not yet reviewed by a mentor.

`validate_case(data)` is pure (except the optional LLM call) and is used by the generator.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ground_truth import amdp
from ground_truth.icd10_rules import evaluate, met_ids, rule_for_code
from ground_truth.interview import STANDARD_IDS
from ground_truth.schema import SECTIONS, Case


@dataclass(frozen=True)
class Issue:
    check: str
    message: str


@dataclass
class Report:
    case_id: str
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)
    info: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def error(self, check: str, msg: str) -> None:
        self.errors.append(Issue(check, msg))

    def warn(self, check: str, msg: str) -> None:
        self.warnings.append(Issue(check, msg))

    def render(self) -> str:
        lines = [f"== {self.case_id} =="]
        lines += [f"   {x}" for x in self.info]
        lines += [f"  ERROR   [{i.check}] {i.message}" for i in self.errors]
        lines += [f"  warning [{i.check}] {i.message}" for i in self.warnings]
        lines.append(f"-> {'OK' if self.ok else 'FAILED'}: {len(self.errors)} error(s), {len(self.warnings)} warning(s)")
        return "\n".join(lines)


def validate_case(data: dict[str, Any], llm: bool = False, model: str | None = None) -> Report:
    report = Report(str(data.get("id", "?")))

    # 1. schema
    try:
        case = Case.model_validate(data)
    except ValidationError as e:
        for err in e.errors():
            loc = ".".join(str(x) for x in err["loc"])
            report.error("schema", f"{loc}: {err['msg']}")
        return report  # nothing else can be checked reliably

    facts = case.facts

    def check_refs(check: str, where: str, ids: list[str]) -> None:
        for fid in ids:
            if fid not in facts:
                report.error(check, f"{where} -> unknown fact '{fid}'")

    # 2 + 3. criteria and diagnosis
    rule = rule_for_code(case.diagnosis.icd10)
    if rule is None:
        report.error("diagnosis", f"no ICD-10 rule encoded for {case.diagnosis.icd10}; add it to icd10_rules first")
    else:
        expected, given = set(rule.criterion_ids), set(case.criteria)
        for cid in sorted(given - expected):
            report.error("criteria", f"'{cid}' is not a criterion of rule '{rule.id}'")
        for cid in sorted(expected - given):
            report.error("criteria", f"'{cid}' missing; list every criterion, with met: false if not met")
        for cid, st in case.criteria.items():
            if st.met and not st.evidence:
                report.error("criteria", f"'{cid}' is met but has no evidence")
            check_refs("criteria", f"criteria.{cid}.evidence", st.evidence)
        if not (given - expected):
            res = evaluate(rule, met_ids(case.criteria), case.course)
            report.info += list(res.reasons)
            if res.code != case.diagnosis.icd10:
                report.error("diagnosis", f"file says {case.diagnosis.icd10}, rules compute {res.code or 'no diagnosis'}")

        # risk block vs. the self-harm criterion (depressive episode)
        sh = case.criteria.get("F32_add_self_harm")
        has_risk = case.risk.suicidal_ideation != "none" or case.risk.self_harm or case.risk.past_attempts
        if sh is not None and sh.met != has_risk:
            report.error("risk", f"F32_add_self_harm met={sh.met} but risk block says ideation="
                                 f"'{case.risk.suicidal_ideation}', self_harm={case.risk.self_harm}")

        # jargon in what the patient says
        jargon = {j.lower() for c in rule.criteria for j in c.jargon}
        for fid, f in facts.items():
            hits = [j for j in jargon if re.search(rf"\b{re.escape(j)}\b", f.patient_wording.lower())]
            if hits:
                report.warn("lay_language", f"{fid}.patient_wording uses jargon: {', '.join(hits)}")

    # 4. AMDP
    for name in case.amdp_findings:
        if not amdp.is_item(name):
            report.error("amdp", f"amdp_findings: '{name}' is not in the AMDP item list (ground_truth/amdp.py)")
    supported: set[str] = set()
    for fid, f in facts.items():
        for item in f.amdp:
            supported.add(item)
            if not amdp.is_item(item):
                report.error("amdp", f"{fid}: '{item}' is not in the AMDP item list")
            elif item not in case.amdp_findings:
                report.error("amdp", f"{fid}: '{item}' is missing from amdp_findings")
            elif case.amdp_findings[item] == "absent":
                report.error("amdp", f"{fid} supports '{item}', but amdp_findings marks it absent")
    shown = set(case.shown_findings)
    for item in case.shown_findings:  # the Patient must not show what the Case does not have
        if not amdp.is_item(item):
            report.error("amdp", f"shown_findings: '{item}' is not in the AMDP item list (ground_truth/amdp.py)")
        elif item not in case.amdp_findings:
            report.error("amdp", f"shown_findings: '{item}' is not in amdp_findings")
        elif case.amdp_findings[item] == "absent":
            report.error("amdp", f"shown_findings: '{item}' is marked absent in amdp_findings")
    for item, sev in case.amdp_findings.items():
        if sev != "absent" and item not in supported and item not in shown:
            report.error("amdp", f"amdp_findings.{item} = {sev} but no fact supports it and it is not in shown_findings")

    # 5. references
    for cue in case.cues:
        check_refs("references", f"cue {cue.id}.linked_facts", cue.linked_facts)
    for m in case.must_cover:
        check_refs("references", f"must_cover {m.id}.linked_facts", m.linked_facts)
        for cid in m.linked_criteria:
            if cid not in case.criteria:
                report.error("references", f"must_cover {m.id}.linked_criteria -> unknown criterion '{cid}'")
    for d in case.diagnosis.differentials:
        check_refs("references", f"differential {d.code}.ruled_out_by", d.ruled_out_by)
    check_refs("references", "risk.evidence", case.risk.evidence)
    for fid, f in facts.items():
        check_refs("references", f"{fid}.after", f.after)
        if fid in f.after:
            report.error("references", f"{fid}.after names itself")
    for cycle in _after_cycles(facts):
        report.error("references", "cycle in after: " + " -> ".join(cycle))
    for disp in case.defensible_dispositions:
        check_refs("references", f"defensible_dispositions {disp.choice}.rests_on", disp.rests_on)
    choices = [d.choice for d in case.defensible_dispositions]
    for dup in sorted({c for c in choices if choices.count(c) > 1}):
        report.error("references", f"duplicate disposition '{dup}' in defensible_dispositions")
    for fid in case.risk.evidence:
        if fid in facts and facts[fid].section != "risk":
            report.warn("risk", f"risk.evidence {fid} has section '{facts[fid].section}', expected 'risk'")
    for kind, ids in (("cue", [c.id for c in case.cues]), ("must_cover", [m.id for m in case.must_cover])):
        for dup in sorted({i for i in ids if ids.count(i) > 1}):
            report.error("references", f"duplicate {kind} id '{dup}'")

    # warnings
    used = {s for s in (f.section for f in facts.values())}
    for s in SECTIONS:
        if s not in used:
            report.warn("sections", f"no facts in section '{s}'")
    missing_std = STANDARD_IDS - {m.id for m in case.must_cover}
    if missing_std:
        report.warn("must_cover", f"standard items missing: {', '.join(sorted(missing_std))}")
    referenced = {fid for st in case.criteria.values() for fid in st.evidence}
    referenced |= {fid for c in case.cues for fid in c.linked_facts}
    referenced |= {fid for m in case.must_cover for fid in m.linked_facts}
    referenced |= {fid for d in case.diagnosis.differentials for fid in d.ruled_out_by}
    referenced |= set(case.risk.evidence)
    referenced |= {fid for d in case.defensible_dispositions for fid in d.rests_on}
    for fid in sorted(set(facts) - referenced):
        report.warn("orphan", f"{fid} is not referenced by any criterion, cue, must_cover item or differential")
    if llm:
        for a, b, why in contradictions(case, model=model):
            report.warn("contradiction", f"{a} vs {b}: {why}")
    else:
        report.info.append("contradiction check skipped (run with --llm)")
    if not case.reviewed_by_mentor:
        report.warn("review", "reviewed_by_mentor is false")
    return report


def _after_cycles(facts: dict) -> list[list[str]]:
    """Cycles among the facts' `after` lists (self-references are reported on their own)."""
    cycles, state = [], {}  # state: 1 = on the current path, 2 = done

    def visit(fid: str, path: list[str]) -> None:
        state[fid] = 1
        for nxt in facts[fid].after:
            if nxt == fid or nxt not in facts:
                continue
            if state.get(nxt) == 1:
                cycles.append(path[path.index(nxt):] + [nxt])
            elif nxt not in state:
                visit(nxt, path + [nxt])
        state[fid] = 2

    for fid in sorted(facts):
        if fid not in state:
            visit(fid, [fid])
    return cycles


# --------------------------------------------------------------------------------------------------
# Check 7: a second personality has the same clinical content as the case it names
# --------------------------------------------------------------------------------------------------

FACT_CLINICAL = ("section", "text", "amdp", "sensitive")  # the rest of a fact (wording, reveal) may differ


def check_same_case(first: Case, second: Case) -> list[Issue]:
    """`second` names `first` in `same_case_as`. They must agree on diagnosis, criteria, course, risk (except its
    reveal_condition), amdp_findings, defensible_dispositions and every fact's clinical part. The Patient, the wording, the reveal
    conditions, the Cues, must_cover, the explanation and shown_findings may differ."""
    out: list[Issue] = []

    def err(msg: str) -> None:
        out.append(Issue("same_case", msg))

    if second.same_case_as != first.id:
        err(f"{second.id} names {second.same_case_as}, not {first.id}")
    for name, a, b in (("diagnosis", first.diagnosis, second.diagnosis), ("course", first.course, second.course),
                       ("risk", first.risk.model_copy(update={"reveal_condition": ""}),
                        second.risk.model_copy(update={"reveal_condition": ""}))):
        if a != b:
            err(f"{name} differs from {first.id}")
    if first.criteria != second.criteria:
        err(f"criteria differ from {first.id}: "
            + ", ".join(sorted(c for c in first.criteria.keys() | second.criteria.keys()
                               if first.criteria.get(c) != second.criteria.get(c))))
    if first.amdp_findings != second.amdp_findings:
        err(f"amdp_findings differ from {first.id}")
    if first.defensible_dispositions != second.defensible_dispositions:
        err(f"defensible_dispositions differ from {first.id}")
    for fid in sorted(first.facts.keys() - second.facts.keys()):
        err(f"{fid} is missing; {first.id} has it")
    for fid in sorted(second.facts.keys() - first.facts.keys()):
        err(f"{fid} is not in {first.id}")
    for fid in sorted(first.facts.keys() & second.facts.keys()):
        for attr in FACT_CLINICAL:
            if getattr(first.facts[fid], attr) != getattr(second.facts[fid], attr):
                err(f"{fid}: {attr} differs from {first.id}")
    return out


def check_named_case(path: Path, case: Case) -> list[Issue]:
    """For a file with `same_case_as`: load the named case file from the same folder and compare."""
    first_path = path.parent / f"{case.same_case_as}.json"
    try:
        first = Case.model_validate_json(first_path.read_text())
    except (OSError, ValidationError) as e:
        return [Issue("same_case", f"cannot load {first_path}: {e}")]
    return check_same_case(first, case)


# --------------------------------------------------------------------------------------------------
# Check 6: contradictions between facts (LLM)
# --------------------------------------------------------------------------------------------------

CONTRADICTION_PROMPT = """You check a fictional psychiatric training case for internal contradictions.
Below are numbered facts about one patient. List every pair of facts that cannot both be true
(e.g. "does not drink" vs "two beers a day"), including contradictory numbers, dates or durations.
Do not list pairs that are merely different topics or that fit together with a plausible reading.
Answer with JSON only: {"contradictions": [{"a": "<fact id>", "b": "<fact id>", "why": "<one sentence>"}]}

Facts:
"""


def contradictions(case: Case, model: str | None = None) -> list[tuple[str, str, str]]:
    """Ask an LLM (Bedrock, same setup as trainr.judge) for contradicting fact pairs."""
    from ground_truth.llm import complete_json

    text = "\n".join(f"- {fid}: {f.text} (patient says: \"{f.patient_wording}\")" for fid, f in case.facts.items())
    out = complete_json(CONTRADICTION_PROMPT + text, model=model)
    return [(c["a"], c["b"], c.get("why", "")) for c in out.get("contradictions", [])]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--llm", action="store_true", help="also run the LLM contradiction check (needs AWS Bedrock)")
    ap.add_argument("--model", default=None, help="Bedrock model id or alias (default: sonnet)")
    a = ap.parse_args(argv)
    failed = False
    for path in a.files:
        try:
            data = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as e:
            print(f"== {path} ==\n  ERROR   [schema] cannot read JSON: {e}\n-> FAILED")
            failed = True
            continue
        report = validate_case(data, llm=a.llm, model=a.model)
        if report.ok and data.get("same_case_as"):
            report.errors += check_named_case(path, Case.model_validate(data))
        print(report.render())
        failed |= not report.ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
