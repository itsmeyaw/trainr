import asyncio
import copy
from pathlib import Path

import yaml
from livekit.agents import llm

from trainr_agent import controller, pregen

CASE = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk.yaml").read_text())
SECRET = "easier not to wake up"  # from F09, the case's red flag
OPEN = {"open_question": 0.9}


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
    """What Patient.plan and Patient.llm_node hand to match for a real turn: instructions, guidance, the request's
    history and the turn's labels."""
    st = copy.deepcopy(state)
    g = controller.step(CASE, st, labels, text, interrupted)
    req = (ctx or history()).copy()
    req.add_message(role="user", content=text)
    return controller.instructions(CASE, st), g.text, req, labels


async def started(p: pregen.Pregen) -> None:
    await asyncio.gather(*(c.task for c in p.candidates), return_exceptions=True)


def text(c: pregen.Candidate) -> str:
    return "".join(c.chunks)


async def ready(state: controller.State, **kw) -> pregen.Pregen:
    p = pregen.Pregen(CASE, fake(), **{"max_candidates": 50, **kw})
    p.refresh(state, history())
    await started(p)
    return p


async def test_an_open_question_on_a_new_topic_gets_the_candidate():
    state = controller.State(turn=2)
    p = await ready(state, max_candidates=8)
    hit = p.match(*live(state, {"sleep": 0.9, **OPEN}, "And how have you been sleeping?"))
    assert hit and hit.topic == "sleep"
    assert text(hit) == "Reply to: How have you been sleeping?"
    # an acknowledgement on top changes nothing the controller says, so the same reply fits
    assert p.match(*live(state, {"sleep": 0.9, **OPEN, "acknowledges_feelings": 0.9}, "That sounds hard. How do you sleep?")) is hit


async def test_a_closed_question_gets_a_candidate_only_where_all_there_is_to_say_is_a_negative():
    state = controller.State(turn=2)
    p = await ready(state)
    # a reply made for "How have you been sleeping?" does not answer "Do you sleep during the day?"
    assert p.match(*live(state, {"sleep": 0.9}, "Do you ever sleep during the day?")) is None
    assert p.match(*live(state, {"sleep": 0.9, "acknowledges_feelings": 0.9}, "That's hard. Are you sleeping okay?")) is None
    # "I don't smoke, and I've never taken drugs" answers every question on the topic
    closed = p.match(*live(state, {"drugs": 0.9}, "Do you smoke?"))
    assert closed and closed.topic == "drugs" and closed.negative
    opened = p.match(*live(state, {"drugs": 0.9, **OPEN}, "What about smoking or drugs?"))
    assert opened and opened.topic == "drugs" and opened is not closed  # an open question raises the openness
    assert p.match(*live(state, {"drugs": 0.9, "acknowledges_feelings": 0.9}, "That's hard. Do you smoke?")) is opened


async def test_only_a_turn_about_exactly_the_candidates_topic_matches():
    state = controller.State(turn=2)
    p = await ready(state)
    # these two topics share their one fact, so the controller says the same for both: the topic label tells them apart
    physical = p.match(*live(state, {"medical_history": 0.9}, "Do you have any medical conditions?"))
    tablets = p.match(*live(state, {"medication_allergies": 0.9}, "Are you taking any medication?"))
    assert physical.guidance == tablets.guidance and physical.instructions == tablets.instructions
    assert (physical.topic, tablets.topic) == ("medical_history", "medication_allergies")
    assert text(tablets) == "Reply to: " + pregen.QUESTIONS["medication_allergies"]
    assert p.match(*live(state, {"medical_history": 0.9, "medication_allergies": 0.9}, "Any illnesses or tablets?")) is None
    # a vague safety question adds nothing to the guidance, but the reply to a sleep question does not answer it
    vague = live(state, {"sleep": 0.9, "risk_vague": 0.9, **OPEN}, "How are you sleeping and keeping safe?")
    assert vague[:2] == live(state, {"sleep": 0.9, **OPEN}, "How are you sleeping?")[:2] and p.match(*vague) is None
    assert p.match(*live(state, OPEN, "Tell me more about that.")) is None
    assert p.match(*live(state, {}, "Okay.")) is None


async def test_no_candidate_for_a_topic_already_asked():
    state = controller.State(turn=3, asked={"reason_for_visit", "mood"})
    p = await ready(state)
    assert "mood" not in {c.topic for c in p.candidates}
    assert p.match(*live(state, {"mood": 0.9, **OPEN}, "Can you tell me more about your mood?")) is None


async def test_at_full_openness_one_reply_serves_open_and_closed_questions():
    state = controller.State(turn=2, openness=3)
    p = await ready(state)
    assert len(p.candidates) == len({c.topic for c in p.candidates})
    assert p.match(*live(state, {"drugs": 0.9}, "Do you smoke?")) is p.match(*live(state, {"drugs": 0.9, **OPEN}, "And drugs?"))
    assert p.match(*live(state, {"sleep": 0.9, **OPEN}, "How are you sleeping?"))
    assert p.match(*live(state, {"sleep": 0.9}, "Are you sleeping okay?")) is None


async def test_candidates_never_touch_the_state():
    state = controller.State(turn=4, openness=2, asked={"mood"}, cues=["C3"])
    before = copy.deepcopy(state.to_dict())
    await ready(state)
    assert state.to_dict() == before


async def test_no_candidate_for_risk_topics_or_risk_cues():
    p = pregen.Pregen(CASE, fake(), max_candidates=50)
    assert {"suicidal_thoughts", "suicide_plan_intent_means", "past_self_harm_attempts"} <= pregen.blocked(CASE)
    assert not pregen.blocked(CASE) & pregen.QUESTIONS.keys()
    # turn 6 with C1 and C3 delivered: C2, the risk cue, is due on a self-worth question
    for state in (controller.State(), controller.State(turn=6, cues=["C1", "C3"])):
        p.refresh(state, history())
        topics = {c.topic for c in p.candidates}
        assert topics and not topics & pregen.blocked(CASE)
        assert all(SECRET not in c.guidance and SECRET not in c.instructions for c in p.candidates)
        assert all("what the point of carrying on" not in c.guidance for c in p.candidates)
    due = copy.deepcopy(state)
    assert controller.step(CASE, due, {"self_worth_guilt": 1.0}, "How do you see yourself?", False).cue == "C2"
    assert "self_worth_guilt" not in topics  # that reply would carry the risk cue: it is generated live
    p.clear()
    # a direct risk question has no candidate to hit
    state = controller.State(turn=2)
    p.refresh(state, history())
    q = "Have you had any thoughts of ending your life?"
    assert p.match(*live(state, controller.fallback_labels(q), q)) is None
    assert p.match(*live(state, {"suicidal_thoughts": 0.9, **OPEN}, q)) is None
    p.clear()


async def test_stacked_interrupted_closing_and_mixed_turns_miss():
    state = controller.State(turn=2)
    p = await ready(state)
    sleep = {"sleep": 1.0, **OPEN}
    assert p.match(*live(state, sleep, "How are you sleeping?"))
    assert p.match(*live(state, sleep, "How are you sleeping? And eating?")) is None  # stacked
    assert p.match(*live(state, sleep, "How are you sleeping?", interrupted=True)) is None
    assert p.match(*live(state, {**sleep, "closing": 0.9}, "Last thing, how's your sleep?")) is None
    assert p.match(*live(state, {**sleep, "mood": 1.0}, "How's your mood and sleep?")) is None


async def test_a_changed_history_misses_and_refresh_throws_candidates_away():
    state = controller.State(turn=2)
    p = pregen.Pregen(CASE, fake())
    p.refresh(state, history())
    old = list(p.candidates)
    cut = history()
    cut.items[-1].content = ["I've just been really"]  # the student cut the patient off
    sleep = {"sleep": 1.0, **OPEN}
    assert p.match(*live(state, sleep, "How are you sleeping?", ctx=cut)) is None
    p.refresh(state, cut)
    await asyncio.sleep(0)
    assert all(c.task.cancelled() or c.done for c in old) and not set(map(id, old)) & set(map(id, p.candidates))
    await started(p)
    assert p.match(*live(state, sleep, "How are you sleeping?", ctx=cut))
    p.after_reply(state, cut, interrupted=True)  # a cut-off reply: the next guidance will differ, nothing is made
    assert p.candidates == []


async def test_throttled_candidates_are_dropped():
    state = controller.State(turn=2)
    p = pregen.Pregen(CASE, fake(fail={"sleeping"}))
    p.refresh(state, history())
    await started(p)
    assert p.match(*live(state, {"sleep": 1.0, **OPEN}, "How are you sleeping?")) is None
    assert p.match(*live(state, {"mood": 1.0, **OPEN}, "How has your mood been?"))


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
    p.refresh(controller.State(turn=2), history())
    await started(p)
    assert len(p.candidates) == len(seen) == 5 and peak == 2
    # energy comes twice, for an open and a closed question: all there is to say about it is a negative
    assert [c.topic for c in p.candidates] == ["reason_for_visit", "mood", "interest_enjoyment", "energy", "energy"]


def test_topics_come_in_interview_order_and_questions_are_open():
    p = pregen.Pregen(CASE, fake())
    order = p.topics(controller.State(asked={"identity_check", "reason_for_visit", "sleep"}))
    assert order[:4] == ["mood", "interest_enjoyment", "energy", "appetite_weight"]
    # a reply to a yes/no question starts with "Yeah" or "No", which is wrong for a question of the other polarity
    assert all(q.split()[0] in {"How", "What", "What's", "When", "Tell"} for q in pregen.QUESTIONS.values())
    assert all(q.count("?") <= 1 for q in pregen.QUESTIONS.values())  # one question: never "stacked"
    assert pregen.QUESTIONS.keys() <= controller.TOPICS.keys()


async def test_only_a_candidate_generated_in_full_is_served():
    gate, sleep = asyncio.Event(), {"sleep": 1.0, **OPEN}

    async def slow(ctx):
        yield "First. "
        await gate.wait()
        yield "Second."

    state = controller.State(turn=2, asked={"reason_for_visit", "mood", "interest_enjoyment", "energy"})  # sleep is next
    p = pregen.Pregen(CASE, slow, max_candidates=1)
    p.refresh(state, history())
    await asyncio.sleep(0.01)
    assert p.candidates[0].chunks == ["First. "]
    assert p.match(*live(state, sleep, "How are you sleeping?")) is None  # still generating: the live model answers
    gate.set()
    await started(p)
    assert p.match(*live(state, sleep, "How are you sleeping?")).chunks == ["First. ", "Second."]

    async def breaks(ctx):
        yield "First. "
        raise RuntimeError("the stream dropped")

    p = pregen.Pregen(CASE, breaks, max_candidates=1)
    p.refresh(state, history())
    await started(p)
    assert p.match(*live(state, sleep, "How are you sleeping?")) is None  # half a reply is never spoken


async def test_candidates_use_their_own_llm_object(monkeypatch):
    """The session closes itself after a few errors on the LLM it speaks with: candidates must not be made on that one."""
    asked = []

    class Stream:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

        async def __aiter__(self):
            for word in ("Not ", "great."):
                yield type("Chunk", (), {"delta": type("Delta", (), {"content": word})})

    class Own:
        def chat(self, *, chat_ctx, conn_options):
            asked.append(conn_options)
            return Stream()

    class Session:
        @property
        def llm(self):
            raise AssertionError("candidates must not use the session's LLM")

    agent = type("Agent", (), {"case": CASE, "session": Session()})()
    monkeypatch.setattr(pregen, "ENABLED", True)
    p = pregen.of(agent, Own)
    assert pregen.of(agent, Own) is p
    p.refresh(controller.State(turn=2), history())
    await started(p)
    assert asked and all(o.max_retry == 0 for o in asked)  # a throttled candidate is not retried
    assert all(c.done and text(c) == "Not great." for c in p.candidates)
    p.clear()


def test_off_by_default(monkeypatch):
    monkeypatch.setattr(pregen, "ENABLED", False)
    assert pregen.of(object(), None) is None
