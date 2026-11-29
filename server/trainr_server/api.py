"""HTTP API for the web app (Next.js) and the patient agent. No login: a Session's unguessable id is its link."""

from __future__ import annotations

import json
import secrets
from contextlib import asynccontextmanager
from typing import Literal

from typing import Annotated

from fastapi import BackgroundTasks, Body, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select

from . import cases, config, db as store, debrief, drills, observed, record
from .casegen.api import router as case_jobs
from .db import Session, Turn, now

MAX_CHUNK = 64 << 20  # one MediaRecorder slice is a few MB
MAX_LOG = 5 << 20
# what the Report page reads: its data, the evidence times for the Recording, the printable page and the video
REPORT_FILES = ("out/report.json", "out/timeline.json", "out/report.html", "student.mp4")


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init()
    yield


app = FastAPI(title="trainr", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[config.WEB_ORIGIN], allow_methods=["*"], allow_headers=["*"])
app.include_router(case_jobs)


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


def _shown(s: Session) -> dict:
    """Session.result as the Student may see it: finished parts only, and the Interview's only once the Record is
    submitted. The Interview may be graded while the Record is written, and its result would tell them what to write."""
    return {p: r for p, r in (s.result or {}).items()
            if not store.pending(r) and (p != "interview" or s.submitted_at is not None)}


def _summary(s: Session) -> dict:
    res = _shown(s)
    return {"id": s.id, "case_id": s.case_id, "difficulty": s.difficulty, "status": s.status, "created_at": s.created_at,
            "interview_grade": (res.get("interview") or {}).get("grade"), "record_grade": (res.get("record") or {}).get("grade")}


def _detail(s: Session) -> dict:
    case = cases.load(s.case_id)
    d = drills.drill_of(s)
    return {**_summary(s), "case": cases.public(case), "note": s.note or {}, "result": _shown(s),
            "error": s.error, "interview_started_at": s.interview_started_at, "interview_ended_at": s.interview_ended_at,
            "submitted_at": s.submitted_at, "graded_at": s.graded_at,
            "has_report": _report_ready(s) and (config.DATA / "sessions" / s.id / "out" / "report.html").is_file(),
            "observed": _observed(s), "drill": drills.info(d, case) if d else None}


def _report_ready(s: Session) -> bool:
    """The Interview Report on disk belongs to the shown result: a run still going or thrown away may have left one."""
    r = _shown(s).get("interview")
    return r is not None and not store.failed(r)


def _not_drill(s: Session) -> None:
    if drills.drill_of(s) is not None:
        raise HTTPException(409, "this is a Drill: it has no note and is never graded")


def _observed(s: Session) -> list[str]:
    """What the Patient's figure showed, once the note is submitted: before that it would tell the Student what to write."""
    if s.submitted_at is None:
        return []
    try:
        log = json.loads((raw_dir(s.id) / "client_log.json").read_text())
    except (OSError, ValueError):
        return []
    return observed.observed(log)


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
    difficulty: Literal["easy", "normal", "hard"] = "normal"  # the agent's controller.DIFFICULTY


@app.post("/api/sessions")
def create_session(body: NewSession, db=Depends(get_db)):
    try:
        cases.load(body.case_id)
    except KeyError:
        raise HTTPException(404, "no such case")
    s = Session(id=secrets.token_hex(12), case_id=body.case_id, difficulty=body.difficulty)
    db.add(s)
    db.commit()
    return _detail(s)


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
    """The student's LiveKit token, once: it also sends the patient into the room, and a second "student" would end
    the first one's call."""
    s = _get(db, sid)
    _need(s, "created")
    room = f"trainr-{sid}"
    meta = {"session_id": sid, "case_id": s.case_id, "difficulty": s.difficulty}
    if (d := drills.drill_of(s)) is not None:
        try:
            drills.check_start(db, d)
        except drills.Refused as e:
            raise HTTPException(e.status, e.detail)
        meta["resume"] = d.resume  # the patient starts at the Moment (drills.py)
    await dispatch_agent(room, meta)
    s.status, s.interview_started_at = "interview", now()
    db.commit()
    return {"url": config.LIVEKIT_URL, "token": student_token(room), "room": room}


def _too_big(request: Request, limit: int) -> None:
    if int(request.headers.get("content-length") or 0) > limit:
        raise HTTPException(413, "request too large")


@app.post("/api/sessions/{sid}/recording")
async def recording(sid: str, seq: int, request: Request, db=Depends(get_db)):
    """Store MediaRecorder slice `seq` (0, 1, …) of the Recording; the worker joins the slices in order. Sending a
    slice again overwrites it, so retrying after a lost response cannot duplicate it."""
    _too_big(request, MAX_CHUNK)
    body = await request.body()
    if not body or len(body) > MAX_CHUNK:
        raise HTTPException(413, "empty or oversized slice")
    s = db.scalars(select(Session).where(Session.id == sid).with_for_update()).first()
    if s is None:
        raise HTTPException(404, "no such session")
    _need(s, "interview", "note")
    if not 0 <= seq <= s.recording_parts:
        raise HTTPException(409, {"expected_seq": s.recording_parts})
    d = raw_dir(sid) / "parts"
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"{seq:05d}.tmp"
    tmp.write_bytes(body)
    tmp.replace(d / f"{seq:05d}.webm")
    s.recording_parts = max(s.recording_parts, seq + 1)
    db.commit()
    return {"parts": s.recording_parts}


@app.put("/api/sessions/{sid}/client-log")
def client_log(sid: str, request: Request, log: dict = Body(...), db=Depends(get_db)):
    """The page's own log on the recording's clock: events (incl. begin_sent), calibration, layout, device settings."""
    _too_big(request, MAX_LOG)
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
    _not_drill(s)
    _need(s, "interview")
    s.status, s.interview_ended_at = "note", now()
    db.commit()
    return _detail(s)


Text = Annotated[str, StringConstraints(max_length=20_000)]


class ICD10(BaseModel):
    duration_2_weeks: bool = False
    symptoms: dict[str, bool | Literal["present", "absent"]] = {}  # a missing key is not assessed; true is a legacy tick
    code: Annotated[str, StringConstraints(max_length=40)] = ""


class Note(BaseModel):
    """The Record (and the scratchpad written during the Interview), in the shape of GET /api/note-template."""
    scratchpad: Text = ""
    sections: dict[str, Text] = {}
    risk: dict[str, Text] = {}
    icd10: ICD10 = ICD10()


@app.put("/api/sessions/{sid}/note")
def save_note(sid: str, note: Note, db=Depends(get_db)):
    s = _get(db, sid)
    _not_drill(s)
    _need(s, "interview", "note")
    s.note = note.model_dump()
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
def regrade(sid: str):
    """Grade the failed parts again, or both parts when none failed; the other part's result stays."""
    def requeue(s: Session | None) -> Session:
        if s is None:
            raise HTTPException(404, "no such session")
        _not_drill(s)
        _need(s, "done", "failed")
        res = s.result or {}
        again = [p for p in store.PARTS if store.failed(res.get(p))] or list(store.PARTS)
        s.result = {p: r for p, r in res.items() if p not in again}
        s.status, s.error, s.graded_at = "submitted", None, None
        return s
    return _detail(store.patch(sid, requeue))


@app.get("/api/sessions/{sid}/moments")
def moments(sid: str, db=Depends(get_db)):
    """The Moments of a graded Interview that a Drill can go back to (drills.py)."""
    return drills.listing(db, _get(db, sid))


class NewDrill(BaseModel):
    turn_id: int


@app.post("/api/sessions/{sid}/drills")
def create_drill(sid: str, body: NewDrill, db=Depends(get_db)):
    try:
        return _detail(drills.create(db, _get(db, sid), body.turn_id))
    except drills.Refused as e:
        raise HTTPException(e.status, e.detail)


@app.post("/api/sessions/{sid}/end-drill")
def end_drill(sid: str, background: BackgroundTasks, db=Depends(get_db)):
    """The page ends a Drill (its clock or the student); the result follows in two steps (drills.finish)."""
    s = _get(db, sid)
    if drills.drill_of(s) is None:
        raise HTTPException(409, "not a Drill")
    if s.status == "interview":
        s.status, s.interview_ended_at = "done", now()
        db.commit()
        background.add_task(drills.finish, sid)
    _need(s, "done")
    return _detail(s)


@app.get("/api/sessions/{sid}/debrief")
def get_debrief(sid: str, db=Depends(get_db)):
    """The Patient's side of the Interview (GLOSSARY: Debrief). Only after submitting: the Locked facts answer the Record."""
    s = _get(db, sid)
    _need(s, "submitted", "grading", "done", "failed")
    turns = list(db.scalars(select(Turn).where(Turn.session_id == sid).order_by(Turn.id)))
    return debrief.build(cases.load(s.case_id), turns, s.state or {}, debrief.clock_offset(sid, s.begin_received),
                         s.difficulty)


@app.get("/api/sessions/{sid}/files/{path:path}")
def files(sid: str, path: str, db=Depends(get_db)):
    """The Interview Report and the student.mp4 it plays (range requests let the video seek), once the Record is
    submitted. Nothing else in the session folder: its case.yaml copy holds every fact of the Case."""
    s = _get(db, sid)
    p = config.DATA / "sessions" / s.id / path
    if not _report_ready(s) or path not in REPORT_FILES or not p.is_file():
        raise HTTPException(404, "no such file")
    return FileResponse(p, headers={"Cache-Control": "no-cache"})  # a regrade rewrites the Report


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
