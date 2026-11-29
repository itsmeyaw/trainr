"""Score the face's reaction to each student turn against agent/tests/avatar_reactions.yaml.

The agent asks Jev avatar.REACTION in the labels' own call (agent/trainr_agent/main.py) and shows Jev's pick only when
it is at least avatar.REACT_AT sure (avatar.reaction). This asks the same call for each turn --runs times and counts:
"right", a reaction in the turn's `ok`; "false", one shown where none of `ok` fits (a face that does not match the
words: the error that matters most); "missed", none where a reaction was due. It also times the call with and without
the question. Dev tool; costs Jev calls.

On 2026-11-29 (76 turns x 2): 93 % right, 3 % false, 4 % missed; median call 161 ms without, 163 ms with. Jev labels
plus code rules scored 74-82 % right and 13-21 % false on the same turns, so the rules were dropped.

    set -a; . ./.env; set +a; agent/.venv/bin/python scripts/check_avatar_reactions.py [--runs 2]
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import yaml
from typesafe_sdk import AsyncTypeSafeClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
from trainr_agent import avatar, controller


async def ask(client, sem, questions, item):
    async with sem:
        t0 = time.perf_counter()
        d = await client.system_one(model=controller.MODEL, questions=questions,
                                    state=controller.situation(item["patient"], item["student"]))
        return d, time.perf_counter() - t0


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=2)
    args = ap.parse_args()
    items = yaml.safe_load((ROOT / "agent/tests/avatar_reactions.yaml").read_text())["items"]
    client, sem = AsyncTypeSafeClient(), asyncio.Semaphore(8)
    jobs = [i for _ in range(args.runs) for i in range(len(items))]
    plain = await asyncio.gather(*(ask(client, sem, controller.questions(), it) for it in items))
    asked = await asyncio.gather(*(ask(client, sem, controller.questions() | {"reaction": avatar.REACTION}, items[i])
                                   for i in jobs))
    right = false = missed = 0
    wrong = Counter()
    for i, (d, _) in zip(jobs, asked):
        labels = {k: a.noul for k, a in d.nouls.items()}
        # openness 3: the smile's openness gate is the agent's, not Jev's, so it is not scored here
        got = avatar.reaction(avatar.probs(d.choices.get("reaction")), labels, 3) or "none"
        ok = items[i]["ok"]
        if got in ok:
            right += 1
            continue
        false, missed = false + (got != "none"), missed + (got == "none")
        wrong[(items[i]["id"], got, "/".join(ok))] += 1
    n = len(jobs)
    print(f"right {right}/{n} ({100 * right / n:.0f} %), false {false} ({100 * false / n:.0f} %), "
          f"missed {missed} ({100 * missed / n:.0f} %)")
    for (iid, got, ok), k in sorted(wrong.items()):
        print(f"  {iid}: got {got}, ok {ok}" + (f" (x{k})" if k > 1 else ""))
    ms = lambda rs: f"median {1000 * statistics.median(t for _, t in rs):.0f} ms"
    print(f"\ncall time: without the question {ms(plain)}; with it {ms(asked)}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
