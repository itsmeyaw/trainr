"""Generate one case from the command line, without the database:
python -m trainr_server.casegen.run "A 52-year-old teacher ..." [out_dir]"""

from __future__ import annotations

import json
import secrets
import sys
import time
from pathlib import Path

import yaml

from . import graph
from .llm import STOP_AT, Bedrock, Budget


def generate(description: str, job_id: str, budget: Budget, checkpointer, models=None, on_step=None) -> dict:
    """Run (or resume, if the checkpointer has this job) the graph; returns the final state."""
    g = graph.build(checkpointer)
    cfg = {"configurable": {"models": models or Bedrock(budget), "thread_id": job_id}, "recursion_limit": 40}
    start = None if g.get_state(cfg).values else graph.initial(job_id, description)  # None resumes from the checkpoint
    for update in g.stream(start, cfg, stream_mode="updates"):
        for node in update:
            if on_step:
                on_step(node, budget)
    return g.get_state(cfg).values


def main() -> None:
    import logging

    from langgraph.checkpoint.memory import InMemorySaver

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    logging.getLogger("botocore").setLevel(logging.INFO)

    description, out = sys.argv[1], Path(sys.argv[2] if len(sys.argv) > 2 else ".")
    job, budget, t0 = secrets.token_hex(8), Budget(stop_at=STOP_AT), time.time()
    state = generate(description, job, budget, InMemorySaver(), on_step=
                     lambda n, b: print(f"{time.time() - t0:6.1f}s {n:10} {b.spent:.3f} USD", flush=True))
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{job}.state.json").write_text(json.dumps(state, indent=1, default=str))
    (out / f"{job}.cost.json").write_text(json.dumps({"spent": budget.spent, "calls": budget.calls}, indent=1))
    if state.get("failed"):
        print("FAILED:", state["failed"])
    else:
        (out / f"{job}.yaml").write_text(yaml.safe_dump(state["case"], sort_keys=False, allow_unicode=True, width=120))
        print("case:", out / f"{job}.yaml")
    print(f"total {budget.spent:.3f} USD in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
