"""Pre-generated patient replies (off unless PATIENT_PREGEN=1).

After each patient reply, while the student thinks and speaks, the agent asks Claude for the reply it would give to a
canonical question on each of a few topics the student may ask next. A candidate is keyed by what the live path would
send the model: the controller's instructions and guidance for that topic, plus the chat history it was made on. When
the real turn's plan has exactly that key, the patient speaks the candidate and skips the ~1 s first-token wait.

The controller decides the match, so nothing here changes the state, the cues or what counts as revealed: candidates
are made on copies of the state and are only ever read. Topics that unlock a locked fact or carry a red flag are never
pre-generated, nor is a reply that would deliver a risk cue: those always come from the live model.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import os
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field

from livekit.agents import APIConnectOptions, llm
from livekit.agents.voice.generation import update_instructions

from trainr_agent import controller

log = logging.getLogger("trainr.pregen")
ENABLED = os.environ.get("PATIENT_PREGEN") == "1"
MAX_CANDIDATES = int(os.environ.get("PATIENT_PREGEN_MAX", "8"))  # per patient reply
CONCURRENCY = int(os.environ.get("PATIENT_PREGEN_CONCURRENCY", "4"))  # Bedrock is shared with the grading jobs
NO_RETRY = APIConnectOptions(max_retry=0)  # a throttled candidate is dropped, never retried

# One canonical question per topic, the way a student would first ask it, and a follow-up for a topic already asked.
QUESTIONS: dict[str, tuple[str, str]] = {
    "identity_check": ("Could you tell me your full name and date of birth, please?",
                       "Sorry, could you confirm your name and date of birth again?"),
    "reason_for_visit": ("What's brought you here today?", "Can you tell me a bit more about what's been happening?"),
    "mood": ("How has your mood been recently?", "Can you tell me a bit more about how your mood has been?"),
    "interest_enjoyment": ("Are you still enjoying the things you usually like doing?",
                           "Can you tell me more about the things you've stopped enjoying?"),
    "energy": ("How have your energy levels been?", "Can you tell me more about how tired you've been feeling?"),
    "sleep": ("How have you been sleeping?", "Can you tell me a bit more about your sleep?"),
    "appetite_weight": ("How has your appetite been, and has your weight changed?",
                        "Can you tell me more about your eating?"),
    "concentration": ("How has your concentration been?", "Can you tell me more about your concentration?"),
    "self_worth_guilt": ("How do you feel about yourself at the moment?",
                         "Can you tell me more about how you see yourself?"),
    "hopelessness_future": ("How do you see the future?", "Can you tell me more about how the future looks to you?"),
    "risk_vague": ("Are you keeping yourself safe?", "Are you sure you're safe?"),
    "protective_factors": ("What keeps you going at the moment?", "Who else supports you?"),
    "alcohol": ("How much alcohol do you drink?", "Can you tell me more about your drinking?"),
    "drugs": ("Do you smoke or take any drugs?", "Can you tell me more about smoking or drugs?"),
    "psychiatric_history": ("Have you had any mental health problems or treatment before?",
                            "Can you tell me more about any help you've had before?"),
    "medical_history": ("Do you have any physical health problems?", "Anything else about your physical health?"),
    "medication_allergies": ("Do you take any medication, and do you have any allergies?",
                             "Any other medication or allergies?"),
    "family_history": ("Is there any illness, including mental illness, in your family?",
                       "Can you tell me more about your family's health?"),
    "social_support_living": ("Who do you live with, and who do you have around you?",
                              "Can you tell me more about the people around you?"),
    "work_finances": ("How are things with work and money?", "Can you tell me more about work?"),
    "forensic": ("Have you ever been in any trouble with the police?", "Any other trouble with the law?"),
    "psychotic_symptoms": ("Have you heard voices or seen things other people can't?",
                           "Can you tell me more about those experiences?"),
    "mania_symptoms": ("Have you ever had times of feeling very high or full of energy, needing much less sleep?",
                       "Can you tell me more about those times?"),
    "ideas_concerns_expectations": ("What are you hoping we can do for you today?",
                                    "Is there anything you're worried about?"),
    "timeline": ("When did all this start?", "How have things changed since then?"),
}


def blocked(case: dict) -> set[str]:
    """Topics that unlock a locked fact or touch a red flag: these turns always go to the live model."""
    out = {"suicidal_thoughts", "suicide_plan_intent_means", "past_self_harm_attempts"}
    for f in case["facts"]:
        if f.get("locked"):
            out |= set(f["locked"]["unlock_on"])
        if f.get("red_flag"):
            out |= set(f["topics"])
    return out


def history(chat_ctx: llm.ChatContext, *, drop_user: bool = False) -> tuple[tuple[str, str], ...]:
    """The conversation as the model reads it, without the system notes; drop_user leaves out the turn being answered."""
    items = [(m.role, m.text_content or "") for m in chat_ctx.items if m.type == "message" and m.role in ("user", "assistant")]
    if drop_user and items and items[-1][0] == "user":
        items.pop()
    return tuple(items)


@dataclass
class Candidate:
    topic: str
    question: str
    instructions: str
    guidance: str
    history: tuple
    chunks: list[str] = field(default_factory=list)
    finished: bool = False
    failed: bool = False
    task: asyncio.Task | None = None
    _grew: asyncio.Event = field(default_factory=asyncio.Event)

    def _push(self, text: str) -> None:
        self.chunks.append(text)
        self._grew.set()

    def _end(self, failed: bool) -> None:
        self.finished, self.failed = True, failed
        self._grew.set()

    async def stream(self) -> AsyncIterator[str]:
        """The reply as it is generated: what is there already at once, the rest as it comes. Reading never consumes."""
        i = 0
        while True:
            while i < len(self.chunks):
                yield self.chunks[i]
                i += 1
            if self.finished:
                return
            self._grew.clear()
            if i < len(self.chunks) or self.finished:
                continue
            await self._grew.wait()


Generate = Callable[[llm.ChatContext], AsyncIterator[str]]


class Pregen:
    def __init__(self, case: dict, generate: Generate, *, max_candidates: int = MAX_CANDIDATES,
                 concurrency: int = CONCURRENCY) -> None:
        self.case, self._generate, self.max = case, generate, max_candidates
        self._blocked = blocked(case)
        self._slots = asyncio.Semaphore(concurrency)
        self.candidates: list[Candidate] = []

    def topics(self, state: controller.State, just_asked: set[str]) -> list[str]:
        """Not yet asked first (in interview order), then the topic just asked."""
        allowed = [t for t in controller.TOPICS if t in QUESTIONS and t not in self._blocked]
        return [t for t in allowed if t not in state.asked] + [t for t in allowed if t in just_asked]

    def after_reply(self, state: controller.State, chat_ctx: llm.ChatContext, labels: dict[str, float],
                    interrupted: bool) -> None:
        """A patient reply was recorded. A cut-off reply makes the next guidance differ, so nothing is made for it."""
        if interrupted:
            self.clear()
        else:
            self.refresh(state, chat_ctx, {k for k, v in labels.items() if v >= controller.THRESHOLD} & controller.TOPICS.keys())

    def refresh(self, state: controller.State, chat_ctx: llm.ChatContext, just_asked: set[str]) -> None:
        """Throw the old candidates away and start new ones for the next student turn on this state and history."""
        self.clear()
        made: dict[tuple[str, str], Candidate | None] = {}
        for topic in self.topics(state, just_asked):
            if len(made) >= self.max:
                break
            question = QUESTIONS[topic][topic in state.asked]
            st = copy.deepcopy(state)
            g = controller.step(self.case, st, {topic: 1.0}, question, interrupted=False)
            cue = next((c for c in self.case.get("cues", []) if c["id"] == g.cue), {})
            if not g.revealed or st.unlocked != state.unlocked or cue.get("type") == "risk":
                continue  # nothing topic-specific to say, a disclosure, or a risk cue: leave it to the live model
            key = (controller.instructions(self.case, st), g.text)
            made[key] = None if key in made else Candidate(topic, question, *key, history(chat_ctx))  # same key twice: ambiguous
        self.candidates = [c for c in made.values() if c]
        for c in self.candidates:
            c.task = asyncio.create_task(self._run(c, chat_ctx))
        if self.candidates:
            log.info("pregen started %s", [c.topic for c in self.candidates])

    async def _run(self, c: Candidate, chat_ctx: llm.ChatContext) -> None:
        ctx = chat_ctx.copy()
        ctx.add_message(role="user", content=c.question)
        update_instructions(ctx, instructions=c.instructions, add_if_missing=True)
        ctx.add_message(role="system", content=c.guidance)  # built as Patient.llm_node builds the live request
        try:
            async with self._slots:
                async for text in self._generate(ctx):
                    c._push(text)
            c._end(failed=not c.chunks)
        except asyncio.CancelledError:
            c._end(failed=True)
            raise
        except Exception as e:  # throttled or failed: drop it silently, the live model answers instead
            log.debug("pregen %s dropped: %r", c.topic, e)
            c._end(failed=True)

    def clear(self) -> None:
        for c in self.candidates:
            if c.task and not c.task.done():
                c.task.cancel()
        self.candidates = []

    def match(self, instructions: str, guidance: str, chat_ctx: llm.ChatContext) -> Candidate | None:
        """The candidate made for exactly this plan and history, unless it failed."""
        h = history(chat_ctx, drop_user=True)
        hit = next((c for c in self.candidates if not c.failed and c.instructions == instructions
                    and c.guidance == guidance and c.history == h), None)
        log.info("pregen %s", f"hit {hit.topic} ({'ready' if hit.finished else 'streaming'})" if hit else
                 f"miss ({len(self.candidates)} candidates)")
        return hit


def of(agent) -> Pregen | None:
    """The agent's pre-generator, made on first use; None when the feature is off."""
    if not ENABLED:
        return None
    if getattr(agent, "_pregen", None) is None:
        async def generate(ctx: llm.ChatContext) -> AsyncIterator[str]:
            async with agent.session.llm.chat(chat_ctx=ctx, conn_options=NO_RETRY) as stream:
                async for chunk in stream:
                    if chunk.delta and chunk.delta.content:
                        yield chunk.delta.content

        agent._pregen = Pregen(agent.case, generate)
    return agent._pregen
