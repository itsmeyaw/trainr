"""Agreement with human raters, for the rated pilot (docs/design.md, acceptance bar item 3).

ratings.csv columns: session, criterion, rater, level   (level 1–5; leave blank when the rater marks it not applicable)
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np


def qwk(a: list[int], b: list[int], k: int = 5) -> float | None:
    """Quadratic-weighted Cohen's kappa for levels 1..k."""
    if len(a) < 2:
        return None
    o = np.zeros((k, k))
    for x, y in zip(a, b):
        o[x - 1, y - 1] += 1
    w = np.array([[(i - j) ** 2 / (k - 1) ** 2 for j in range(k)] for i in range(k)])
    e = np.outer(o.sum(1), o.sum(0)) / o.sum()
    den = (w * e).sum()
    return float(1 - (w * o).sum() / den) if den else None


def icc21(y: np.ndarray) -> float | None:
    """ICC(2,1): two-way random effects, absolute agreement, single measure (subjects × raters)."""
    n, k = y.shape
    if n < 3 or k < 2:
        return None
    g = y.mean()
    msr = k * ((y.mean(1) - g) ** 2).sum() / (n - 1)
    msc = n * ((y.mean(0) - g) ** 2).sum() / (k - 1)
    mse = ((y - y.mean(1, keepdims=True) - y.mean(0, keepdims=True) + g) ** 2).sum() / ((n - 1) * (k - 1))
    den = msr + (k - 1) * mse + k * (msc - mse) / n
    return float((msr - mse) / den) if den else None


def _boot(fn, n: int, reps: int = 1000, seed: int = 0) -> tuple[float, float] | None:
    rng = np.random.default_rng(seed)
    vals = [v for v in (fn(rng.integers(0, n, n)) for _ in range(reps)) if v is not None]
    return (round(float(np.percentile(vals, 2.5)), 2), round(float(np.percentile(vals, 97.5)), 2)) if vals else None


def agreement(ratings_csv: Path, session_dirs: list[Path]) -> dict:
    human: dict[tuple[str, str], dict[str, int]] = defaultdict(dict)
    for r in csv.DictReader(open(ratings_csv)):
        if r["level"].strip():
            human[(r["session"], r["criterion"])][r["rater"]] = int(r["level"])
    ai = {}
    for d in session_dirs:
        rep = json.loads((d / "out" / "report.json").read_text())
        for c in rep["criteria"]:
            if c["level"] is not None:
                ai[(rep["session"], c["id"])] = c["level"]
    out = {}
    for crit in sorted({k[1] for k in human}):
        keys = [k for k in human if k[1] == crit and k in ai and len(human[k]) >= 2]
        if len(keys) < 3:
            continue
        cons = [int(np.round(np.median(list(human[k].values())))) for k in keys]
        mine = [ai[k] for k in keys]
        raters = sorted({r for k in keys for r in human[k]})
        pair_kappas = []
        for r1, r2 in combinations(raters, 2):
            both = [k for k in keys if r1 in human[k] and r2 in human[k]]
            v = qwk([human[k][r1] for k in both], [human[k][r2] for k in both])
            if v is not None:
                pair_kappas.append(v)
        ai_k = qwk(mine, cons)
        hh = float(np.mean(pair_kappas)) if pair_kappas else None
        diff = np.array(mine) - np.array(cons)
        sd = np.std(np.concatenate([mine, cons]), ddof=1)
        target = 0.70 if hh is None or hh >= 0.70 else 0.60
        out[crit] = {
            "n": len(keys), "qwk_ai_vs_consensus": round(ai_k, 2) if ai_k is not None else None,
            "qwk_ci95": _boot(lambda idx: qwk([mine[i] for i in idx], [cons[i] for i in idx]), len(keys)),
            "qwk_rater_rater": round(hh, 2) if hh is not None else None,
            "icc21_ai_consensus": (lambda v: round(v, 2) if v is not None else None)(icc21(np.array([mine, cons], float).T)),
            "exact": round(float((diff == 0).mean()), 2), "within1": round(float((abs(diff) <= 1).mean()), 2),
            "off_by_2plus": round(float((abs(diff) >= 2).mean()), 2), "smd": round(float(diff.mean() / sd), 2) if sd else 0.0,
            "pass": bool(ai_k is not None and ai_k >= target and (hh is None or hh - ai_k <= 0.10) and (abs(diff) >= 2).mean() <= 0.05),
        }
    return out


def rating_sheet(session_dirs: list[Path], raters: list[str], rubric: dict, out: Path) -> None:
    """Blank sheet: one row per session × criterion × rater."""
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["session", "criterion", "criterion_name", "rater", "level"])
        for d in session_dirs:
            sid = json.loads((d / "manifest.json").read_text()).get("session_id", d.name) if (d / "manifest.json").exists() else d.name
            for c in rubric["criteria"]:
                for r in raters:
                    w.writerow([sid, c["id"], c["name"], r, ""])
