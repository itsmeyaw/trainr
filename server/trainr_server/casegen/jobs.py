"""Case jobs: one row per request to generate a Case, and the files a finished one leaves.

queued -> running -> review -> published | discarded;  queued/running -> failed
A draft lives in DATA_DIR/cases/drafts/<case_id>.yaml; publishing moves it to DATA_DIR/cases/, which the API and the
live patient both read.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import yaml
from sqlalchemy import JSON, DateTime, Float, String, Text, func, select
from sqlalchemy.orm import Mapped, mapped_column

from .. import config
from ..db import Base, now

DAILY_LIMIT = 20  # jobs created per rolling 24 hours: there is no login, so this caps the AWS bill
DRAFTS = config.GENERATED / "drafts"


class CaseJob(Base):
    __tablename__ = "case_jobs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    step: Mapped[str] = mapped_column(String(24), default="queued")  # last finished pipeline step
    cost: Mapped[float] = mapped_column(Float, default=0.0)  # USD spent so far
    case_id: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    calls: Mapped[list] = mapped_column(JSON, default=list)  # per model call: step, model, tokens, USD
    error: Mapped[str | None] = mapped_column(Text)


def created_last_day(db) -> int:
    return db.scalar(select(func.count()).select_from(CaseJob).where(CaseJob.created_at >= now() - timedelta(days=1)))


def busy(db) -> bool:
    return db.scalar(select(func.count()).select_from(CaseJob).where(CaseJob.status.in_(("queued", "running")))) > 0


def draft_path(case_id: str):
    return DRAFTS / f"{case_id}.yaml"


def published_path(case_id: str):
    return config.GENERATED / f"{case_id}.yaml"


def save_draft(case: dict) -> None:
    DRAFTS.mkdir(parents=True, exist_ok=True)
    tmp = draft_path(case["id"]).with_suffix(".tmp")
    tmp.write_text(yaml.safe_dump(case, sort_keys=False, allow_unicode=True, width=120))
    tmp.replace(draft_path(case["id"]))


def load_case(job: CaseJob) -> dict | None:
    for p in (published_path(job.case_id), draft_path(job.case_id)) if job.case_id else ():
        if p.is_file():
            return yaml.safe_load(p.read_text())
    return None
