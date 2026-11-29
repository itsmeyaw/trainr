import json
from datetime import timedelta

import pytest
from sqlalchemy import delete

from trainr_server import config, worker
from trainr_server import db as store
from trainr_server.db import Session, Turn, now

GRADED = {"grade": "B", "overall": 3.9}


@pytest.fixture(autouse=True)
def empty_db(monkeypatch):
    store.init()
    with store.SessionLocal() as db, db.begin():
        db.execute(delete(Turn))
        db.execute(delete(Session))
    monkeypatch.setattr(config, "EARLY_INTERVIEW", True)
    calls = []
    monkeypatch.setattr(worker, "interview", lambda s, turns: calls.append(("interview", s.id)) or {**GRADED, "part": "interview"})
    monkeypatch.setattr(worker.record, "grade", lambda note, case, asked, **kw: calls.append(("record", note.get("id"))) or {**GRADED, "part": "record"})
    return calls


def make(sid, status="note", ended_ago=60, submitted_ago=None, client_log=True, result=None):
    t = now()
    with store.SessionLocal() as db, db.begin():
        db.add(Session(id=sid, case_id="depression_risk", status=status, interview_started_at=t - timedelta(minutes=10),
                       interview_ended_at=t - timedelta(seconds=ended_ago), recording_parts=3, begin_received=1000.0,
                       submitted_at=None if submitted_ago is None else t - timedelta(seconds=submitted_ago),
                       note={"id": sid}, result=result or {}))
    raw = config.DATA / "raw" / sid
    (raw / "parts").mkdir(parents=True, exist_ok=True)
    if client_log:
        (raw / "client_log.json").write_text(json.dumps({"events": [{"t": 10.0, "type": "begin_sent"}, {"t": 300.0, "type": "finish"}]}))


def get(sid) -> Session:
    with store.SessionLocal() as db:
        return db.get(Session, sid)


def submit(sid):
    with store.SessionLocal() as db, db.begin():
        s = db.get(Session, sid)
        s.status, s.submitted_at = "submitted", now()


def drain():
    while worker.step():
        pass


def test_interview_is_graded_while_the_record_is_written_once_the_settle_delay_has_passed(empty_db):
    make("fresh", ended_ago=3)
    assert not worker.step()
    make("ready", ended_ago=60)
    assert worker.step()
    s = get("ready")
    assert s.status == "note" and s.graded_at is None
    assert s.result["interview"]["part"] == "interview" and "record" not in s.result
    assert not worker.step()  # the Record waits for the Student to submit it


def test_early_grading_waits_for_the_client_log_but_a_submitted_session_is_always_graded(empty_db):
    make("no-log", client_log=False)
    assert not worker.step()
    submit("no-log")
    drain()
    assert get("no-log").status == "done"


def test_old_or_disabled_note_sessions_are_not_graded_early(empty_db, monkeypatch):
    make("abandoned", ended_ago=2 * 3600)
    assert not worker.step()
    make("now", ended_ago=60)
    monkeypatch.setattr(config, "EARLY_INTERVIEW", False)
    assert not worker.step()


def test_submitted_sessions_come_first_record_before_interview_then_the_newest_note(empty_db):
    make("older-note", ended_ago=600)
    make("newer-note", ended_ago=60)
    make("submitted", status="submitted", ended_ago=900, submitted_ago=30)
    drain()
    assert empty_db == [("record", "submitted"), ("interview", "submitted"), ("interview", "newer-note"),
                        ("interview", "older-note")]


def test_the_session_is_done_when_its_last_part_is_graded_in_either_order(empty_db):
    make("early")
    worker.step()
    submit("early")
    assert get("early").status == "submitted"
    worker.step()
    s = get("early")
    assert s.status == "done" and s.graded_at is not None and s.error is None
    assert {p: r["part"] for p, r in s.result.items()} == {"interview": "interview", "record": "record"}

    make("late", status="submitted", submitted_ago=1)
    worker.step()
    assert get("late").status == "grading"
    worker.step()
    assert get("late").status == "done"


def test_a_failed_part_keeps_the_other_and_only_both_failing_fails_the_session(empty_db, monkeypatch):
    def boom(s, turns):
        raise RuntimeError("")  # a killed subprocess can leave no message

    monkeypatch.setattr(worker, "interview", boom)
    make("one", status="submitted", submitted_ago=1)
    drain()
    s = get("one")
    assert s.status == "done" and s.result["record"]["part"] == "record"
    assert s.result["interview"]["error"] and s.error.startswith("interview: ")

    monkeypatch.setattr(worker.record, "grade", lambda *a, **kw: 1 / 0)
    make("both", status="submitted", submitted_ago=1)
    drain()
    assert get("both").status == "failed"


def test_restart_requeues_an_interrupted_part_and_gives_up_after_the_second_interruption(empty_db):
    running = {"state": "running", "started_at": now().isoformat(), "attempt": 1}
    make("cut", status="submitted", submitted_ago=1, result={"interview": running, "record": {**GRADED, "part": "record"}})
    worker.recover()
    drain()
    assert get("cut").status == "done" and get("cut").result["interview"]["part"] == "interview"

    make("cut-twice", status="submitted", submitted_ago=1,
         result={"interview": {**running, "attempt": 2}, "record": {**GRADED, "part": "record"}})
    worker.recover()
    s = get("cut-twice")
    assert s.status == "done" and "interrupted" in s.result["interview"]["error"]


def test_sessions_graded_by_the_old_worker_are_left_alone(empty_db):
    make("old-done", status="done", submitted_ago=600, result={"interview": GRADED, "record": GRADED})
    make("old-queued", status="submitted", submitted_ago=5)
    worker.recover()
    drain()
    assert get("old-done").result == {"interview": GRADED, "record": GRADED}
    assert get("old-queued").status == "done"


def test_patient_log_leaves_out_what_the_patient_said_after_the_recording_stopped():
    s = Session(id="x", begin_received=1000.0)  # recording stopped at 1000 + (300 - 10) on the agent's clock
    turns = [Turn(speaker="patient", text="heard", t_start=1289.0, t_end=1292.0, cues=[]),
             Turn(speaker="patient", text="after the end", t_start=1291.0, t_end=1295.0, cues=["C3"])]
    log = worker.patient_log(s, turns, recording_end=worker.recording_end(s, {"events": [
        {"t": 10.0, "type": "begin_sent"}, {"t": 300.0, "type": "finish"}]}))
    assert [u["text"] for u in log["utterances"]] == ["heard"]
    assert worker.recording_end(s, {"events": [{"t": 10.0, "type": "begin_sent"}]}) is None


def test_a_patient_turn_arriving_during_grading_discards_the_result_and_grades_again(empty_db, monkeypatch):
    make("late-turn")
    runs = []

    def slow(s, turns):
        runs.append(len(turns))
        if len(runs) == 1:  # the agent posts one more turn while this runs
            with store.SessionLocal() as db, db.begin():
                db.add(Turn(session_id="late-turn", speaker="patient", text="still talking", t_start=1100.0, t_end=1101.0))
        return GRADED

    monkeypatch.setattr(worker, "interview", slow)
    worker.step()
    assert runs == [0, 1] and get("late-turn").result["interview"] == GRADED


def test_the_session_folder_is_emptied_before_the_interview_is_graded_again(empty_db, monkeypatch):
    make("rerun")
    stale = config.DATA / "sessions" / "rerun" / "out" / "transcribe.json"
    stale.parent.mkdir(parents=True)
    stale.write_text('{"trunc')
    seen = []

    def trainr(*args, timeout):
        seen.append(stale.exists())
        raise RuntimeError("stop")

    monkeypatch.undo()  # the real interview(), with the scorer faked
    monkeypatch.setattr(config, "EARLY_INTERVIEW", True)
    monkeypatch.setattr(worker, "trainr", trainr)
    worker.step()
    assert seen == [False] and "stop" in get("rerun").result["interview"]["error"]


def test_a_submitted_session_with_both_parts_already_graded_is_settled_at_start(empty_db):
    make("old-regrade", status="submitted", submitted_ago=5, result={"interview": GRADED, "record": GRADED})
    worker.recover()
    assert get("old-regrade").status == "done" and empty_db == []
