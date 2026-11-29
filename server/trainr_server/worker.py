"""Grades Sessions one part at a time: trainr's interview scorer on the recording (the Interview part) and the record
grader (the Record part). With EARLY_INTERVIEW the Interview part starts when the Interview ends, while the Student
writes the Record, so after submitting they wait only for the Record part."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select

from . import cases, config, db as store, record
from .db import Session, Turn, now

log = logging.getLogger("trainr.worker")
ASKED = 0.5  # Jev probability above which a student turn counts as asking about a topic
SETTLE = timedelta(seconds=10)  # the agent posts its last turns a few seconds after the Interview ends
STALE = timedelta(minutes=45)  # a Session left unsubmitted longer than this is graded only once submitted
ATTEMPTS = 2  # a part cut off by this many restarts fails: its Session may be what kills the worker
SUBMITTED = ("submitted", "grading")
RERUNS = 3  # times the Interview is graded again when the patient's turns change meanwhile


def _open(res: dict | None, part: str) -> bool:
    """Waiting to be graded: not started yet, or cut off by a restart."""
    r = (res or {}).get(part)
    return r is None or (isinstance(r, dict) and r.get("state") == "interrupted")


def _todo() -> list[tuple[str, str]]:
    """Parts to grade, best first: submitted Sessions' Records (under a minute), then their Interviews, then the
    Interviews of Sessions whose Student is writing the Record, the most recent first."""
    t = now()
    with store.SessionLocal() as db:
        sub = db.execute(select(Session.id, Session.result).where(Session.status.in_(SUBMITTED))
                         .order_by(Session.submitted_at)).all()
        early = db.execute(select(Session.id, Session.result).where(
            Session.status == "note", Session.recording_parts > 0, Session.interview_ended_at <= t - SETTLE,
            Session.interview_ended_at >= t - STALE).order_by(Session.interview_ended_at.desc())).all() \
            if config.EARLY_INTERVIEW else []
    jobs = [(sid, part) for part in ("record", "interview") for sid, res in sub if _open(res, part)]
    # the page uploads the client log only after the last slice of the recording, so then the recording is whole
    return jobs + [(sid, "interview") for sid, res in early
                   if _open(res, "interview") and (config.DATA / "raw" / sid / "client_log.json").is_file()]


def claim() -> tuple[str, str] | None:
    """The next part to grade, marked running. Candidates are read without a lock, then one row is locked and checked
    again, so a claim never waits on a row the API is writing."""
    for sid, part in _todo():
        with store.SessionLocal() as db, db.begin():
            s = db.scalars(select(Session).where(Session.id == sid).with_for_update(skip_locked=True)).first()
            if s is None or not _open(s.result, part) or not (s.status in SUBMITTED or part == "interview" and s.status == "note"):
                continue
            attempt = ((s.result or {}).get(part) or {}).get("attempt", 0) + 1
            s.result = {**(s.result or {}), part: {"state": "running", "started_at": now().isoformat(), "attempt": attempt}}
            if s.status in SUBMITTED:
                s.status, s.error = "grading", None
            return sid, part
    return None


def recording_end(s: Session, client: dict) -> float | None:
    """When the recording stopped, on the agent's clock: the "begin" signal maps one clock onto the other, as in ingest."""
    begin = next((e["t"] for e in client.get("events", []) if e.get("type") == "begin_sent"), None)
    end = next((e["t"] for e in reversed(client.get("events", [])) if e.get("type") == "finish"), None)
    if s.begin_received is None or begin is None or end is None:
        return None
    return s.begin_received + end - begin


def patient_log(s: Session, turns: list[Turn], recording_end: float | None = None) -> dict:
    """The kit's patient_log.raw.json, so `trainr ingest` maps the agent's clock onto the recording unchanged. Leaves out
    what the patient began to say after the recording stopped: the Student never heard it and could not answer it."""
    utts = [t for t in turns if t.speaker == "patient" and t.t_start is not None
            and (recording_end is None or t.t_start <= recording_end)]
    return {"clock": "unix", "begin_received": s.begin_received, "utterances": [
        {"id": f"P{i:02d}", "text": t.text, "t_start": t.t_start, "t_end": t.t_end or t.t_start, "interrupted": t.interrupted,
         "played_text": t.played_text or t.text, "cues": t.cues,
         # a breath or sigh opened the reply: the words began this long after the first sound
         **({"onset_s": t.metrics["content_s"]} if (t.metrics or {}).get("content_s") else {})}
        for i, t in enumerate(utts, 1)]}


def trainr(*args, timeout: int) -> None:
    r = subprocess.run([sys.executable, "-m", "trainr.cli", *map(str, args)], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[-1500:] or f"trainr {args[0]} exited with {r.returncode}")


def join_recording(raw: Path) -> None:
    """student.webm from the uploaded slices, in order: MediaRecorder slices concatenate into one valid file."""
    parts = sorted((raw / "parts").glob("*.webm"))
    if [int(p.stem) for p in parts] != list(range(len(parts))):
        raise RuntimeError("slices of the recording are missing")
    with open(raw / "student.webm", "wb") as out:
        for p in parts:
            out.write(p.read_bytes())


def interview(s: Session, turns: list[Turn]) -> dict:
    raw, out = config.DATA / "raw" / s.id, config.DATA / "sessions" / s.id
    if not (raw / "parts").is_dir() or not (raw / "client_log.json").is_file():
        raise RuntimeError("no recording was uploaded")
    if s.begin_received is None:
        raise RuntimeError("the patient never received the start of the interview")
    # a run cut off by a restart leaves half-written caches (transcribe.json, judge-sonnet.json) the scorer would trust
    shutil.rmtree(out, ignore_errors=True)
    join_recording(raw)
    (raw / "patient_log.raw.json").write_text(json.dumps(heard_patient_log(s, turns), indent=1))
    trainr("ingest", raw, out, "--case", s.case_id, timeout=20 * 60)
    trainr("score", out, timeout=40 * 60)
    rep = json.loads((out / "out" / "report.json").read_text())
    keep = ("grade", "overall", "abstained", "gates", "domains", "priorities", "measures", "quality")
    return {k: rep.get(k) for k in keep} | {
        "criteria": [{k: c.get(k) for k in ("id", "name", "domain", "state", "level", "beta")} for c in rep["criteria"]],
        "report": "out/report.html"}


def asked_topics(turns: list[Turn]) -> set[str]:
    return {k for t in turns if t.speaker == "student" for k, p in (t.labels or {}).items() if p >= ASKED}


def heard_patient_log(s: Session, turns: list[Turn]) -> dict:
    """patient_log() without what was said after the recording stopped, read from the Session's client log."""
    try:
        client = json.loads((config.DATA / "raw" / s.id / "client_log.json").read_text())
    except (OSError, ValueError):
        client = {}
    return patient_log(s, turns, recording_end(s, client))


def _load(sid: str) -> tuple[Session, list[Turn]]:
    with store.SessionLocal() as db:
        return db.get(Session, sid), list(db.scalars(select(Turn).where(Turn.session_id == sid).order_by(Turn.id)))


def run(sid: str, part: str) -> dict:
    if part == "record":
        s, turns = _load(sid)
        return record.grade(s.note or {}, cases.load(s.case_id), asked_topics(turns))
    for _ in range(RERUNS):
        s, turns = _load(sid)
        before = heard_patient_log(s, turns)
        result = interview(s, turns)
        if heard_patient_log(*_load(sid)) == before:
            return result
        log.info("the patient's turns of %s changed while its Interview was graded: grading it again", sid)
    raise RuntimeError("the patient's turns kept changing while the Interview was graded")


def finish(sid: str, part: str, value: dict) -> None:
    def put(s: Session | None) -> None:
        if s is None or ((s.result or {}).get(part) or {}).get("state") != "running":
            log.warning("dropping the %s result of %s: the part is no longer being graded", part, sid)
            return
        s.result = {**s.result, part: value}
        store.settle(s)
    store.patch(sid, put)


def step() -> bool:
    """Grades one part; False when there is nothing to grade."""
    job = claim()
    if job is None:
        return False
    sid, part = job
    log.info("grading the %s of %s", part, sid)
    try:
        value = run(sid, part)
    except Exception as e:  # one part failing must not lose the other
        log.exception("%s grading failed for %s", part, sid)
        value = {"error": (str(e) or type(e).__name__)[:2000]}
    finish(sid, part, value)
    log.info("graded the %s of %s", part, sid)
    return True


def _requeue(s: Session) -> None:
    res = dict(s.result or {})
    for part, r in res.items():
        if isinstance(r, dict) and r.get("state") == "running":
            n = r.get("attempt", 1)
            res[part] = {"error": f"grading was interrupted {n} times"} if n >= ATTEMPTS else {"state": "interrupted", "attempt": n}
    s.result = res
    store.settle(s)


def recover() -> None:
    """At start, parts a previous worker process left running were cut off: grade them again. Shortcut: assumes one
    worker process; with several, this would take back another worker's parts."""
    with store.SessionLocal() as db:
        rows = db.execute(select(Session.id, Session.result)).all()
    for sid, res in rows:
        if any(isinstance(r, dict) and r.get("state") == "running" for r in (res or {}).values()):
            store.patch(sid, _requeue)
        elif res and not any(store.pending(res.get(p)) for p in store.PARTS):
            store.patch(sid, store.settle)  # e.g. requeued by an older API that kept both results: nothing to grade


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    store.init()
    recover()
    log.info("worker ready; Interviews graded %s", "while the Record is written" if config.EARLY_INTERVIEW else "after submit")
    while True:
        if not step():
            time.sleep(2)


if __name__ == "__main__":
    main()
