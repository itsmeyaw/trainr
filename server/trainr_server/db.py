"""Postgres tables: one row per Session (GLOSSARY) and one per spoken turn of its Interview."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from . import config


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
