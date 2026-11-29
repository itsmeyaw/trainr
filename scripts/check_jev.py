"""Check Jev's labels against agent/tests/jev_turns.yaml. Each turn is asked --runs times; a check holds only if it
holds in every run, since the live agent acts on a single call. Labels count as in the live agent:
controller.counted(), and controller.stacks_questions() for stacked_questions. Run it after changing a question's
wording, the threshold or the model. Dev tool; costs one Jev call per turn and run.

    set -a; . ./.env; set +a; agent/.venv/bin/python scripts/check_jev.py [--runs 3]

Prints every turn with a check that failed in some run, then totals and the call time. Exits 1 if any did.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

import yaml
from typesafe_sdk import AsyncTypeSafeClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
from trainr_agent import controller  # noqa: E402


async def label(client: AsyncTypeSafeClient, sem: asyncio.Semaphore, turn: dict) -> tuple[dict[str, float], float]:
    async with sem:
        t0 = time.perf_counter()
        d = await client.system_one(model=controller.MODEL, questions=controller.questions(),
                                    state=controller.situation(turn["patient"], turn["student"]))
        return {k: a.noul for k, a in d.nouls.items()}, (time.perf_counter() - t0) * 1000


def live(labels: dict[str, float], text: str) -> set[str]:
    """What the live agent acts on for one call."""
    hit = controller.counted(labels) - {"stacked_questions"}
    return hit | ({"stacked_questions"} if controller.stacks_questions(labels, text) else set())


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=int, default=3)
    a = p.parse_args()
    turns = yaml.safe_load((ROOT / "agent" / "tests" / "jev_turns.yaml").read_text())
    client, sem = AsyncTypeSafeClient(), asyncio.Semaphore(8)
    got = await asyncio.gather(*(label(client, sem, turn) for turn in turns for _ in range(a.runs)))
    ms = sorted(t for _, t in got)
    wrong = checks = 0
    for i, turn in enumerate(turns):
        runs = [labels for labels, _ in got[i * a.runs:(i + 1) * a.runs]]
        hits = [live(r, turn["student"]) for r in runs]
        bad = [(k, "missed", sum(k not in h for h in hits)) for k in turn.get("want", [])]
        bad += [(k, "wrongly", sum(k in h for h in hits)) for k in turn.get("never", [])]
        checks += len(bad)
        bad = [b for b in bad if b[2]]
        if bad:
            wrong += len(bad)
            asks = ", ".join(f"{r.get('asks_patient', 0):.2f}" for r in runs)
            print(f'✗ "{turn["student"][:90]}"  asks_patient {asks}')
            for k, how, n in bad:
                print(f"    {how} {k} in {n}/{a.runs} runs: " + ", ".join(f"{r.get(k, 0):.2f}" for r in runs))
    print(f"{checks - wrong}/{checks} checks held in all {a.runs} runs, {len(turns)} turns; "
          f"call median {ms[len(ms) // 2]:.0f} ms, slowest {ms[-1]:.0f} ms")
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    asyncio.run(main())
