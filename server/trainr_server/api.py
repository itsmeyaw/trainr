"""HTTP API for the web app (Next.js) and the patient agent. No login: a Session's unguessable id is its link."""

from __future__ import annotations

import json
import secrets
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select

from . import cases, config, db as store, record
from .db import Session, Turn, now

MAX_CHUNK = 64 << 20  # one MediaRecorder slice is a few MB


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init()
    yield


app = FastAPI(title="trainr", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.WEB_ORIGINS, allow_methods=["*"], allow_headers=["*"])


def get_db():
    with store.SessionLocal() as db:
        yield db


def _get(db, sid: str) -> Session:
    s = db.get(Session, sid)
    if s is None:
        raise HTTPException(404, "no such session")
    return s


def _need(s: Session, *statuses: str) -> None:
    if s.status not in statuses:
        raise HTTPException(409, f"session is {s.status}; this needs {' or '.join(statuses)}")


def raw_dir(sid: str):
    return config.DATA / "raw" / sid


def _summary(s: Session) -> dict:
    res = s.result or {}
    return {"id": s.id, "case_id": s.case_id, "status": s.status, "created_at": s.created_at,
            "interview_grade": (res.get("interview") or {}).get("grade"), "record_grade": (res.get("record") or {}).get("grade")}


def _detail(s: Session) -> dict:
    return {**_summary(s), "case": cases.public(cases.load(s.case_id)), "note": s.note or {}, "result": s.result or {},
            "error": s.error, "interview_started_at": s.interview_started_at, "interview_ended_at": s.interview_ended_at,
            "submitted_at": s.submitted_at, "graded_at": s.graded_at,
            "has_report": (config.DATA / "sessions" / s.id / "out" / "report.html").is_file()}


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/cases")
def list_cases():
    return cases.playable()


@app.get("/api/cases/{case_id}/portrait")
def case_portrait(case_id: str):
    try:
        p = cases.portrait(cases.load(case_id))
    except KeyError:
        p = None
    if p is None:
        raise HTTPException(404, "no portrait")
    return FileResponse(p)


@app.get("/api/note-template")
def note_template():
    return record.template()


class NewSession(BaseModel):
    case_id: str


@app.post("/api/sessions")
def create_session(body: NewSession, db=Depends(get_db)):
    try:
        cases.load(body.case_id)
    except KeyError:
        raise HTTPException(404, "no such case")
    s = Session(id=secrets.token_hex(12), case_id=body.case_id)
    db.add(s)
    db.commit()
    return _detail(s)


@app.get("/api/sessions")
def list_sessions(db=Depends(get_db)):
    return [_summary(s) for s in db.scalars(select(Session).order_by(Session.created_at.desc()).limit(200))]


@app.get("/api/sessions/{sid}")
def get_session(sid: str, db=Depends(get_db)):
    return _detail(_get(db, sid))


async def dispatch_agent(room: str, metadata: dict) -> None:
    from livekit import api as lk

    async with lk.LiveKitAPI(config.LIVEKIT_URL.replace("wss://", "https://").replace("ws://", "http://"),
                             config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET) as lkapi:
        await lkapi.agent_dispatch.create_dispatch(
            lk.CreateAgentDispatchRequest(agent_name=config.AGENT_NAME, room=room, metadata=json.dumps(metadata)))


def student_token(room: str) -> str:
    from livekit import api as lk

    return (lk.AccessToken(config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET).with_identity("student").with_name("Student")
            .with_grants(lk.VideoGrants(room_join=True, room=room, can_publish=True, can_subscribe=True, can_publish_data=True))
            .to_jwt())


@app.post("/api/sessions/{sid}/connect")
async def connect(sid: str, db=Depends(get_db)):
    """LiveKit token for the student; the first call also sends the patient agent into the room."""
    s = _get(db, sid)
    _need(s, "created", "interview")
    room = f"trainr-{sid}"
    if s.status == "created":
        await dispatch_agent(room, {"session_id": sid, "case_id": s.case_id})
        s.status, s.interview_started_at = "interview", now()
        db.commit()
    return {"url": config.LIVEKIT_URL, "token": student_token(room), "room": room}


@app.post("/api/sessions/{sid}/recording")
async def recording(sid: str, seq: int, request: Request, db=Depends(get_db)):
    """Append the next MediaRecorder slice to student.webm; slices must arrive in order (seq 0, 1, …)."""
    s = _get(db, sid)
    _need(s, "interview", "note")
    if seq != s.recording_parts:
        raise HTTPException(409, {"expected_seq": s.recording_parts})
    body = await request.body()  # whole slice first, so a broken upload never leaves half a slice in the file
    if not body or len(body) > MAX_CHUNK:
        raise HTTPException(413, "empty or oversized slice")
    d = raw_dir(sid)
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "student.webm", "ab") as f:
        f.write(body)
    s.recording_parts += 1
    db.commit()
    return {"parts": s.recording_parts}


@app.put("/api/sessions/{sid}/client-log")
def client_log(sid: str, log: dict = Body(...), db=Depends(get_db)):
    """The page's own log on the recording's clock: events (incl. begin_sent), calibration, layout, device settings."""
    s = _get(db, sid)
    _need(s, "interview", "note")
    if not isinstance(log.get("events"), list):
        raise HTTPException(422, "client log needs an events list")
    d = raw_dir(sid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "client_log.json").write_text(json.dumps(log, indent=1))
    return {"ok": True}


@app.post("/api/sessions/{sid}/end-interview")
def end_interview(sid: str, db=Depends(get_db)):
    s = _get(db, sid)
    _need(s, "interview")
    s.status, s.interview_ended_at = "note", now()
    db.commit()
    return _detail(s)


@app.put("/api/sessions/{sid}/note")
def save_note(sid: str, note: dict = Body(...), db=Depends(get_db)):
    s = _get(db, sid)
    _need(s, "interview", "note")
    s.note = note
    db.commit()
    return {"ok": True}


@app.post("/api/sessions/{sid}/submit")
def submit(sid: str, db=Depends(get_db)):
    s = _get(db, sid)
    _need(s, "note")
    s.status, s.submitted_at = "submitted", now()
    db.commit()
    return _detail(s)


@app.post("/api/sessions/{sid}/regrade")
def regrade(sid: str, db=Depends(get_db)):
    s = _get(db, sid)
    _need(s, "done", "failed")
    s.status, s.error = "submitted", None
    db.commit()
    return _detail(s)


@app.get("/api/sessions/{sid}/files/{path:path}")
def files(sid: str, path: str):
    """The trainr session folder: out/report.html and the student.mp4 it plays (range requests let the video seek)."""
    root = (config.DATA / "sessions" / sid).resolve()
    p = (root / path).resolve()
    if not p.is_relative_to(root) or not p.is_file():
        raise HTTPException(404, "no such file")
    return FileResponse(p)


# ---------------------------------------------------------------- patient agent → API


def internal(x_internal_token: str = Header("")) -> None:
    if not config.INTERNAL_TOKEN or not secrets.compare_digest(x_internal_token, config.INTERNAL_TOKEN):
        raise HTTPException(403, "agent only")


class TurnIn(BaseModel):
    speaker: Literal["student", "patient"]
    text: str
    played_text: str | None = None
    t_start: float | None = None
    t_end: float | None = None
    interrupted: bool = False
    cues: list[str] = []
    labels: dict[str, float] = {}
    revealed: list[str] = []
    metrics: dict = {}


@app.post("/api/internal/sessions/{sid}/turns", dependencies=[Depends(internal)])
def add_turn(sid: str, turn: TurnIn, db=Depends(get_db)):
    _get(db, sid)
    db.add(Turn(session_id=sid, **turn.model_dump()))
    db.commit()
    return {"ok": True}


class AgentUpdate(BaseModel):
    begin_received: float | None = None
    state: dict | None = None


@app.put("/api/internal/sessions/{sid}/agent", dependencies=[Depends(internal)])
def agent_update(sid: str, upd: AgentUpdate, db=Depends(get_db)):
    s = _get(db, sid)
    if upd.begin_received is not None:
        s.begin_received = upd.begin_received
    if upd.state is not None:
        s.state = upd.state
    db.commit()
    return {"ok": True}
