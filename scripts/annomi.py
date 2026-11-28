"""Known-groups check on real, expert-coded counselling transcripts: AnnoMI (public domain; 133 motivational-interviewing
demonstrations, 110 rated high-quality and 23 low-quality, every therapist utterance coded as question (open/closed),
reflection or input).

    uv run python scripts/annomi.py build          # all low-quality transcripts + length-matched high-quality ones
    uv run trainr eval data/sessions/annomi-* --criteria L1,L2,L3,E2 --out data/eval-annomi.json
    uv run python scripts/annomi.py report

Transcript-only sessions: tests the verbal checks against human codes, not voice or video.
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "annomi"
SESS = ROOT / "data" / "sessions"
MAX_UTTS = 150


def _secs(ts: str) -> float:
    h, m, s = (int(x) for x in ts.split(":"))
    return h * 3600 + m * 60 + s


def build() -> None:
    simple = defaultdict(list)
    for r in csv.DictReader(open(DATA / "AnnoMI-simple.csv")):
        simple[r["transcript_id"]].append(r)
    subtype: dict[tuple[str, str], str] = {}
    for r in csv.DictReader(open(DATA / "AnnoMI-full.csv")):  # first annotation per utterance
        subtype.setdefault((r["transcript_id"], r["utterance_id"]), r["question_subtype"])
    low = [t for t, v in simple.items() if v[0]["mi_quality"] == "low"]
    high = sorted((t for t, v in simple.items() if v[0]["mi_quality"] == "high"), key=lambda t: len(simple[t]))
    picked_high = []
    for t in sorted(low, key=lambda t: len(simple[t])):  # length-matched high-quality partner for each low-quality one
        best = min((h for h in high if h not in picked_high), key=lambda h: abs(min(len(simple[h]), MAX_UTTS) - min(len(simple[t]), MAX_UTTS)))
        picked_high.append(best)
    for tid in low + picked_high:
        rows = sorted(simple[tid], key=lambda r: int(r["utterance_id"]))[:MAX_UTTS]
        times = [_secs(r["timestamp"]) for r in rows]
        stu, pat = [], []
        for i, r in enumerate(rows):
            t0 = float(times[i])
            t1 = max(t0 + 0.5, (times[i + 1] - 0.3) if i + 1 < len(rows) else t0 + 3)
            u = {"t_start": t0, "t_end": t1, "text": r["utterance_text"]}
            (stu if r["interlocutor"] == "therapist" else pat).append(u)
        ther = [r for r in rows if r["interlocutor"] == "therapist"]
        qs = [subtype.get((tid, r["utterance_id"]), "n/a") for r in ther if r["main_therapist_behaviour"] == "question"]
        s = SESS / f"annomi-{int(tid):03d}"
        if s.exists():
            shutil.rmtree(s)
        s.mkdir(parents=True)
        (s / "student_transcript.json").write_text(json.dumps({"utterances": stu}, indent=1))
        (s / "patient_log.json").write_text(json.dumps({"utterances": [{"id": f"P{i:03d}", **u} for i, u in enumerate(pat, 1)]}, indent=1))
        (s / "case.yaml").write_text(
            f"id: counselling_mi\ntitle: \"Counselling demonstration (AnnoMI, transcript only): {rows[0]['topic']}\"\n"
            "tags: [counselling]\nsetting: Motivational-interviewing demonstration video, transcript only.\ncues: []\nexpected_actions: []\n")
        (s / "manifest.json").write_text(json.dumps({"session_id": s.name, "scenario": "counselling_mi", "recorder": "AnnoMI"}))
        (s / "reference.json").write_text(json.dumps({
            "mi_quality": rows[0]["mi_quality"], "therapist_utterances": len(ther),
            "reflections": sum(r["main_therapist_behaviour"] == "reflection" for r in ther),
            "questions": len(qs), "open_questions": qs.count("open"), "closed_questions": qs.count("closed")}, indent=1))
    print(f"built {len(low)} low- and {len(picked_high)} high-quality sessions")


def _auc(pos: list[float], neg: list[float]) -> float:
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def _spearman(x: list[float], y: list[float]) -> float:
    rx, ry = (np.argsort(np.argsort(v)) for v in (np.array(x), np.array(y)))
    return float(np.corrcoef(rx, ry)[0, 1])


def _kappa(a: list[bool], b: list[bool]) -> float:
    a, b = np.array(a), np.array(b)
    po = (a == b).mean()
    pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
    return float((po - pe) / (1 - pe)) if pe < 1 else 1.0


def report() -> None:
    rows = []
    for s in sorted(SESS.glob("annomi-*")):
        if not (s / "out" / "report.json").exists():
            continue
        ref = json.loads((s / "reference.json").read_text())
        rep = json.loads((s / "out" / "report.json").read_text())
        lv = {c["id"]: c["level"] for c in rep["criteria"]}
        st = {k["id"]: k["status"] for c in rep["criteria"] for k in c["checks"]}
        rows.append({"session": s.name, **ref, "L1": lv.get("L1"), "L2": lv.get("L2"), "L3": lv.get("L3"), "E2": lv.get("E2"),
                     "reflect": st.get("L2.reflect"), "open": st.get("L1.open")})
    hi = [r for r in rows if r["mi_quality"] == "high"]
    lo = [r for r in rows if r["mi_quality"] == "low"]
    print(f"{len(rows)} sessions ({len(hi)} high-, {len(lo)} low-quality)")
    print("Known groups (AUC: chance 0.5; the share of high/low pairs where the high-quality session scored higher):")
    for k in ("L1", "L3", "E2"):
        h = [r[k] for r in hi if r[k] is not None]
        l_ = [r[k] for r in lo if r[k] is not None]
        if h and l_:
            print(f"  {k}: AUC {_auc(h, l_):.2f}   mean level high {np.mean(h):.2f} vs low {np.mean(l_):.2f}")
    mean = lambda r: np.mean([r[k] for k in ("L1", "L3", "E2") if r[k] is not None])
    print(f"  mean of L1/L3/E2: AUC {_auc([mean(r) for r in hi], [mean(r) for r in lo]):.2f}")
    credit = {"present": 1.0, "partial": 0.5, "absent": 0.0}
    for chk, field, share_of in (("reflect", "reflections", "therapist_utterances"), ("open", "open_questions", "questions")):
        ok = [r for r in rows if r[chk] in credit and r[share_of]]
        h = [credit[r[chk]] for r in ok if r["mi_quality"] == "high"]
        l_ = [credit[r[chk]] for r in ok if r["mi_quality"] == "low"]
        human = [r[field] >= 2 for r in ok]
        ours = [r[chk] in ("present", "partial") for r in ok]
        rho = _spearman([credit[r[chk]] for r in ok], [r[field] / r[share_of] for r in ok])
        print(f"{chk}: known-groups AUC {_auc(h, l_):.2f}; vs human code (≥ 2): agreement {np.mean(np.array(human) == np.array(ours)):.2f}, "
              f"kappa {_kappa(human, ours):.2f}; Spearman with human {field}/{share_of} {rho:.2f} (n={len(ok)})")
    (ROOT / "data" / "annomi-report.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    build() if sys.argv[1] == "build" else report()
