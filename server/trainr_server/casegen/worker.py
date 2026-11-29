"""Makes queued Case jobs one at a time. Separate from the grading worker so a long generation never delays grades.

Each job's graph state is checkpointed in Postgres after every step, so a restart resumes where it stopped instead of
paying for the finished steps again. Run: python -m trainr_server.casegen.worker
"""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from datetime import UTC

from sqlalchemy import select, update

from .. import config
from .. import db as store
from ..db import now
from . import statpearls
from .jobs import CaseJob, save_draft
from .llm import STOP_AT, TIME_LIMIT, Budget, BudgetExceeded
from .run import generate

log = logging.getLogger("trainr.casegen")


@contextmanager
def checkpointer():
    if config.DATABASE_URL.startswith("postgresql"):
        from langgraph.checkpoint.postgres import PostgresSaver

        url = config.DATABASE_URL.replace("postgresql+psycopg://", "postgresql://")
        with PostgresSaver.from_conn_string(url) as saver:
            saver.setup()
            yield saver
    else:  # tests and SQLite: no resume across restarts
        from langgraph.checkpoint.memory import InMemorySaver

        yield InMemorySaver()


def claim() -> CaseJob | None:
    with store.SessionLocal() as db, db.begin():
        j = db.scalars(select(CaseJob).where(CaseJob.status == "queued").order_by(CaseJob.created_at)
                       .limit(1).with_for_update(skip_locked=True)).first()
        if j is None:
            return None
        j.status, j.started_at, j.error = "running", j.started_at or now(), None
        return j


def _patch(jid: str, **values) -> None:
    with store.SessionLocal() as db, db.begin():
        db.execute(update(CaseJob).where(CaseJob.id == jid).values(**values))


def run_job(job: CaseJob, saver, models=None) -> None:
    started = job.started_at if job.started_at.tzinfo else job.started_at.replace(tzinfo=UTC)  # SQLite drops it
    budget = Budget(stop_at=STOP_AT, spent=job.cost or 0.0, calls=list(job.calls or []),
                    deadline=started.timestamp() + TIME_LIMIT,
                    on_charge=lambda b: _patch(job.id, cost=round(b.spent, 4), calls=list(b.calls)))
    state = None
    for attempt in (1, 2):  # one retry from the checkpoint, for a dropped connection or a throttled model
        try:
            state = generate(job.description, job.id, budget, saver, models=models,
                             on_step=lambda node, b: _patch(job.id, step=node))
            break
        except Exception as e:  # a failed job keeps what it spent and says why
            log.exception("case job %s failed (attempt %d)", job.id, attempt)
            if attempt == 2 or isinstance(e, BudgetExceeded):
                _patch(job.id, status="failed", error=str(e)[:2000], cost=round(budget.spent, 4), calls=budget.calls,
                       finished_at=now())
                return
    if state.get("failed"):
        _patch(job.id, status="failed", error=state["failed"][:2000], cost=round(budget.spent, 4), calls=budget.calls,
               finished_at=now())
        return
    case = state["case"]
    case["generated"]["cost_usd"] = round(budget.spent, 4)
    case["generated"]["rehearsal"] = state.get("rehearsal")
    save_draft(case)
    _patch(job.id, status="review", case_id=case["id"], cost=round(budget.spent, 4), calls=budget.calls,
           finished_at=now())


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    store.init()
    if not statpearls.index():
        log.info("no StatPearls mirror yet: streaming the tarball once (~2 GB, several minutes)")
        statpearls.mirror()
    with store.SessionLocal() as db, db.begin():
        # shortcut: assumes one generation worker; a restart resumes its running job from the checkpoint
        db.execute(update(CaseJob).where(CaseJob.status == "running").values(status="queued"))
    log.info("case worker ready")
    with checkpointer() as saver:
        while True:
            job = claim()
            if job is None:
                time.sleep(2)
                continue
            log.info("generating %s", job.id)
            run_job(job, saver)
            log.info("finished %s", job.id)


if __name__ == "__main__":
    main()
