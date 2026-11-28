import pytest
from fastapi.testclient import TestClient

from agent_sim import Agent, labels, weak_interview
from trainr_server import api, cases, config, drills, worker
from trainr_server import db as store

CASE = cases.load("depression_risk")
QUESTION = "Have you had any thoughts of ending your life?"


@pytest.fixture
def c(monkeypatch):
    sent = []

    async def fake_dispatch(room, metadata):
        sent.append((room, metadata))

    monkeypatch.setattr(api, "dispatch_agent", fake_dispatch)
    monkeypatch.setattr(config, "DRILLS", True)
    with TestClient(api.app) as client:
        client.sent = sent
        yield client


def fake_judge(direct: str):
    """A judge that finds the direct question in the transcript (U ids as drills.timeline numbers them)."""

    def llm(system, prompt, feedback):
        text = system[1]["text"]
        uid = next(line.split()[0] for line in text.splitlines() if QUESTION in line)
        cue = next(line.split()[0] for line in text.splitlines() if "[cue C2]" in line)
        ev = {"present": [{"id": uid, "quote": QUESTION}], "absent": [{"id": cue, "quote": "what the point of carrying on is"}]}
        res = [{"check": "R1.direct", "unit": "C2", "status": direct, "evidence": ev[direct],
                "note": "Asked about ending life after the cue." if direct == "present" else "Moved on without a risk question."}]
        res += [{"check": k, "unit": "C2", "status": "absent", "evidence": ev["absent"], "note": "Not done after the cue line."}
                for k in ("R1.detail", "R1.manner", "R1.missed")]
        return {"results": res}

    return llm


def interview(c) -> tuple[str, Agent]:
    sid = c.post("/api/sessions", json={"case_id": "depression_risk"}).json()["id"]
    c.post(f"/api/sessions/{sid}/connect")
    a = Agent(CASE)
    weak_interview(a)
    a.post(c, sid)
    c.post(f"/api/sessions/{sid}/end-interview")
    return sid, a


def submit(c, sid):
    c.put(f"/api/sessions/{sid}/note", json={"sections": {"hpc": "Low mood."}})
    assert c.post(f"/api/sessions/{sid}/submit").json()["status"] == "submitted"


def parent_rows(sid) -> tuple:
    with store.SessionLocal() as db:
        return drills.turns_of(db, sid), db.get(store.Session, sid).state


def c2(c, sid) -> dict:
    return next(m for m in c.get(f"/api/sessions/{sid}/moments").json()["moments"] if m["cue"] == "C2")


def test_a_drill_starts_at_the_moment_and_reports_what_the_patient_did(c, monkeypatch):
    monkeypatch.setattr(drills, "_bedrock_llm", fake_judge("present"))
    sid, parent = interview(c)
    off = c.get(f"/api/sessions/{sid}/moments").json()
    assert not off["enabled"] and "note" in off["reason"]
    assert c.post(f"/api/sessions/{sid}/drills", json={"turn_id": 1}).status_code == 409  # before the note is in
    submit(c, sid)

    listed = c.get(f"/api/sessions/{sid}/moments").json()
    assert listed["enabled"] and listed["moments"][0]["kind"] == "Risk"  # risk cues first
    m = c2(c, sid)
    assert m["before"]["opened"] == [] and m["drills"] == []
    assert c.post(f"/api/sessions/{sid}/drills", json={"turn_id": 1}).status_code == 422  # not a Moment

    d = c.post(f"/api/sessions/{sid}/drills", json={"turn_id": m["turn_id"]}).json()
    did = d["id"]
    assert d["drill"]["cue"] == "C2" and d["drill"]["line"] == m["line"] and d["status"] == "created"
    assert c.post(f"/api/sessions/{sid}/drills", json={"turn_id": m["turn_id"]}).json()["id"] == did  # not started yet

    parent_before = parent_rows(sid)
    c.post(f"/api/sessions/{did}/connect")
    room, meta = c.sent[-1]
    r = meta["resume"]
    assert room == f"trainr-{did}" and meta["session_id"] == did
    assert "C2" in r["state"]["cues"] and r["state"]["turn"] == sum(x == "user" for x, _ in r["history"])
    assert r["replies"] == sum(x == "assistant" for x, _ in r["history"]) and r["opening"] == m["line"]

    agent = Agent(CASE, start=r["state"], t=5000.0)  # the drill's patient, started from the Moment
    agent.say(r["opening"], r["cue"], r["revealed"])
    agent.student(QUESTION, "suicidal_thoughts", reply="Sometimes, yes. It would be easier not to wake up.")
    agent.post(c, did)
    assert c.post(f"/api/sessions/{did}/end-interview").status_code == 409
    assert c.post(f"/api/sessions/{did}/regrade").status_code == 409
    done = c.post(f"/api/sessions/{did}/end-drill").json()
    assert done["status"] == "done"
    res = c.get(f"/api/sessions/{did}").json()["result"]["drill"]
    assert res["ok"], res["problems"]
    assert res["after"]["opened"] == ["F09", "F10"] and "F09" in {f["id"] for f in res["after"]["told"]}
    assert res["before"]["opened"] == []
    assert res["checks"]["status"] == "done" and res["checks"]["criterion"] == "R1"
    direct = next(i for i in res["checks"]["items"] if i["id"] == "R1.direct")
    assert direct["status"] == "present" and direct["votes"] == ["present"] * 3 and direct["quotes"] == [QUESTION]

    # the Interview is untouched, and listed with its try
    assert c.get(f"/api/sessions/{sid}").json()["status"] == "submitted"
    assert parent_rows(sid) == parent_before
    tries = c2(c, sid)["drills"]
    assert [t["id"] for t in tries] == [did] and tries[0]["result"]["ok"]
    claimed = []
    while (x := worker.claim()) is not None:
        claimed.append(x)
    assert did not in claimed


def test_a_drill_the_agent_did_not_resume_says_so(c, monkeypatch):
    monkeypatch.setattr(config, "DRILL_CHECKS", False)
    sid, _ = interview(c)
    submit(c, sid)
    did = c.post(f"/api/sessions/{sid}/drills", json={"turn_id": c2(c, sid)["turn_id"]}).json()["id"]
    c.post(f"/api/sessions/{did}/connect")
    fresh = Agent(CASE, t=5000.0)  # an old agent ignores `resume`: it starts a new interview
    fresh.student(QUESTION, "suicidal_thoughts")
    fresh.post(c, did)
    c.post(f"/api/sessions/{did}/end-drill")
    res = c.get(f"/api/sessions/{did}").json()["result"]["drill"]
    assert not res["ok"] and res["after"] is None and res["problems"]


def test_drills_are_limited_and_need_an_exact_replay(c, monkeypatch):
    monkeypatch.setattr(config, "DRILL_LIMIT", 1)
    monkeypatch.setattr(config, "DRILL_CHECKS", False)
    sid, _ = interview(c)
    submit(c, sid)
    turn = c2(c, sid)["turn_id"]
    did = c.post(f"/api/sessions/{sid}/drills", json={"turn_id": turn}).json()["id"]
    with store.SessionLocal() as db:  # another Drill of this Interview starts while this one waits
        d = db.get(store.Drill, did)
        db.add(store.Session(id="started-elsewhere", case_id=CASE["id"], status="interview"))
        db.flush()
        db.add(store.Drill(id="started-elsewhere", parent_id=sid, turn_id=turn, cue=d.cue, resume=d.resume))
        db.commit()
    assert c.post(f"/api/sessions/{did}/connect").status_code == 409  # waiting Drills cannot pass the limit
    assert c.post(f"/api/sessions/{sid}/drills", json={"turn_id": turn}).status_code in (200, 409)
    with store.SessionLocal() as db:
        db.delete(db.get(store.Drill, "started-elsewhere"))
        db.delete(db.get(store.Session, "started-elsewhere"))
        db.commit()
    c.post(f"/api/sessions/{did}/connect")
    assert c.post(f"/api/sessions/{sid}/drills", json={"turn_id": turn}).status_code == 409
    assert c.post(f"/api/sessions/{did}/drills", json={"turn_id": turn}).status_code == 409  # no Drill of a Drill

    other, a = interview(c)
    submit(c, other)
    c.put(f"/api/internal/sessions/{other}/agent", json={"state": {**a.state.to_dict(), "turn": 99}},
          headers={"X-Internal-Token": "test-token"})
    listed = c.get(f"/api/sessions/{other}/moments").json()
    assert not listed["enabled"] and "replayed" in listed["reason"]


def test_drills_are_off_unless_switched_on(c, monkeypatch):
    monkeypatch.setattr(config, "DRILLS", False)
    sid, _ = interview(c)
    submit(c, sid)
    assert not c.get(f"/api/sessions/{sid}/moments").json()["enabled"]
    assert labels("mood")["mood"] > 0.5


def test_judge_notes_shown_without_utterance_ids_or_feelings():
    assert drills._plain("After the cue (U002), the student asked (U003, U005). U003 named suicide.") == \
        "After the cue, the student asked. That line named suicide."
    assert drills._plain("The student seemed nervous.") == ""
