"""Postgres tables: one row per Session (GLOSSARY) and one per spoken turn of its Interview."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone
from typing import TypeVar

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from . import config

T = TypeVar("T")


class Base(DeclarativeBase):
    pass


def now() -> datetime:
    return datetime.now(timezone.utc)


class Session(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(80))
    difficulty: Mapped[str] = mapped_column(String(8), default="normal")  # easy | normal | hard: how cooperative the Patient is
    # created → interview → note → submitted → grading → done | failed
    status: Mapped[str] = mapped_column(String(16), default="created")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    interview_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    interview_ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recording_parts: Mapped[int] = mapped_column(Integer, default=0)
    begin_received: Mapped[float | None] = mapped_column(Float)  # agent's unix time of the student's "begin"
    state: Mapped[dict] = mapped_column(JSON, default=dict)  # the agent's last state: what was asked, unlocked, revealed
    note: Mapped[dict] = mapped_column(JSON, default=dict)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(Text)


class Turn(Base):
    __tablename__ = "turns"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    speaker: Mapped[str] = mapped_column(String(8))  # student | patient
    text: Mapped[str] = mapped_column(Text)
    played_text: Mapped[str | None] = mapped_column(Text)  # what the student heard when the patient was cut off
    t_start: Mapped[float | None] = mapped_column(Float)  # unix seconds on the agent's clock; ingest maps them
    t_end: Mapped[float | None] = mapped_column(Float)
    interrupted: Mapped[bool] = mapped_column(Boolean, default=False)
    cues: Mapped[list] = mapped_column(JSON, default=list)
    labels: Mapped[dict] = mapped_column(JSON, default=dict)  # student turns: Jev probabilities
    revealed: Mapped[list] = mapped_column(JSON, default=list)  # patient turns: fact ids the patient could tell
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)


class Drill(Base):
    """A Drill (GLOSSARY): a two-minute retry of one Moment of a graded Interview, in a Session of its own."""
    __tablename__ = "drills"
    id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), primary_key=True)  # the Drill's Session
    parent_id: Mapped[str] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    turn_id: Mapped[int] = mapped_column(Integer)  # the parent's patient Turn that carried the cue
    cue: Mapped[str] = mapped_column(String(16))
    resume: Mapped[dict] = mapped_column(JSON, default=dict)  # exactly what the patient agent starts from


engine = create_engine(config.DATABASE_URL, pool_pre_ping=True,
                       connect_args={"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(engine, expire_on_commit=False)


# Columns added after the first deploy: create_all makes missing tables, never a missing column of an existing one.
ADDED = {"sessions": {"difficulty": "VARCHAR(8) NOT NULL DEFAULT 'normal'"}}


def init() -> None:
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        for table, cols in ADDED.items():
            have = {c["name"] for c in inspect(conn).get_columns(table)}
            for name, ddl in cols.items():
                if name not in have:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


# Session.result holds one entry per part: absent (not started), a marker {"state": "running" | "interrupted", ...},
# {"error": ...} or the part's result. The Interview part may finish while the Student is still writing the Record.
PARTS = ("interview", "record")


def pending(r) -> bool:
    """Not finished: not started, being graded, or cut off by a restart (then graded again)."""
    return not isinstance(r, dict) or r.get("state") in ("running", "interrupted")


def failed(r) -> bool:
    return isinstance(r, dict) and "error" in r


def patch(sid: str, change: Callable[[Session | None], T]) -> T:
    """The one way to change Session.result: a fresh database session locks the row before reading it, so `change`
    sees the latest result and no other writer (worker, regrade) can come in between."""
    with SessionLocal() as db, db.begin():
        return change(db.get(Session, sid, with_for_update=True))


def settle(s: Session) -> None:
    """Once the Record is submitted and both parts are finished, the Session is done, or failed if both failed."""
    res = s.result or {}
    if s.submitted_at is None or s.status not in ("submitted", "grading") or any(pending(res.get(p)) for p in PARTS):
        return
    bad = [p for p in PARTS if failed(res[p])]
    s.status, s.graded_at = ("failed" if len(bad) == len(PARTS) else "done"), now()
    s.error = "; ".join(f"{p}: {res[p]['error'][:300]}" for p in bad) or None
