"""Stage A: an LLM marks each observable check, citing utterance/event ids. Several runs, then a majority vote."""

from __future__ import annotations

import json
import random
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from . import verify
from .score import applicable

MODELS = {
    "sonnet": "us.anthropic.claude-sonnet-5-5",
    "opus": "us.anthropic.claude-opus-5-5",
    "haiku": "us.anthropic.claude-haiku-5-5",
    "gpt": "us.openai.gpt-6.2-sol",
}
STATUSES = ["present", "partial", "absent", "not_observable"]

RULES = """You are an assessor of observable communication behaviour in a recorded mock psychiatric interview.
A medical student (STUDENT) interviews an AI-simulated patient (PATIENT) over a video call. You receive the transcript,
behaviour events measured by software from the student's audio and video, and the scenario's case file.

Rules:
1. Use only the material provided. Support every status with evidence: cite utterance ids (U###) and event ids (E###).
2. A quote must be copied exactly from the cited utterance, at most 25 words. For events, quote the event description.
3. Describe behaviour only: what the student said or did, and when. Never state or guess the student's feelings,
   intentions, attitude, interest or attention. Write "looked down for 4 s", not "was distracted"; "said 'that sounds hard'",
   not "was caring".
4. Status: present = clearly done; partial = done incompletely, or less often than the situation called for;
   absent = not done although there was an opportunity; not_observable = no opportunity arose, or the material cannot show it.
   A check that names several elements is present only when every element is shown; otherwise it is partial.
5. For a NEGATIVE check, present means the unwanted behaviour occurred.
6. Do not give credit for generic phrases that are not linked to what the patient said, or for length.
7. The transcript comes from speech recognition and may contain small errors; judge what was meant.
8. For absent, cite the patient utterance that gave the opportunity and the student's reply, if there is one.
9. Refer to "the student" and "the patient"; do not use he, she or names for the student."""

SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "check": {"type": "string"},
                    "unit": {"type": "string"},
                    "status": {"type": "string", "enum": STATUSES},
                    "evidence": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"id": {"type": "string"}, "quote": {"type": "string"}},
                            "required": ["id", "quote"],
                            "additionalProperties": False,
                        },
                    },
                    "note": {"type": "string"},
                },
                "required": ["check", "unit", "status", "evidence", "note"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}


@dataclass
class Unit:
    id: str  # "interview", a cue id, or an action id
    text: str  # what the unit is, for the prompt
    t_start: float | None = None  # cue time window start (patient utterance start)
    reply_window: tuple[float, float] | None = None


def case_text(case: dict) -> str:
    lines = [f"## Case file: {case.get('title', case.get('id'))}"]
    for k in ("setting", "presenting_complaint", "background"):
        if case.get(k):
            lines.append(f"{k.replace('_', ' ').capitalize()}: {case[k]}")
    if case.get("cues"):
        lines.append("Planted cues (the patient is scripted to raise these):")
        for c in case["cues"]:
            only = c.get("when", {}).get("student")
            lines.append(f"- {c['id']} ({c.get('type', 'emotional')}): \"{c.get('patient_line', c.get('text', ''))}\" — expected: {'; '.join(c.get('expected', []))}"
                         + (f" (said only if the student's slips add up: {', '.join(only)})" if only else ""))
    if case.get("expected_actions"):
        lines.append("Expected student actions for this case:")
        for a in case["expected_actions"]:
            lines.append(f"- {a['id']}: {a['text']}")
    return "\n".join(lines)


def units_for(crit: dict, case: dict, tl: dict) -> list[Unit]:
    kind = crit.get("unit", "interview")
    if kind == "cue":
        types = set(crit.get("cue_types", []))
        out = []
        for c in case.get("cues", []):
            if c.get("type", "emotional") not in types:
                continue
            u = next((x for x in tl["utterances"] if c["id"] in x.get("cues", [])), None)
            if u is None:
                continue  # the cue never reached the student (e.g. the interview ended first)
            # a live patient may give the cue in answer to the student's direct question: that question counts too.
            # Not for a moment (`when.student`): the turn before it is the slip it reacts to, not the response.
            asked = None if c.get("when", {}).get("student") else next(
                (x for x in reversed(tl["utterances"]) if x["speaker"] == "student" and x["t_end"] <= u["t_start"]
                 and u["t_start"] - x["t_end"] <= 5), None)
            start = asked["t_start"] if asked else u["t_start"]
            out.append(Unit(c["id"], f"{c['id']}: patient {u['id']} \"{u['text']}\"", u["t_start"], (start, u["t_end"] + 90)))
        return out
    if kind == "action":
        return [Unit(a["id"], f"{a['id']}: {a['text']}") for a in case.get("expected_actions", []) if not a.get("covered_by")]
    return [Unit("interview", "the whole interview")]


def criterion_prompt(crit: dict, units: list[Unit]) -> str:
    lines = [f"## Criterion {crit['id']}: {crit['name']}", "Checks:"]
    for ind in crit["indicators"]:
        if ind.get("judge") == "llm":
            neg = " [NEGATIVE]" if ind.get("polarity", 1) < 0 else ""
            lines.append(f"- {ind['id']}{neg}: {ind['text']}")
    if units[0].id == "interview":
        lines.append("Unit: assess each check once, for the whole interview (unit = \"interview\").")
    else:
        lines.append("Units: assess each check separately for each unit below (unit = its id):")
        lines += [f"- {u.text}" for u in units]
    lines.append("Level descriptions, for context: " + " | ".join(f"{k}: {v}" for k, v in crit["anchors"].items()))
    lines.append("Return one result per check and unit, with status, evidence and a short behavioural note (≤ 30 words).")
    return "\n".join(lines)


def _call(client, model: str, system: list, prompt: str, feedback: str | None = None, schema: dict = SCHEMA) -> tuple[dict, dict]:
    msgs = [{"role": "user", "content": [{"text": prompt}]}]
    if feedback:
        msgs[0]["content"].append({"text": feedback})
    fmt = {"textFormat": {"type": "json_schema", "structure": {"jsonSchema": {"schema": json.dumps(schema), "name": "checks"}}}}
    for attempt in range(8):
        try:
            r = client.converse(modelId=model, system=system, messages=msgs, inferenceConfig={"maxTokens": 8000}, outputConfig=fmt)
            text = "".join(c.get("text", "") for c in r["output"]["message"]["content"])
            return json.loads(text), {k: v for k, v in r["usage"].items() if isinstance(v, (int, float))}
        except client.exceptions.ThrottlingException:
            time.sleep(min(30, 2 ** attempt) + random.random())
    raise RuntimeError("Bedrock throttled repeatedly")


def run_criterion(client, model: str, system: list, crit: dict, units: list[Unit], tl: dict) -> dict:
    """One run: call, verify in code, retry once with the failures."""
    prompt = criterion_prompt(crit, units)
    raw, usage = _call(client, model, system, prompt)
    checked, problems = verify.check(raw, crit, units, tl)
    if problems:
        fb = "Some of your answer failed verification. Fix these and return the complete answer again:\n- " + "\n- ".join(problems[:20])
        raw2, usage2 = _call(client, model, system, prompt, fb)
        checked, problems = verify.check(raw2, crit, units, tl)
        usage = {k: usage.get(k, 0) + usage2.get(k, 0) for k in set(usage) | set(usage2)}
    return {"results": checked, "problems": problems, "usage": usage}


def assess(tl: dict, case: dict, rubric: dict, timeline_text: str, model: str = "sonnet", runs: int = 3, workers: int = 8) -> dict:
    """Run every LLM criterion `runs` times and take the majority per check and unit."""
    import boto3

    client = boto3.client("bedrock-runtime", region_name="us-east-1")
    model_id = MODELS.get(model, model)
    system = [{"text": RULES}, {"text": case_text(case) + "\n\n" + timeline_text}, {"cachePoint": {"type": "default"}}]
    jobs = []
    for crit in rubric["criteria"]:
        if not any(i.get("judge") == "llm" for i in crit["indicators"]) or not applicable(crit, case, tl):
            continue
        units = units_for(crit, case, tl)
        if units:
            jobs += [(crit, units, k) for k in range(runs)]
    out: dict[str, dict] = {}
    if not jobs:
        return out
    first = jobs[0]  # warm the prompt cache before the parallel calls
    results = {(first[0]["id"], first[2]): run_criterion(client, model_id, system, first[0], first[1], tl)}
    with ThreadPoolExecutor(workers) as pool:
        futs = {(c["id"], k): pool.submit(run_criterion, client, model_id, system, c, u, tl) for c, u, k in jobs[1:]}
        results.update({key: f.result() for key, f in futs.items()})
    for crit in rubric["criteria"]:
        runs_c = [results[(crit["id"], k)] for k in range(runs) if (crit["id"], k) in results]
        if runs_c:
            out[crit["id"]] = majority(crit, runs_c)
    return out


CREDIT = {"present": 1.0, "partial": 0.5, "absent": 0.0}


def consensus(statuses: list[str]) -> str:
    """Ordinal consensus of several runs: the median of present (1) / partial (.5) / absent (0).

    Abstains ('unverified') when two judgeable runs flatly disagree; 'not_observable' when most runs could not judge.
    """
    nums = sorted(CREDIT[s] for s in statuses if s in CREDIT)
    if len(nums) * 2 < len(statuses):
        others = [s for s in statuses if s not in CREDIT]
        return "not_observable" if others.count("not_observable") >= others.count("unverified") else "unverified"
    if len(nums) == 2 and nums[1] - nums[0] == 1:
        return "unverified"
    mid = len(nums) // 2
    m = nums[mid] if len(nums) % 2 else (nums[mid - 1] + nums[mid]) / 2
    return "present" if m == 1 else "absent" if m == 0 else "partial"


def majority(crit: dict, runs: list[dict]) -> dict:
    """Per (check, unit): the consensus status of the runs, with the evidence of the runs that agree with it."""
    keys = {(r["check"], r["unit"]) for run in runs for r in run["results"]}
    merged = []
    for check, unit in sorted(keys):
        votes = [next((r for r in run["results"] if r["check"] == check and r["unit"] == unit), None) for run in runs]
        statuses = [v["status"] if v else "unverified" for v in votes]
        status = consensus(statuses)
        agree = [v for v in votes if v and v["status"] == status] or [v for v in votes if v and v["status"] in CREDIT]
        ev, seen = [], set()
        for v in agree:
            for e in v["evidence"]:
                if e["id"] not in seen:
                    seen.add(e["id"])
                    ev.append(e)
        merged.append({"check": check, "unit": unit, "status": status, "votes": statuses,
                       "evidence": ev[:6], "note": agree[0]["note"] if agree else ""})
    usage = Counter()
    for run in runs:
        usage.update(run["usage"])
    return {"results": merged, "problems": [p for run in runs for p in run["problems"]], "usage": dict(usage)}
