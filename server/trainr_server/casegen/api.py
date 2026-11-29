"""HTTP routes for case jobs. shortcut: no login: anyone may start, read, publish or discard one (decided for the demo), so a
daily cap and one job at a time bound the cost."""

from __future__ import annotations

import secrets
import threading
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from .. import db as store
from ..db import now
from .jobs import (
    DAILY_LIMIT,
    CaseJob,
    busy,
    created_last_day,
    draft_path,
    load_case,
    published_path,
)

router = APIRouter(prefix="/api/case-jobs")


def get_db():
    with store.SessionLocal() as db:
        yield db


def _get(db, jid: str) -> CaseJob:
    j = db.get(CaseJob, jid)
    if j is None:
        raise HTTPException(404, "no such case job")
    return j


def _summary(j: CaseJob) -> dict:
    return {"id": j.id, "description": j.description, "status": j.status, "step": j.step, "cost": round(j.cost or 0, 4),
            "case_id": j.case_id, "created_at": j.created_at, "finished_at": j.finished_at, "error": j.error}


def review(case: dict) -> dict:
    """What a reviewer needs to decide: the diagnosis the rules fixed, each fact with its quotes, what was assumed,
    dropped and found in the test interview."""
    gen = case.get("generated") or {}
    src = {s["id"]: s for s in gen.get("sources", [])}

    def cites(evidence):
        return [e | {k: src.get(e["passage_id"], {}).get(k) for k in ("doc", "section", "url", "license")} for e in evidence]

    return {
        "id": case["id"], "title": case["title"], "identity": case["identity"], "door_note": case["door_note"],
        "referral": case["referral"], "presenting_complaint": case["presenting_complaint"],
        "character": case["patient_agent"]["character"], "speech": case["patient_agent"]["speech"],
        "icd10": case["icd10"], "risk": case["risk"],
        "facts": [{"id": f["id"], "topics": f["topics"], "text": f.get("text"), "words": f.get("words"),
                   "negative": f.get("negative", False), "red_flag": f.get("red_flag", False),
                   "sources": cites(f.get("sources", []))} for f in case["facts"]],
        "cues": case["cues"],
        "differentials": [{"text": d["text"], "sources": cites(d["evidence"])} for d in gen.get("differential_sources", [])],
        "demographics": {"text": gen.get("demographics", {}).get("text"),
                         "sources": cites(gen.get("demographics", {}).get("evidence", []))},
        "assumptions": gen.get("assumptions", []), "dropped": gen.get("dropped", []),
        "rewritten": gen.get("rewritten", []),
        "rules_note": gen.get("rules_note"), "rehearsal": gen.get("rehearsal"), "cost_usd": gen.get("cost_usd"),
        "reviewed_by_clinician": gen.get("reviewed_by_clinician", False),
        "licenses": sorted({s["license"] for s in gen.get("sources", [])}),
    }


def _detail(j: CaseJob) -> dict:
    case = load_case(j) if j.status in ("review", "published") else None
    return _summary(j) | {"calls": j.calls or [], "review": review(case) if case else None}


Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=2000)]


class NewJob(BaseModel):
    description: Description


_starting = threading.Lock()


def _start(db, description: str) -> CaseJob:
    # shortcut: a process lock makes check-then-insert atomic for one API process; more processes would need a DB lock
    with _starting:
        return _insert(db, description)


def _insert(db, description: str) -> CaseJob:
    if created_last_day(db) >= DAILY_LIMIT:
        raise HTTPException(429, f"{DAILY_LIMIT} cases were started in the last 24 hours; try again later")
    if busy(db):
        raise HTTPException(409, "another case is being made; start this one when it has finished")
    j = CaseJob(id=secrets.token_hex(12), description=description)
    db.add(j)
    db.commit()
    return j


@router.post("", status_code=201)
def create(body: NewJob, db=Depends(get_db)):
    return _detail(_start(db, body.description))


@router.get("")
def list_jobs(db=Depends(get_db)):
    return [_summary(j) for j in db.scalars(select(CaseJob).order_by(CaseJob.created_at.desc()).limit(50))]


@router.get("/{jid}")
def get_job(jid: str, db=Depends(get_db)):
    return _detail(_get(db, jid))


@router.post("/{jid}/publish")
def publish(jid: str, db=Depends(get_db)):
    j = _get(db, jid)
    if j.status != "review":
        raise HTTPException(409, f"case job is {j.status}; only one in review can be published")
    if not draft_path(j.case_id).is_file():
        raise HTTPException(409, "the draft file is missing; make the case again")
    published_path(j.case_id).parent.mkdir(parents=True, exist_ok=True)
    draft_path(j.case_id).replace(published_path(j.case_id))
    j.status, j.finished_at = "published", j.finished_at or now()
    db.commit()
    return _detail(j)


@router.post("/{jid}/discard")
def discard(jid: str, db=Depends(get_db)):
    j = _get(db, jid)
    if j.status not in ("review", "failed"):
        raise HTTPException(409, f"case job is {j.status}; only a draft or a failed job can be discarded")
    if j.case_id:
        draft_path(j.case_id).unlink(missing_ok=True)
    j.status = "discarded"
    db.commit()
    return _detail(j)


@router.post("/{jid}/regenerate", status_code=201)
def regenerate(jid: str, db=Depends(get_db)):
    """A new job from the same description (a new seed, so different met criteria and a different person)."""
    old = _get(db, jid)
    if old.status in ("queued", "running"):
        raise HTTPException(409, "this case is still being made")
    return _detail(_start(db, old.description))
