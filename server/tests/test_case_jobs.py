import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import delete
from test_casegen import DESCRIPTION, Fake, fake_sources  # noqa: F401  (fixture)

from trainr_server import db as store
from trainr_server.api import app
from trainr_server.casegen import jobs, worker
from trainr_server.casegen.jobs import CaseJob


@pytest.fixture
def client():
    with TestClient(app) as c:
        with store.SessionLocal() as db, db.begin():
            db.execute(delete(CaseJob))
        yield c


def make(client, fake=None):
    r = client.post("/api/case-jobs", json={"description": DESCRIPTION})
    assert r.status_code == 201, r.text
    job = worker.claim()
    worker.run_job(job, InMemorySaver(), models=fake or Fake())
    return client.get(f"/api/case-jobs/{r.json()['id']}").json()


def test_job_runs_to_a_draft_that_is_not_playable_until_published(client, fake_sources):
    j = make(client)
    assert j["status"] == "review" and j["step"] == "rehearse"
    rv = j["review"]
    assert rv["icd10"]["expected_code"] == "F32.1"
    assert any(f["sources"] and f["sources"][0]["license"] for f in rv["facts"])
    assert j["case_id"] not in {c["id"] for c in client.get("/api/cases").json()}

    assert client.post(f"/api/case-jobs/{j['id']}/publish").json()["status"] == "published"
    listed = {c["id"]: c for c in client.get("/api/cases").json()}
    assert listed[j["case_id"]]["generated"] is True
    s = client.post("/api/sessions", json={"case_id": j["case_id"]})
    assert s.status_code == 200, s.text  # a student can start a session on it


def test_failed_job_says_why_and_saves_nothing(client, fake_sources):
    j = make(client, Fake(diagnosis="bipolar"))
    assert j["status"] == "failed" and "first depressive episode" in j["error"]
    assert j["case_id"] is None and j["review"] is None
    assert client.post(f"/api/case-jobs/{j['id']}/publish").status_code == 409


def test_one_job_at_a_time_and_a_daily_cap(client, monkeypatch):
    assert client.post("/api/case-jobs", json={"description": DESCRIPTION}).status_code == 201
    assert client.post("/api/case-jobs", json={"description": DESCRIPTION}).status_code == 409
    with store.SessionLocal() as db, db.begin():
        db.execute(delete(CaseJob))
    monkeypatch.setattr(jobs, "DAILY_LIMIT", 0)
    monkeypatch.setattr("trainr_server.casegen.api.DAILY_LIMIT", 0)
    assert client.post("/api/case-jobs", json={"description": DESCRIPTION}).status_code == 429


def test_too_short_a_description_is_refused(client):
    assert client.post("/api/case-jobs", json={"description": "sad man"}).status_code == 422


def test_discard_removes_the_draft(client, fake_sources):
    j = make(client)
    assert jobs.draft_path(j["case_id"]).is_file()
    assert client.post(f"/api/case-jobs/{j['id']}/discard").json()["status"] == "discarded"
    assert not jobs.draft_path(j["case_id"]).exists()


def test_publish_without_the_draft_file_is_refused(client, fake_sources):
    j = make(client)
    jobs.draft_path(j["case_id"]).unlink()
    assert client.post(f"/api/case-jobs/{j['id']}/publish").status_code == 409
