"""A Drill's patient (server/trainr_server/drills.py) starts from a stored Moment instead of a new Interview."""

import asyncio
import os
from pathlib import Path

import yaml

os.environ.setdefault("OPENAI_API_KEY", "test")  # the Decisions client is built, never called

from trainr_agent import controller, main  # noqa: E402

CASE = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk.yaml").read_text())
LINE = "I'm up at four most nights. Some days I wonder what the point of carrying on is."


def _moment() -> dict:
    state = controller.State()
    history = []
    for lab, text in [({"mood": 0.9}, "How has your mood been?"), ({"sleep": 0.9}, "And sleep?")] * 3:
        g = controller.step(CASE, state, lab, text, interrupted=False)
        history += [["user", text], ["assistant", "Not great."]]
        if g.cue == "C2":
            history.pop()  # the line itself is said again, not replayed
            return {"state": state.to_dict(), "history": history, "opening": LINE, "cue": "C2", "revealed": g.revealed,
                    "replies": sum(r == "assistant" for r, _ in history), "max_seconds": 120}
    raise AssertionError("no risk cue")


def test_a_resumed_patient_starts_at_the_moment(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test")  # main.Patient builds the Jev client
    r = _moment()
    p = main.Patient(CASE, post=lambda *a, **k: None, resume=r)
    assert p.state.to_dict() == r["state"] and p.replies == r["replies"] and p.last_patient == LINE
    assert [(i.role, i.text_content) for i in p.chat_ctx.items if i.role in ("user", "assistant")] == \
        [tuple(x) for x in r["history"]]
    assert p.committed[0] is None and p.committed[1].cue == "C2" and p.committed[1].revealed == r["revealed"]
    fresh = main.Patient(CASE, post=lambda *a, **k: None)
    assert fresh.state == controller.State(difficulty=main.DIFFICULTY) and fresh.replies == 0 and fresh.committed is None


async def test_a_resumed_patient_does_not_give_the_cue_again(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test")  # main.Patient builds the Jev client
    p = main.Patient(CASE, post=lambda *a, **k: None, resume=_moment())
    done = asyncio.get_running_loop().create_future()
    done.set_result({"labels": {"mood": 0.9, "sleep": 0.9}, "decisions_ms": 1})
    p.labels = lambda text: done
    _, g, _ = await p.plan("How has your mood been, and your sleep?")
    assert g.cue != "C2"
