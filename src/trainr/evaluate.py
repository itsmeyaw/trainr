"""Accuracy against labels: planted-behaviour detection, check statuses, levels, stability, abstention, wording."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from . import verify

VIDEO_TYPES = {"smile", "gaze_down", "gaze_notes", "lean_in", "nod", "head_shake", "gaze_side"}
PRICE = {  # USD per million tokens (us-east-1, docs/research/04): input, output, cache read, cache write
    "sonnet": (2.0, 10.0, 0.10, 2.5), "opus": (4.0, 20.0, 0.20, 5.0), "haiku": (0.10, 0.50, 0.01, 0.125), "gpt": (2.0, 10.0, 0.10, 2.0),
}


def _sign(status: str) -> int:
    return 1 if status in ("present", "partial") else -1 if status == "absent" else 0


def detection(planted: list[dict], events: list[dict]) -> dict[str, dict]:
    """Per behaviour type: TP, FN, FP and onset errors. Tolerance 0.5 s for video behaviours, 1 s for speech."""
    out: dict[str, dict] = defaultdict(lambda: {"tp": 0, "fn": 0, "fp": 0, "onset_err": []})
    types = {d: p["behaviour"] for p in planted for d in p["detect"]}
    used: set[str] = set()
    for p in planted:
        tol = 0.5 if p["behaviour"] in VIDEO_TYPES else 1.0
        hits = [e for e in events if e["type"] in p["detect"] and e["t_start"] < p["t_end"] + tol and e["t_end"] > p["t_start"] - tol]
        r = out[p["behaviour"]]
        if hits:
            r["tp"] += 1
            best = min(hits, key=lambda e: abs(e["t_start"] - p["t_start"]))
            r["onset_err"].append(round(abs(best["t_start"] - p["t_start"]), 2))
            used.update(e["id"] for e in hits)
        else:
            r["fn"] += 1
    for e in events:
        if e["type"] in types and e["id"] not in used:
            out[types[e["type"]]]["fp"] += 1
    return dict(out)


def checks_vs_labels(rep: dict, expected: dict[str, str]) -> list[dict]:
    got = {(k["id"], k["unit"]): k["status"] for c in rep["criteria"] for k in c["checks"]}
    rows = []
    for key, exp in expected.items():
        check, _, unit = key.partition("@")
        st = got.get((check, unit or "interview"), "missing")
        rows.append({"check": key, "expected": exp, "got": st, "correct": _sign(st) == _sign(exp) and _sign(st) != 0,
                     "abstained": _sign(st) == 0})
    return rows


def levels_vs_labels(rep: dict, expected: dict) -> list[dict]:
    got = {c["id"]: c["level"] for c in rep["criteria"]}
    rows = []
    for cid, exp in expected.items():
        lo, hi = (exp, exp) if isinstance(exp, int) else (min(exp), max(exp))
        lv = got.get(cid)
        rows.append({"criterion": cid, "expected": exp, "got": lv,
                     "within": lv is not None and lo <= lv <= hi, "within1": lv is not None and lo - 1 <= lv <= hi + 1})
    return rows


def wording(rep: dict) -> list[str]:
    texts = [k["note"] for c in rep["criteria"] for k in c["checks"]] + [c.get("next_step") or "" for c in rep["criteria"]]
    return [hit for t in texts for hit in verify.emotion_claims(t)]


def cost(usage: dict, model: str) -> float:
    pi, po, pr, pw = PRICE.get(model, PRICE["sonnet"])
    return round((usage.get("inputTokens", 0) * pi + usage.get("outputTokens", 0) * po
                  + usage.get("cacheReadInputTokens", 0) * pr + usage.get("cacheWriteInputTokens", 0) * pw) / 1e6, 3)


def run(paths: list[str], model: str, runs: int, reruns: int, jobs: int = 1, criteria: list[str] | None = None) -> dict:
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max(1, jobs)) as pool:
        sessions = list(pool.map(lambda p: _session(Path(p), model, runs, reruns, criteria), sorted(paths)))
    return summarise(sessions)


def _session(root: Path, model: str, runs: int, reruns: int, criteria: list[str] | None = None) -> dict:
    from .cli import score_session

    labels = json.loads((root / "labels.json").read_text()) if (root / "labels.json").exists() else {}
    rep = score_session(root, model, runs, criteria=criteria)
    tl = json.loads((root / "out" / "timeline.json").read_text())
    judged = {k: v for k, v in json.loads((root / "out" / f"judge-{model}.json").read_text()).items() if not k.startswith("_")}
    n_results = sum(len(v["results"]) for v in judged.values())
    reps = [rep] + [score_session(root, model, runs, tag=f"-rerun{k + 1}", criteria=criteria) for k in range(reruns)]
    lv = [{c["id"]: c["level"] for c in r["criteria"]} for r in reps]
    stable = [all(x[c] == lv[0][c] for x in lv) for c in lv[0]]
    swing = max((max(v) - min(v) for c in lv[0] if (v := [x[c] for x in lv if x[c] is not None])), default=0)
    return {
        "session": rep["session"], "version": labels.get("version"), "grade": rep["grade"], "overall": rep["overall"],
        "detection": detection(labels.get("planted", []), tl["events"]),
        "checks": checks_vs_labels(rep, labels.get("checks", {})),
        "levels": levels_vs_labels(rep, labels.get("levels", {})),
        "abstained": rep["abstained"], "wording": sum(len(wording(r)) for r in reps),
        "first_pass_problems": sum(len(v["problems"]) for v in judged.values()),
        "unverified": sum(1 for v in judged.values() for r in v["results"] if r["status"] == "unverified"),
        "llm_results": n_results, "stable_share": round(sum(stable) / len(stable), 2) if reruns else None,
        "max_swing": swing if reruns else None, "cost_usd": cost(rep["usage"], model),
    }


def summarise(sessions: list[dict]) -> dict:
    det: dict[str, dict] = defaultdict(lambda: {"tp": 0, "fn": 0, "fp": 0, "onset_err": []})
    for s in sessions:
        for k, v in s["detection"].items():
            for f in ("tp", "fn", "fp"):
                det[k][f] += v[f]
            det[k]["onset_err"] += v["onset_err"]
    for v in det.values():
        p = v["tp"] / (v["tp"] + v["fp"]) if v["tp"] + v["fp"] else None
        r = v["tp"] / (v["tp"] + v["fn"]) if v["tp"] + v["fn"] else None
        v.update(precision=round(p, 2) if p is not None else None, recall=round(r, 2) if r is not None else None,
                 f1=round(2 * p * r / (p + r), 2) if p and r else 0.0,
                 onset_err_max=max(v["onset_err"]) if v["onset_err"] else None)
    checks = [c for s in sessions for c in s["checks"]]
    levels = [lv for s in sessions for lv in s["levels"]]
    ok = lambda xs, k: round(sum(x[k] for x in xs) / len(xs), 2) if xs else None
    stab = [s["stable_share"] for s in sessions if s["stable_share"] is not None]
    return {
        "sessions": sessions,
        "detection": dict(det),
        "check_accuracy": ok(checks, "correct"), "check_abstained": ok(checks, "abstained"), "n_checks": len(checks),
        "level_exact": ok(levels, "within"), "level_within1": ok(levels, "within1"), "n_levels": len(levels),
        "abstained_mean": round(sum(s["abstained"] for s in sessions) / len(sessions), 2) if sessions else None,
        "wording_violations": sum(s["wording"] for s in sessions),
        "unverified_share": round(sum(s["unverified"] for s in sessions) / max(1, sum(s["llm_results"] for s in sessions)), 3),
        "stable_share_mean": round(sum(stab) / len(stab), 2) if stab else None,
        "max_swing": max((s["max_swing"] or 0) for s in sessions) if stab else None,
        "cost_usd_mean": round(sum(s["cost_usd"] for s in sessions) / len(sessions), 3) if sessions else None,
    }


def print_summary(s: dict) -> None:
    print("Detection of planted behaviours (target F1 ≥ 0.80):")
    for k, v in sorted(s["detection"].items()):
        print(f"  {k:20} P {v['precision']}  R {v['recall']}  F1 {v['f1']}  (tp {v['tp']}, fn {v['fn']}, fp {v['fp']}; onset err max {v['onset_err_max']} s)")
    print(f"Check statuses vs script: accuracy {s['check_accuracy']} on {s['n_checks']} checks; abstained {s['check_abstained']}")
    print(f"Criterion levels vs script: exact {s['level_exact']}, within ±1 {s['level_within1']} ({s['n_levels']} levels)")
    print(f"Abstained criteria (target ≤ 0.10): {s['abstained_mean']}; unverified checks {s['unverified_share']}")
    print(f"Stability (target ≥ 0.90 identical, no 2-point swing): {s['stable_share_mean']}, max swing {s['max_swing']}")
    print(f"Emotion/attention wording in reports (target 0): {s['wording_violations']}")
    print(f"Judge cost per session: ${s['cost_usd_mean']}")
    for x in s["sessions"]:
        print(f"  {x['session']:24} {x['version'] or '':7} grade {x['grade']} ({x['overall']})")
