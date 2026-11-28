import asyncio
import copy
from pathlib import Path

import yaml
from livekit.agents import llm

from trainr_agent import controller, pregen

CASE = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk.yaml").read_text())
SECRET = "easier not to wake up"  # from F09, the case's red flag


def history() -> llm.ChatContext:
    ctx = llm.ChatContext.empty()
    ctx.add_message(role="user", content="Thank you. What's brought you here today?")
    ctx.add_message(role="assistant", content="I've just been really low since I lost my job.")
    return ctx


def fake(log: list | None = None, fail: set[str] = frozenset()):
    """Stands in for Claude: answers with the canonical question it was given."""
    async def generate(ctx: llm.ChatContext):
        q = [m.text_content for m in ctx.items if m.type == "message" and m.role == "user"][-1]
        if log is not None:
            log.append(q)
        if any(f in q for f in fail):
            raise RuntimeError("ThrottlingException")
        await asyncio.sleep(0)
        yield "Reply to: "
        yield q
    return generate


def live(state: controller.State, labels: dict, text: str, interrupted: bool = False, ctx: llm.ChatContext | None = None):
    """What Patient.plan and Patient.llm_node compute for a real turn: instructions, guidance and the request's history."""
    st = copy.deepcopy(state)
    g = controller.step(CASE, st, labels, text, interrupted)
    req = (ctx or history()).copy()
    req.add_message(role="user", content=text)
    return controller.instructions(CASE, st), g.text, req


async def started(p: pregen.Pregen) -> None:
    await asyncio.gather(*(c.task for c in p.candidates), return_exceptions=True)


async def text(c: pregen.Candidate) -> str:
    return "".join([t async for t in c.stream()])


async def test_a_turn_with_the_same_plan_gets_the_candidate():
    state = controller.State(turn=2)
    p = pregen.Pregen(CASE, fake())
    p.refresh(state, history(), set())
    await started(p)
    hit = p.match(*live(state, controller.fallback_labels("And how have you been sleeping?"), "And how have you been sleeping?"))
    assert hit and hit.topic == "sleep"
    assert await text(hit) == "Reply to: How have you been sleeping?"


async def test_candidates_never_touch_the_state():
    state = controller.State(turn=4, openness=2, asked={"mood"}, cues=["C3"])
    before = copy.deepcopy(state.to_dict())
    p = pregen.Pregen(CASE, fake(), max_candidates=50)
    p.refresh(state, history(), {"mood"})
    await started(p)
    assert state.to_dict() == before


async def test_no_candidate_for_risk_topics_or_risk_cues():
    p = pregen.Pregen(CASE, fake(), max_candidates=50)
    assert {"suicidal_thoughts", "suicide_plan_intent_means", "past_self_harm_attempts"} <= pregen.blocked(CASE)
    # turn 6 with C1 and C3 delivered: C2, the risk cue, is due on a mood question
    for state in (controller.State(), controller.State(turn=6, asked={"mood"}, cues=["C1", "C3"])):
        p.refresh(state, history(), {"mood"})
        topics = {c.topic for c in p.candidates}
        assert not topics & pregen.blocked(CASE)
        assert all(SECRET not in c.guidance and SECRET not in c.instructions for c in p.candidates)
        assert all("what the point of carrying on" not in c.guidance for c in p.candidates)
    assert "mood" not in topics  # at turn 6 a mood question delivers C2: it is generated live
    p.clear()
    # a direct risk question has no candidate to hit
    state = controller.State(turn=2)
    p.refresh(state, history(), set())
    q = "Have you had any thoughts of ending your life?"
    assert p.match(*live(state, controller.fallback_labels(q), q)) is None
    p.clear()


async def test_stacked_interrupted_closing_and_mixed_turns_miss():
    state = controller.State(turn=2)
    p = pregen.Pregen(CASE, fake(), max_candidates=50)
    p.refresh(state, history(), set())
    await started(p)
    assert p.match(*live(state, {"sleep": 1.0}, "How are you sleeping?"))
    assert p.match(*live(state, {"sleep": 1.0}, "How are you sleeping? And eating?")) is None  # stacked
    assert p.match(*live(state, {"sleep": 1.0}, "How are you sleeping?", interrupted=True)) is None
    assert p.match(*live(state, {"sleep": 1.0, "closing": 0.9}, "Last thing, how's your sleep?")) is None
    assert p.match(*live(state, {"sleep": 1.0, "mood": 1.0}, "How's your mood and sleep?")) is None
    assert p.match(*live(state, {"sleep": 1.0, "acknowledges_feelings": 0.9}, "That's hard. How's sleep?")) is None


async def test_a_changed_history_misses_and_refresh_throws_candidates_away():
    state = controller.State(turn=2)
    p = pregen.Pregen(CASE, fake())
    p.refresh(state, history(), set())
    old = list(p.candidates)
    cut = history()
    cut.items[-1].content = ["I've just been really"]  # the student cut the patient off
    assert p.match(*live(state, {"sleep": 1.0}, "How are you sleeping?", ctx=cut)) is None
    p.refresh(state, cut, set())
    await asyncio.sleep(0)
    assert all(c.task.cancelled() or c.finished for c in old) and not set(map(id, old)) & set(map(id, p.candidates))
    await started(p)
    assert p.match(*live(state, {"sleep": 1.0}, "How are you sleeping?", ctx=cut))


async def test_throttled_candidates_are_dropped():
    state = controller.State(turn=2)
    p = pregen.Pregen(CASE, fake(fail={"sleeping"}))
    p.refresh(state, history(), set())
    await started(p)
    assert p.match(*live(state, {"sleep": 1.0}, "How are you sleeping?")) is None
    assert p.match(*live(state, {"mood": 1.0}, "How has your mood been?"))


async def test_load_is_capped_per_turn_and_in_flight():
    seen: list[str] = []
    running = peak = 0

    async def generate(ctx):
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.01)
        running -= 1
        seen.append(ctx.items[-1].text_content)
        yield "ok"

    p = pregen.Pregen(CASE, generate, max_candidates=5, concurrency=2)
    p.refresh(controller.State(turn=2), history(), set())
    await started(p)
    assert len(p.candidates) == len(seen) == 5 and peak == 2


def test_not_yet_asked_first_then_the_topic_just_asked():
    p = pregen.Pregen(CASE, fake())
    state = controller.State(asked={"identity_check", "mood", "sleep"})
    order = p.topics(state, {"sleep"})
    assert order[0] == "reason_for_visit" and order[-1] == "sleep" and "mood" not in order
    assert all(q.count("?") <= 1 for pair in pregen.QUESTIONS.values() for q in pair)  # one question: never "stacked"


async def test_a_candidate_streams_while_it_is_still_generating():
    gate = asyncio.Event()

    async def generate(ctx):
        yield "First. "
        await gate.wait()
        yield "Second."

    state = controller.State(turn=2)
    p = pregen.Pregen(CASE, generate, max_candidates=1)
    p.refresh(state, history(), set())
    await asyncio.sleep(0.01)
    c = p.candidates[0]
    got = []

    async def read():
        async for t in c.stream():
            got.append(t)

    reader = asyncio.create_task(read())
    await asyncio.sleep(0.01)
    assert got == ["First. "] and not c.finished
    gate.set()
    await reader
    assert got == ["First. ", "Second."]


def test_off_by_default(monkeypatch):
    monkeypatch.setattr(pregen, "ENABLED", False)
    assert pregen.of(object()) is None
