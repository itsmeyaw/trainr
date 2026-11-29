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


def fake(log: list | None = None, fail: set[str] = frozenset(), says: dict[str, str] | None = None):
    """Stands in for Claude: answers with the canonical question it was given, or with what `says` gives for it."""
    async def generate(ctx: llm.ChatContext):
        q = [m.text_content for m in ctx.items if m.type == "message" and m.role == "user"][-1]
        if log is not None:
            log.append(q)
        if any(f in q for f in fail):
            raise RuntimeError("ThrottlingException")
        await asyncio.sleep(0)
        yield "Reply to: "
        yield (says or {}).get(q, q)
    return generate


def live(state: controller.State, labels: dict, text: str, interrupted: bool = False, ctx: llm.ChatContext | None = None):
    """What Patient.plan and Patient.llm_node hand to match for a real turn: instructions, guidance, the request's
    history, the turn's labels and the student's words."""
    st = copy.deepcopy(state)
    g = controller.step(CASE, st, labels, text, interrupted)
    req = (ctx or history()).copy()
    req.add_message(role="user", content=text)
    return controller.instructions(CASE, st), g.text, req, labels, text


async def started(p: pregen.Pregen) -> None:
    await asyncio.gather(*(c.task for c in p.candidates), return_exceptions=True)


def text(c: pregen.Candidate) -> str:
    return "".join(c.chunks)


async def ready(state: controller.State, says: dict[str, str] | None = None, **kw) -> pregen.Pregen:
    p = pregen.Pregen(CASE, fake(says=says), **{"max_candidates": 50, **kw})
    p.refresh(state, history())
    await started(p)
    return p


async def test_an_open_question_on_a_new_topic_gets_the_candidate():
    state = controller.State(turn=2)
    p = await ready(state, max_candidates=10)
    hit = p.match(*live(state, {"sleep": 0.9, **OPEN}, "And how have you been sleeping?"))
    assert hit and hit.topic == "sleep"
    assert text(hit) == "Reply to: How have you been sleeping?"
    # an acknowledgement on top changes nothing the controller says, so the same reply fits
    assert p.match(*live(state, {"sleep": 0.9, **OPEN, "acknowledges_feelings": 0.9}, "That sounds hard. How do you sleep?")) is hit


async def test_a_closed_question_gets_the_candidate_only_if_the_reply_covers_what_it_asks():
    state = controller.State(turn=2, cues=["C3"])
    drinking = "It's gone up. Three or four cans most nights, never in the morning."
    p = await ready(state, says={pregen.QUESTIONS["alcohol"]: drinking})
    closed = p.match(*live(state, {"alcohol": 0.9}, "Okay. Do you drink alcohol at all?"))  # only names the topic
    assert closed and closed.topic == "alcohol" and text(closed) == "Reply to: " + drinking
    assert p.match(*live(state, {"alcohol": 0.9}, "Do you ever have a drink in the morning?")) is closed  # the reply says so
    # a detail the reply never mentions: it would not answer the question
    assert p.match(*live(state, {"alcohol": 0.9}, "Has anyone said they're worried about your drinking?")) is None
    assert p.match(*live(state, {"sleep": 0.9}, "Are you sleeping okay?"))
    assert p.match(*live(state, {"sleep": 0.9}, "Do you ever sleep during the day?")) is None
    assert p.match(*live(state, {"drugs": 0.9}, "Do you smoke?"))
    assert p.match(*live(state, {"drugs": 0.9}, "Have you ever tried cannabis?")) is None
    # an open question invites the patient to talk: the reply on the topic fits whatever the wording
    opened = p.match(*live(state, {"alcohol": 0.9, **OPEN}, "What part does alcohol play for you at the moment?"))
    assert opened and opened is not closed  # an open question raises the openness, so the guidance differs
    # an acknowledgement raises the openness too; the question is still closed, so the reply must cover it
    assert p.match(*live(state, {"alcohol": 0.9, "acknowledges_feelings": 0.9}, "That's hard. Do you drink?")) is opened
    assert p.match(*live(state, {"alcohol": 0.9, "acknowledges_feelings": 0.9}, "That's hard. Any drinking at work?")) is None
    # only the question itself has to be covered, not the signposting before it
    assert p.match(*live(state, {"alcohol": 0.9}, "I'd like to move on to your lifestyle now. Do you drink alcohol?")) is closed


async def test_an_open_question_that_picks_up_the_patients_words_needs_a_reply_about_them():
    state = controller.State(turn=2)
    ctx = llm.ChatContext.empty()
    ctx.add_message(role="user", content="How has it felt, talking about this today?")
    ctx.add_message(role="assistant", content="Honestly, a bit embarrassing. I'm worried you'll think I'm just being weak.")
    p = pregen.Pregen(CASE, fake(says={pregen.QUESTIONS["ideas_concerns_expectations"]: "I'd like to feel like myself again.",
                                       pregen.QUESTIONS["self_worth_guilt"]: "Useless. Weak, like I'm letting everyone down."}),
                      max_candidates=50)
    p.refresh(state, ctx)
    await started(p)
    hopes, worth = {"ideas_concerns_expectations": 0.9, **OPEN}, {"self_worth_guilt": 0.9, **OPEN}
    assert p.match(*live(state, hopes, "Thank you. What would you like to get out of today?", ctx=ctx))
    # the student asks about what the patient just said, and the reply made in advance is about something else
    assert p.match(*live(state, hopes, "Thank you for saying that. What makes you worry I'd see you as weak?", ctx=ctx)) is None
    # a reply that does talk about it is an answer
    assert p.match(*live(state, worth, "Can you tell me more about feeling weak?", ctx=ctx))
    assert p.match(*live(state, worth, "You said embarrassing. How do you see yourself?", ctx=ctx))  # only the question counts


async def test_candidates_come_first_in_the_manner_the_student_last_asked_in():
    state = controller.State(turn=2)  # below full openness the replies to an open and a closed question differ
    p = pregen.Pregen(CASE, fake(), max_candidates=4)
    p.refresh(state, history())
    await started(p)
    assert [c.topic for c in p.candidates] == ["reason_for_visit", "mood", "interest_enjoyment", "energy"]  # four topics
    assert p.match(*live(state, {"energy": 0.9, **OPEN}, "How are your energy levels?"))  # interviews start with open questions
    assert p.match(*live(state, {"energy": 0.9}, "Okay. Energy levels?")) is None
    p.refresh(state, history())  # the student has just asked a closed question: the next one is likely closed too
    await started(p)
    assert p.match(*live(state, {"energy": 0.9}, "Okay. Energy levels?"))
    assert p.match(*live(state, {"energy": 0.9, **OPEN}, "How are your energy levels?")) is None
    # an acknowledgement raises the openness like an open question does: the raised variant leads again
    assert p.match(*live(state, {"energy": 0.9, "acknowledges_feelings": 0.9}, "That sounds hard. Energy levels?")) is None
    p.refresh(state, history())
    await started(p)
    assert p.match(*live(state, {"energy": 0.9, "acknowledges_feelings": 0.9}, "That sounds hard. Energy okay?"))
    p.clear()


async def test_a_closed_question_is_judged_on_its_own_words_and_needs_some():
    state = controller.State(turn=2, cues=["C3"])
    p = await ready(state, says={pregen.QUESTIONS["alcohol"]: "It's gone up. Three or four cans most nights.",
                                 pregen.QUESTIONS["sleep"]: "I'm up at four most nights, just lying there."})
    alcohol, sleep = {"alcohol": 0.9}, {"sleep": 0.9}
    # a short tag after the question is not the question
    assert p.match(*live(state, alcohol, "Do you ever drink in the morning? Thanks.")) is None
    assert p.match(*live(state, alcohol, "Do you ever drink in the morning... at all?")) is None
    assert p.match(*live(state, alcohol, "Do you drink alcohol? Thanks."))
    # a turn with nothing of its own to cover leans on what came before: the reply was not made hearing that
    assert p.match(*live(state, alcohol, "How much?")) is None
    # the detail asked is in the words a stop list would drop, or in a stem it shares with another word
    assert p.match(*live(state, alcohol, "Who do you drink with?")) is None
    assert p.match(*live(state, sleep, "Do you have nightmares?")) is None


async def test_nothing_is_served_on_keyword_fallback_labels():
    """When Decisions fails the agent labels by keywords: no manner labels, so an open question looks closed and a
    question about wanting to die can carry only the sleep label."""
    state = controller.State(turn=2, cues=["C3"])
    p = await ready(state)
    q = "When you can't sleep, do you think about, you know, not being here?"
    assert controller.fallback_labels(q) == {"sleep": 1.0}
    assert p.match(*live(state, controller.fallback_labels(q), q)) is None
    assert p.match(*live(state, controller.fallback_labels("Are you sleeping?"), "Are you sleeping?")) is None


def test_content_words_ignore_form_and_filler():
    assert pregen.content("Okay. And are you sleeping at all at the moment?") == pregen.content("sleep")
    assert pregen.content("Do you smoke?") == pregen.content("smoking") and pregen.content("worried") == pregen.content("worries")
    assert pregen.content("Have you had any drinking problems?") == pregen.content("drink")
    assert pregen.content("in the morning") and pregen.content("during the day") and pregen.content("your children")


async def test_only_a_turn_about_exactly_the_candidates_topic_matches():
    state = controller.State(turn=2)
    p = await ready(state)
    # these two topics share their one fact, so the controller says the same for both: the topic label tells them apart
    physical = p.match(*live(state, {"medical_history": 0.9}, "How is your physical health?"))
    tablets = p.match(*live(state, {"medication_allergies": 0.9}, "Are you taking any medication?"))
    assert physical.guidance == tablets.guidance and physical.instructions == tablets.instructions
    assert (physical.topic, tablets.topic) == ("medical_history", "medication_allergies")
    assert text(tablets) == "Reply to: " + pregen.QUESTIONS["medication_allergies"]
    assert p.match(*live(state, {"medical_history": 0.9, "medication_allergies": 0.9}, "Physical health or medication?")) is None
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
    served = p.match(*live(state, {"drugs": 0.9}, "Do you smoke?"))
    assert served and served is p.match(*live(state, {"drugs": 0.9, **OPEN}, "And drugs?"))
    below = controller.State(turn=2, openness=1)
    assert len((await ready(below)).candidates) == 2 * len(p.candidates)  # an open and a closed reply per topic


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
    assert p.match(*live(state, sleep, "How are you sleeping? And eating? Any weight change?")) is None  # stacked
    assert p.match(*live(state, sleep, "How are you sleeping?", interrupted=True)) is None
    assert p.match(*live(state, {**sleep, "closing": 0.9}, "Last thing, how's your sleep?")) is None
    assert p.match(*live(state, {**sleep, "mood": 1.0}, "How's your mood and sleep?")) is None


async def test_a_changed_history_misses_and_refresh_throws_candidates_away():
    state = controller.State(turn=2)
    p = pregen.Pregen(CASE, fake(), max_candidates=50)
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
    p = pregen.Pregen(CASE, fake(fail={"sleeping"}), max_candidates=50)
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
    assert [c.topic for c in p.candidates] == ["reason_for_visit", "mood", "interest_enjoyment", "energy", "sleep"]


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


async def test_once_the_plan_is_known_unfinished_candidates_stop_and_the_outcome_is_kept():
    gate = asyncio.Event()

    async def slow(ctx):
        q = ctx.items[-2].text_content if ctx.items[-1].role == "system" else ""
        if "sleeping" not in q:
            await gate.wait()  # every other candidate is still generating when the student speaks
        yield "Not great."

    state = controller.State(turn=2)
    p = pregen.Pregen(CASE, slow, max_candidates=50, concurrency=50)
    p.refresh(state, history())
    await asyncio.sleep(0.01)
    assert p.outcome is None
    assert p.match(*live(state, {"mood": 1.0, **OPEN}, "How has your mood been?")) is None
    assert p.outcome == "miss"
    await asyncio.sleep(0)
    # they cannot be served any more, and they would compete with the live reply on the shared account
    assert all(c.done or c.task.cancelled() for c in p.candidates if c.topic != "mood")
    # one on the turn's own topic is kept: LiveKit asks again with the final transcript
    assert not any(c.task.cancelled() for c in p.candidates if c.topic == "mood")
    assert p.match(*live(state, {"sleep": 1.0, **OPEN}, "How are you sleeping?"))  # a finished one still serves
    assert p.outcome == "hit"
    p.clear()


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
