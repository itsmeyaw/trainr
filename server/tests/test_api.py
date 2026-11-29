import os
from pathlib import Path

from fastapi.testclient import TestClient

from trainr_server import api, db as store
from trainr_server.db import Session, now


def test_session_runs_from_door_note_to_submitted_note(monkeypatch):
    sent = []

    async def fake_dispatch(room, metadata):
        sent.append((room, metadata))

    monkeypatch.setattr(api, "dispatch_agent", fake_dispatch)
    data = Path(os.environ["DATA_DIR"])
    with TestClient(api.app) as c:
        sid = c.post("/api/sessions", json={"case_id": "depression_risk"}).json()["id"]
        door = c.get(f"/api/sessions/{sid}").json()
        assert door["status"] == "created" and door["case"]["identity"]["name"] == "Jordan Hayes"
        assert "facts" not in door["case"]  # the door note never shows the case's facts
        # A Case's title names what the Student should find ("... passive suicidal thoughts"): it never leaves the server.
        assert "title" not in door["case"] and all("title" not in x for x in c.get("/api/cases").json())
        labels = {x["id"]: x["label"] for x in c.get("/api/cases").json()}  # the two Jordan Hayes cards differ by it
        assert labels["depression_risk"] is None and labels["depression_risk_irritable"] == "Irritable"
        assert "suicid" not in c.get("/api/cases").text.lower() and "suicid" not in c.get(f"/api/sessions/{sid}").text.lower()
        assert c.get(door["case"]["portrait"]).headers["content-type"] == "image/jpeg"  # voice-only fallback picture

        assert c.post(f"/api/sessions/{sid}/connect").json()["token"]
        assert c.post(f"/api/sessions/{sid}/connect").status_code == 409  # a second "student" would end the first's call
        assert sent == [(f"trainr-{sid}", {"session_id": sid, "case_id": "depression_risk", "difficulty": "normal"})]

        assert c.post(f"/api/sessions/{sid}/recording?seq=1", content=b"late").status_code == 409
        for i, part in enumerate([b"webm-head", b"webm-rest"]):
            assert c.post(f"/api/sessions/{sid}/recording?seq={i}", content=part).status_code == 200
        assert c.post(f"/api/sessions/{sid}/recording?seq=0", content=b"webm-head").json()["parts"] == 2  # a retry
        events = [{"t": None, "type": "avatar_ready"}, {"t": 1.0, "type": "begin_sent"},
                  {"t": 30.0, "type": "avatar_behaviour", "id": "sigh"}]
        assert c.put(f"/api/sessions/{sid}/client-log", json={"events": events}).status_code == 200

        turn = {"speaker": "patient", "text": "Hello.", "t_start": 1.0, "t_end": 2.0, "cues": ["C3"]}
        assert c.post(f"/api/internal/sessions/{sid}/turns", json=turn).status_code == 403
        assert c.post(f"/api/internal/sessions/{sid}/turns", json=turn, headers={"X-Internal-Token": "test-token"}).status_code == 200

        assert c.post(f"/api/sessions/{sid}/submit").status_code == 409  # the note comes after the interview
        noting = c.post(f"/api/sessions/{sid}/end-interview").json()
        assert noting["status"] == "note" and noting["observed"] == []  # not shown before the note is submitted
        assert c.put(f"/api/sessions/{sid}/note", json={"sections": {"hpc": ["not", "text"]}}).status_code == 422
        assert c.put(f"/api/sessions/{sid}/note", json={"icd10": {"symptoms": {"sleep": "maybe"}}}).status_code == 422
        assert c.put(f"/api/sessions/{sid}/note", json={"icd10": {"symptoms": {"sleep": "absent", "guilt": True}}}).status_code == 200
        assert c.put(f"/api/sessions/{sid}/note", json={"sections": {"hpc": "Low mood."}}).status_code == 200
        done = c.post(f"/api/sessions/{sid}/submit").json()
        assert done["status"] == "submitted" and done["note"]["sections"]["hpc"] == "Low mood."
        assert done["observed"] == ["1. Sighed at 00:30."]

        (data / "sessions" / sid / "out").mkdir(parents=True)
        (data / "sessions" / sid / "out" / "report.html").write_text("<html></html>")
        assert c.get(f"/api/sessions/{sid}/files/out/report.html").status_code == 404  # not graded yet
        store.patch(sid, lambda s: setattr(s, "result", {"interview": {"grade": "C"}}))
        assert c.get(f"/api/sessions/{sid}/files/out/report.html").status_code == 200
        assert c.get(f"/api/sessions/{sid}/files/..%2F..%2Fraw%2F{sid}%2Fclient_log.json").status_code == 404
        assert c.get(f"/api/sessions/..%2Fraw/files/{sid}/client_log.json").status_code == 404
    parts = sorted((data / "raw" / sid / "parts").glob("*.webm"))
    assert [p.read_bytes() for p in parts] == [b"webm-head", b"webm-rest"]


def _graded_session(c, status, result, submitted=False, difficulty="normal") -> str:
    sid = c.post("/api/sessions", json={"case_id": "depression_risk", "difficulty": difficulty}).json()["id"]
    with store.SessionLocal() as db, db.begin():
        s = db.get(Session, sid)
        s.status, s.result, s.interview_ended_at = status, result, now()
        s.submitted_at = now() if submitted else None
    out = Path(os.environ["DATA_DIR"]) / "sessions" / sid
    (out / "out").mkdir(parents=True)
    for f in ("out/report.html", "out/report.json", "out/timeline.json", "student.mp4", "case.yaml"):
        (out / f).write_text("x")
    return sid


def test_the_interview_result_is_withheld_until_the_record_is_submitted():
    graded = {"grade": "C", "overall": 3.1}
    with TestClient(api.app) as c:
        sid = _graded_session(c, "note", {"interview": graded})
        s = c.get(f"/api/sessions/{sid}").json()
        assert s["result"] == {} and s["interview_grade"] is None and s["has_report"] is False
        assert c.get(f"/api/sessions/{sid}/files/out/report.html").status_code == 404

        s = c.post(f"/api/sessions/{sid}/submit").json()
        assert s["result"] == {"interview": graded} and s["interview_grade"] == "C" and s["has_report"] is True
        r = c.get(f"/api/sessions/{sid}/files/out/report.html")
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
        assert c.get(f"/api/sessions/{sid}/files/student.mp4").status_code == 200
        for f in ("out/report.json", "out/timeline.json"):  # the Report page reads its checks and evidence times
            assert c.get(f"/api/sessions/{sid}/files/{f}").status_code == 200
        assert c.get(f"/api/sessions/{sid}/files/case.yaml").status_code == 404  # the case file holds every fact of the Case


def test_a_hard_session_graded_early_keeps_its_difficulty():
    with TestClient(api.app) as c:
        sid = _graded_session(c, "note", {"interview": {"grade": "D", "overall": 2.4}}, difficulty="hard")
        s = c.get(f"/api/sessions/{sid}").json()
        assert s["difficulty"] == "hard" and s["result"] == {}  # graded while the Record is written, still withheld
        s = c.post(f"/api/sessions/{sid}/submit").json()
        assert s["difficulty"] == "hard" and s["interview_grade"] == "D"


def test_a_part_being_graded_is_not_shown_as_a_result():
    with TestClient(api.app) as c:
        sid = _graded_session(c, "grading", {"interview": {"state": "running", "attempt": 1}, "record": {"grade": "B"}},
                              submitted=True)
        s = c.get(f"/api/sessions/{sid}").json()
        assert s["result"] == {"record": {"grade": "B"}} and s["record_grade"] == "B"


def test_regrade_grades_again_only_the_failed_part_or_both_when_none_failed():
    ok, bad = {"grade": "B"}, {"error": "boom"}
    with TestClient(api.app) as c:
        sid = _graded_session(c, "done", {"interview": ok, "record": bad}, submitted=True)
        s = c.post(f"/api/sessions/{sid}/regrade").json()
        assert s["status"] == "submitted" and s["result"] == {"interview": ok} and s["error"] is None

        sid = _graded_session(c, "done", {"interview": ok, "record": ok}, submitted=True)
        assert c.post(f"/api/sessions/{sid}/regrade").json()["result"] == {}
        assert c.post(f"/api/sessions/{sid}/regrade").status_code == 409  # already waiting


def test_no_report_is_served_while_the_interview_is_graded_again():
    with TestClient(api.app) as c:
        sid = _graded_session(c, "grading", {"interview": {"state": "running", "attempt": 2}}, submitted=True)
        assert c.get(f"/api/sessions/{sid}").json()["has_report"] is False
        assert c.get(f"/api/sessions/{sid}/files/out/report.html").status_code == 404


def test_the_student_picks_the_difficulty_and_the_patient_gets_it(monkeypatch):
    sent = []

    async def fake_dispatch(room, metadata):
        sent.append(metadata)

    monkeypatch.setattr(api, "dispatch_agent", fake_dispatch)
    with TestClient(api.app) as c:
        assert c.post("/api/sessions", json={"case_id": "depression_risk", "difficulty": "brutal"}).status_code == 422
        s = c.post("/api/sessions", json={"case_id": "depression_risk", "difficulty": "hard"}).json()
        assert s["difficulty"] == "hard" and c.get(f"/api/sessions/{s['id']}").json()["difficulty"] == "hard"
        c.post(f"/api/sessions/{s['id']}/connect")
    assert sent[0]["difficulty"] == "hard"


def test_a_database_from_before_difficulty_gets_the_column(tmp_path):
    from sqlalchemy import create_engine, inspect, text

    from trainr_server import db

    old = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with old.begin() as conn:
        conn.execute(text("CREATE TABLE sessions (id VARCHAR(32) PRIMARY KEY, case_id VARCHAR(80))"))
        conn.execute(text("INSERT INTO sessions VALUES ('a', 'depression_risk')"))
    real, db.engine = db.engine, old
    try:
        db.init()
    finally:
        db.engine = real
    assert "difficulty" in {c["name"] for c in inspect(old).get_columns("sessions")}
    with old.connect() as conn:
        assert conn.execute(text("SELECT difficulty FROM sessions")).scalar() == "normal"
