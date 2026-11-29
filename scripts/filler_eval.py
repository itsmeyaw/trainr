"""Score Jev's filler picks against a case's eval set (scenarios/cases/fillers/<case>/eval.yaml).

For each student turn the eval set says which kinds of clips.yaml sound natural before the patient's reply (`ok`).
This asks Jev the live question for that turn (fillers.py's `question()`, with the patient's previous line) together
with the controller's labels, and scores two things:
  - jev: Jev's most likely kind is one of `ok` ("none" counts as "breath": both mean no word)
  - kept: the kind the agent would play, after `never_on`, `min_gap` and `weight` (fillers.py `choose`), is one of
    `ok`; a turn is scored on its own, so a word that just played does not block it. A kind's `p` is not drawn:
    a sigh counts as a sigh.
The misses are printed with Jev's top odds; every turn's answer goes to out/filler-eval/<case>-<time>.json.

Run from agent/ with TYPESAFE_API_KEY set (it calls Jev once per turn, ~0.15 s each):
  uv run python ../scripts/filler_eval.py depression_risk [--cut 2] [--only s05_closed]
--cut drops the last N words of the student's turn, as live: Jev is asked when the student stops speaking, before
the transcript is final.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from typesafe_sdk import AsyncTypeSafeClient  # noqa: E402

from trainr_agent import controller, fillers  # noqa: E402


def same(kind: str | None) -> str:
    """The kind as eval.yaml names it: no sound is a breath, and a sigh of either weight is a sigh."""
    return "breath" if kind in (None, "none") else "sigh" if kind == "deep_sigh" else kind


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--cut", type=int, default=0, help="drop the last N words of each student turn")
    ap.add_argument("--only", default="", help="score only the items whose id starts with this")
    a = ap.parse_args()
    items = yaml.safe_load((fillers.DIR / a.case / "eval.yaml").read_text())["items"]
    items = [it for it in items if it["id"].startswith(a.only)]
    case = yaml.safe_load((ROOT / "scenarios" / "cases" / f"{a.case}.yaml").read_text())
    rows = []
    async with AsyncTypeSafeClient() as client:
        f = fillers.load(a.case, env={"PATIENT_FILLERS": "1"}, client=client)
        kinds = {k.id for k in f.kinds} | {"none"}
        if bad := {k for it in items for k in it["ok"]} - kinds - {"breath"}:
            raise SystemExit(f"eval.yaml names kinds clips.yaml lacks: {sorted(bad)}")
        for it in items:
            words = it["student"].split()
            text = " ".join(words[:len(words) - a.cut] if a.cut else words)
            t0 = time.perf_counter()
            d = await client.system_one(model=fillers.MODEL, questions={**controller.questions(), "filler": f.question()},
                                        state=f'Psychiatric consultation. The patient last said: "{it["patient_before"]}"'
                                              f'\nThe student now says: "{text}"')
            ms = round((time.perf_counter() - t0) * 1000)
            answer = dict(d.choices["filler"].probabilities)
            labels = {k: round(x.noul, 3) for k, x in d.nouls.items()}
            m = f.moment(case, controller.State(), None, labels, text)
            f._picks, f._kind_at, f.last = 0, {}, None  # each turn on its own
            kept = f.choose(m, answer, f.allowed(m))
            top = max(answer, key=answer.get)
            rows.append({"id": it["id"], "ok": it["ok"], "jev": same(top), "kept": same(kept), "ms": ms,
                         "odds": dict(sorted(((k, round(v, 3)) for k, v in answer.items()), key=lambda x: -x[1])),
                         "labels": sorted(k for k, v in labels.items() if v >= controller.THRESHOLD),
                         "student": text, "reply": it["reply"]})
    n = len(rows)
    jev = sum(r["jev"] in r["ok"] for r in rows)
    kept = sum(r["kept"] in r["ok"] for r in rows)
    words = [r for r in rows if set(r["ok"]) - {"breath", "sigh"}]  # turns where a word may come
    print(f"\n{a.case}: {n} turns{f', last {a.cut} words cut' if a.cut else ''}")
    print(f"  jev  (Jev's top kind is ok):        {jev}/{n} = {jev / n:.0%}")
    print(f"  kept (what the agent would play):   {kept}/{n} = {kept / n:.0%}")
    if words:
        w = sum(r["kept"] in r["ok"] for r in words)
        spoken = sum(r["kept"] not in ("breath", "sigh") for r in words)
        print(f"  on {len(words)} turns that allow a word: right {w / len(words):.0%}, a word played {spoken / len(words):.0%}")
    print(f"  Jev {sorted(r['ms'] for r in rows)[n // 2]} ms median")
    print("  played:", dict(Counter(r["kept"] for r in rows).most_common()))
    misses = [r for r in rows if r["kept"] not in r["ok"]]
    print(f"\nmisses ({len(misses)}):")
    for r in misses:
        odds = ", ".join(f"{k} {v:.2f}" for k, v in list(r["odds"].items())[:3])
        print(f"  {r['id']:26s} kept {r['kept']:9s} ok {'/'.join(r['ok']):28s} | {odds}")
        print(f"      S: {r['student'][-110:]}")
        print(f"      R: {r['reply'][:110]}")
    out = ROOT / "out" / "filler-eval"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{a.case}-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps({"case": a.case, "cut": a.cut, "model": fillers.MODEL, "rows": rows}, indent=1))
    print(f"\n{path.relative_to(ROOT)}")


if __name__ == "__main__":
    if not os.environ.get("TYPESAFE_API_KEY"):
        raise SystemExit("set TYPESAFE_API_KEY (it is in .env)")
    asyncio.run(main())
