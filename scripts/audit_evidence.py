"""Blind second-model audit of cited evidence (acceptance bar item 2: ≥ 95% of cited evidence supports its check).

    uv run python scripts/audit_evidence.py data/sessions/<...> [--n 80]

Samples judged checks with a positive finding (done, or for "avoid" checks: happened), shows a different model (Claude Opus 5.5)
only the check and the cited utterances/events, and asks whether they support the finding.
"""

from __future__ import annotations

import argparse
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
import yaml

SCHEMA = {"type": "object", "properties": {"supports": {"type": "string", "enum": ["yes", "partly", "no"]},
                                          "reason": {"type": "string"}}, "required": ["supports", "reason"], "additionalProperties": False}


def items(session: Path) -> list[dict]:
    rep = json.loads((session / "out" / "report.json").read_text())
    tl = json.loads((session / "out" / "timeline.json").read_text())
    case = yaml.safe_load((session / "case.yaml").read_text())
    utts = tl["utterances"]
    line = lambda u: f"{u['id']} {u['speaker'].upper()}: {u['text']}"
    by_id = {}
    for i, u in enumerate(utts):  # each cited student line comes with the line before it, for context
        prev = f"[before: {line(utts[i - 1])}] " if i and u["speaker"] == "student" else ""
        by_id[u["id"]] = prev + line(u)
    by_id |= {e["id"]: f"{e['id']} measured event: {e['type'].replace('_', ' ')} at {e['t_start']:.1f}–{e['t_end']:.1f} s" for e in tl["events"]}
    units = {u_id: f"the patient's cue {u_id}: " + next((line(u) for u in utts if u_id in u.get("cues", [])), "?")
             for c in case.get("cues", []) for u_id in [c["id"]]}
    units |= {a["id"]: f"the expected action {a['id']}: {a['text']}" for a in case.get("expected_actions", [])}
    out = []
    for c in rep["criteria"]:
        for k in c["checks"]:
            if k["judge"] != "llm" or k["status"] not in ("present", "partial") or not k["evidence"]:
                continue
            out.append({"session": rep["session"], "check": k["id"], "unit": k["unit"], "unit_text": units.get(k["unit"]),
                        "negative": k["negative"], "text": k["text"], "status": k["status"],
                        "evidence": [by_id.get(e["id"], e["id"]) for e in k["evidence"]]})
    return out


def audit(client, it: dict) -> dict:
    claim = ("the unwanted behaviour below happened" if it["negative"] else "the student did the behaviour below") + \
            (" (partly)" if it["status"] == "partial" else "")
    prompt = (f"A grader claims that, in a mock psychiatric interview, {claim}:\n\"{it['text']}\"\n"
              + (f"This concerns {it['unit_text']}\n" if it.get("unit_text") else "")
              + "Cited evidence (transcript lines and software-measured events):\n- " + "\n- ".join(it["evidence"])
              + "\n\nDoes the cited evidence by itself support the claim? Answer yes, partly or no, with a short reason.")
    r = client.converse(modelId="us.anthropic.claude-opus-5-5", messages=[{"role": "user", "content": [{"text": prompt}]}],
                        inferenceConfig={"maxTokens": 4000},
                        outputConfig={"textFormat": {"type": "json_schema", "structure": {"jsonSchema": {"schema": json.dumps(SCHEMA), "name": "audit"}}}})
    return {**it, **json.loads("".join(c.get("text", "") for c in r["output"]["message"]["content"]))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("sessions", nargs="+")
    ap.add_argument("--n", type=int, default=80)
    ap.add_argument("--out", default="data/audit-evidence.json")
    a = ap.parse_args()
    pool = [it for s in a.sessions for it in items(Path(s))]
    random.Random(0).shuffle(pool)
    sample = pool[: a.n]
    client = boto3.client("bedrock-runtime", region_name="us-east-1")
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda it: audit(client, it), sample))
    Path(a.out).write_text(json.dumps(res, indent=1))
    n = len(res)
    # a "partly done" finding is supported when the auditor finds the evidence partly or fully supports it
    ok = [r for r in res if r["supports"] == "yes" or (r["status"] == "partial" and r["supports"] == "partly")]
    over = [r for r in res if r["status"] == "present" and r["supports"] == "partly"]
    no = [r for r in res if r["supports"] == "no"]
    print(f"{n} sampled findings: supported {len(ok) / n:.2f}, overstated (present but evidence only partly) {len(over) / n:.2f}, "
          f"not supported {len(no) / n:.2f}")
    for r in over + no:
        print(f"  {r['supports'].upper():6} {r['session']} {r['check']}@{r['unit']}: {r['reason']}")


if __name__ == "__main__":
    main()
