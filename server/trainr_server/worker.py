"""Grades submitted Sessions one at a time: trainr's interview scorer on the recording, then the record grader."""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import time
from pathlib import Path

from sqlalchemy import select, update

from . import cases, config, db as store, record
from .db import Session, Turn, now

log = logging.getLogger("trainr.worker")
ASKED = 0.5  # Decisions probability above which a student turn counts as asking about a topic


def claim() -> str | None:
    with store.SessionLocal() as db, db.begin():
        s = db.scalars(select(Session).where(Session.status == "submitted").order_by(Session.submitted_at)
                       .limit(1).with_for_update(skip_locked=True)).first()
        if s is None:
            return None
        s.status, s.error = "grading", None
        return s.id


def patient_log(s: Session, turns: list[Turn]) -> dict:
    """The kit's patient_log.raw.json, so `trainr ingest` maps the agent's clock onto the recording unchanged."""
    utts = [t for t in turns if t.speaker == "patient" and t.t_start is not None]
    return {"clock": "unix", "begin_received": s.begin_received, "utterances": [
        {"id": f"P{i:02d}", "text": t.text, "t_start": t.t_start, "t_end": t.t_end or t.t_start, "interrupted": t.interrupted,
         "played_text": t.played_text or t.text, "cues": t.cues,
         # a breath or sigh opened the reply: the words began this long after the first sound
         **({"onset_s": t.metrics["content_s"]} if (t.metrics or {}).get("content_s") else {})}
        for i, t in enumerate(utts, 1)]}


def trainr(*args, timeout: int) -> None:
    r = subprocess.run([sys.executable, "-m", "trainr.cli", *map(str, args)], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[-1500:])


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
    join_recording(raw)
    (raw / "patient_log.raw.json").write_text(json.dumps(patient_log(s, turns), indent=1))
    trainr("ingest", raw, out, "--case", s.case_id, timeout=20 * 60)
    trainr("score", out, timeout=40 * 60)
    rep = json.loads((out / "out" / "report.json").read_text())
    keep = ("grade", "overall", "abstained", "gates", "domains", "priorities", "measures", "quality")
    return {k: rep.get(k) for k in keep} | {
        "criteria": [{k: c.get(k) for k in ("id", "name", "domain", "state", "level", "beta")} for c in rep["criteria"]],
        "report": "out/report.html"}


def asked_topics(turns: list[Turn]) -> set[str]:
    return {k for t in turns if t.speaker == "student" for k, p in (t.labels or {}).items() if p >= ASKED}


def grade(sid: str) -> None:
    with store.SessionLocal() as db:
        s = db.get(Session, sid)
        turns = list(db.scalars(select(Turn).where(Turn.session_id == sid).order_by(Turn.id)))
    result, failed = {}, []
    parts = (("interview", lambda: interview(s, turns)),
             ("record", lambda: record.grade(s.note or {}, cases.load(s.case_id), asked_topics(turns))))
    for part, run in parts:
        try:
            result[part] = run()
        except Exception as e:  # one part failing must not lose the other
            log.exception("%s grading failed for %s", part, sid)
            result[part] = {"error": str(e)[:2000]}
            failed.append(part)
    with store.SessionLocal() as db, db.begin():
        s = db.get(Session, sid)
        s.result, s.graded_at = result, now()
        s.status = "failed" if len(failed) == len(parts) else "done"
        s.error = "; ".join(f"{p}: {result[p]['error'][:300]}" for p in failed) or None


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    store.init()
    with store.SessionLocal() as db, db.begin():
        # shortcut: assumes one worker; with several, a restart would re-queue another worker's session
        db.execute(update(Session).where(Session.status == "grading").values(status="submitted"))
    log.info("worker ready")
    while True:
        sid = claim()
        if sid is None:
            time.sleep(2)
            continue
        log.info("grading %s", sid)
        grade(sid)
        log.info("graded %s", sid)


if __name__ == "__main__":
    main()
