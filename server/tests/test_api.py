import os
from pathlib import Path

from fastapi.testclient import TestClient

from trainr_server import api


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
        assert c.get(door["case"]["portrait"]).headers["content-type"] == "image/jpeg"  # voice-only fallback picture

        assert c.post(f"/api/sessions/{sid}/connect").json()["token"]
        assert c.post(f"/api/sessions/{sid}/connect").status_code == 409  # a second "student" would end the first's call
        assert sent == [(f"trainr-{sid}", {"session_id": sid, "case_id": "depression_risk", "difficulty": "normal"})]

        assert c.post(f"/api/sessions/{sid}/recording?seq=1", content=b"late").status_code == 409
        for i, part in enumerate([b"webm-head", b"webm-rest"]):
            assert c.post(f"/api/sessions/{sid}/recording?seq={i}", content=part).status_code == 200
        assert c.post(f"/api/sessions/{sid}/recording?seq=0", content=b"webm-head").json()["parts"] == 2  # a retry
        assert c.put(f"/api/sessions/{sid}/client-log", json={"events": [{"t": 1.0, "type": "begin_sent"}]}).status_code == 200

        turn = {"speaker": "patient", "text": "Hello.", "t_start": 1.0, "t_end": 2.0, "cues": ["C3"]}
        assert c.post(f"/api/internal/sessions/{sid}/turns", json=turn).status_code == 403
        assert c.post(f"/api/internal/sessions/{sid}/turns", json=turn, headers={"X-Internal-Token": "test-token"}).status_code == 200

        assert c.post(f"/api/sessions/{sid}/submit").status_code == 409  # the note comes after the interview
        assert c.post(f"/api/sessions/{sid}/end-interview").json()["status"] == "note"
        assert c.put(f"/api/sessions/{sid}/note", json={"sections": {"hpc": ["not", "text"]}}).status_code == 422
        assert c.put(f"/api/sessions/{sid}/note", json={"icd10": {"symptoms": {"sleep": "maybe"}}}).status_code == 422
        assert c.put(f"/api/sessions/{sid}/note", json={"icd10": {"symptoms": {"sleep": "absent", "guilt": True}}}).status_code == 200
        assert c.put(f"/api/sessions/{sid}/note", json={"sections": {"hpc": "Low mood."}}).status_code == 200
        done = c.post(f"/api/sessions/{sid}/submit").json()
        assert done["status"] == "submitted" and done["note"]["sections"]["hpc"] == "Low mood."

        (data / "sessions" / sid / "out").mkdir(parents=True)
        (data / "sessions" / sid / "out" / "report.html").write_text("<html></html>")
        assert c.get(f"/api/sessions/{sid}/files/out/report.html").status_code == 200
        assert c.get(f"/api/sessions/{sid}/files/..%2F..%2Fraw%2F{sid}%2Fclient_log.json").status_code == 404
        assert c.get(f"/api/sessions/..%2Fraw/files/{sid}/client_log.json").status_code == 404
    parts = sorted((data / "raw" / sid / "parts").glob("*.webm"))
    assert [p.read_bytes() for p in parts] == [b"webm-head", b"webm-rest"]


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
