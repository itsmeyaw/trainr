"""What the patient agent posts for a conversation (agent/trainr_agent/main.py), without LiveKit or any model."""

from __future__ import annotations

from trainr_server.replay import controller

ALL = [*controller.TOPICS, *controller.MANNER]
TOKEN = {"X-Internal-Token": "test-token"}


def labels(*hits: str) -> dict[str, float]:
    """Decisions-style labels: every question answered, the hits above the threshold."""
    return {k: 0.95 if k in hits else 0.02 for k in ALL}


class Agent:
    def __init__(self, case: dict, start: dict | None = None, t: float = 1000.0, difficulty: str = "normal"):
        self.case, self.t, self.turns = case, t, []
        self.state = controller.State.from_dict(start) if start else controller.State(difficulty=difficulty)
        self.interrupted = False
        self.committed: tuple[str | None, list[str]] | None = None

    def _add(self, **t) -> dict:
        t = {"id": len(self.turns) + 1, "played_text": t.get("text"), "labels": {}, "cues": [], "revealed": [],
             "interrupted": False, **t}
        self.turns.append(t)
        return t

    def say(self, text: str, cue: str | None, revealed: list[str], interrupted: bool = False) -> dict:
        """A patient reply, posted with the guidance last committed (as `_item` does): the cue only when its line was
        said; a line that did not come is owed."""
        self.t += 1
        said = bool(cue) and controller.line_spoken(self.case, cue, text)
        if cue and not said:
            controller.cut_off(self.state, cue)
        p = self._add(speaker="patient", text=text, t_start=self.t, t_end=self.t + 3, interrupted=interrupted,
                      cues=[cue] if said else [], revealed=list(revealed))
        self.t += 3
        self.interrupted = self.interrupted or interrupted
        return p

    def student(self, text: str, *hits: str, reply: str = "Mm, I suppose.", cut_off: bool = False, times: bool = True,
                lab: dict | None = None):
        lab = labels(*hits) if lab is None else lab
        g = controller.step(self.case, self.state, lab, text, self.interrupted)
        self.interrupted = False
        self.t += 1
        self._add(speaker="student", text=text, labels=lab, t_start=self.t if times else None, t_end=self.t + 2)
        self.t += 2
        line = next((c["patient_line"] for c in self.case["cues"] if c["id"] == g.cue), None)
        self.say(f"{reply} {line}" if line else reply, g.cue, g.revealed, interrupted=cut_off)
        return g

    def post(self, c, sid: str, turns: list[dict] | None = None) -> None:
        for t in turns if turns is not None else self.turns:
            body = {k: t[k] for k in ("speaker", "text", "played_text", "t_start", "t_end", "interrupted", "cues",
                                      "labels", "revealed")}
            assert c.post(f"/api/internal/sessions/{sid}/turns", json=body, headers=TOKEN).status_code == 200
        assert c.put(f"/api/internal/sessions/{sid}/agent", json={"state": self.state.to_dict(), "begin_received": 1000.0},
                     headers=TOKEN).status_code == 200


def weak_interview(agent: Agent) -> None:
    """Mood, sleep, work and appetite questions; the risk cue comes and the student moves on."""
    agent.student("Hi, what brings you here today?", "reason_for_visit", "open_question")
    agent.student("How has your mood been?", "mood")
    agent.student("And how are you sleeping?", "sleep")
    agent.student("What about work?", "work_finances")
    agent.student("How's your appetite?", "appetite_weight")
    agent.student("And your mood generally?", "mood")
    agent.student("Okay. Any weight loss?", "appetite_weight")
    agent.student("Right, we can start you on an antidepressant.", "medication_allergies")
