"""Pre-generated patient replies (off unless PATIENT_PREGEN=1).

After each patient reply, while the student thinks and speaks, the agent asks Claude for the reply it would give to a
canonical question on each of a few topics the student has not asked about yet. A candidate is keyed by what the live
path would send the model: the controller's instructions and guidance for that topic, plus the chat history it was made
on. When the real turn has exactly that key and is a question the candidate answers, the patient speaks the candidate
and skips the ~1 s first-token wait. Only a candidate generated in full is spoken, so a reply never stops halfway.

A candidate answers a turn that asks about its topic alone and that the reply covers. A closed question is covered when
the reply mentions each thing it asks: "Do you drink?" is answered by a reply about the drinking, "Do you ever drink in
the morning?" only by one that mentions mornings. An open question invites the patient to talk about the topic, so any
reply on the topic covers it, unless the question takes up something the patient just said ("What makes you worry I'd
see you as weak?"): then the reply has to be about that. A follow-up on a topic already asked is not answered by a
reply made without hearing it, so those turns always go to the live model.

The controller decides the match, so nothing here changes the state, the cues or what counts as revealed: candidates
are made on copies of the state and are only ever read. Topics that unlock a locked fact or carry a red flag are never
pre-generated, nor is a reply that would deliver a risk cue.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import os
import re
from collections.abc import AsyncIterator, Callable, Iterator
from dataclasses import dataclass, field

from livekit.agents import APIConnectOptions, llm
from livekit.agents.voice.generation import update_instructions

from trainr_agent import controller

log = logging.getLogger("trainr.pregen")
ENABLED = os.environ.get("PATIENT_PREGEN") == "1"
MAX_CANDIDATES = int(os.environ.get("PATIENT_PREGEN_MAX") or 8)  # per patient reply
CONCURRENCY = int(os.environ.get("PATIENT_PREGEN_CONCURRENCY") or 4)  # Bedrock is shared with the grading jobs
NO_RETRY = APIConnectOptions(max_retry=0)  # a throttled candidate is dropped, never retried
OPEN = {"open_question": 1.0}
# Words that carry no detail of their own: grammar, filler, signposting and the ways of asking. What is left of a
# student's turn is what a reply has to mention to count as an answer to it.
STOP = frozenset(re.findall(r"[a-z]+", """
a about again ain all also am an and any anyone anything are aren as ask asking at background be been before being
bit briefly but by can could couldn couple currently days describe did didn do does doesn doing don done during else
ever feel feeling felt few for from generally get getting go going got had hadn has hasn have haven having he hear
hello her here hi him his how i if in into is isn issue issues it its just kind know lately let like little lot many
may maybe me mean might moment more most move moving much my next no not now of ok okay on one or other our out over
perhaps please problem problems question questions quick quickly really recently right said say see she should
shouldn so some something sorry sort still such talk tell than thank thanks that the their them then there these
they thing things think this those through time times to today too turning up us usually very was wasn way we well
were weren what when where which while why will wise won wondering would wouldn yeah yes you your yourself
"""))

# One canonical question per topic. All are open: the reply to a yes/no question starts with "Yeah" or "No", which is
# wrong when the student asks it the other way round ("Are you sleeping okay?" / "Any trouble sleeping?"). What a
# question names, its reply answers, so each names what students usually ask about the topic ("hobbies", "live alone").
QUESTIONS = {
    "reason_for_visit": "What's brought you here today?",
    "mood": "How has your mood been recently?",
    "interest_enjoyment": "What hobbies or other things do you enjoy doing these days?",
    "energy": "How have your energy levels been?",
    "sleep": "How have you been sleeping?",
    "appetite_weight": "How have your appetite and weight been?",
    "concentration": "How has your concentration been?",
    "self_worth_guilt": "How do you feel about yourself at the moment?",
    "hopelessness_future": "How do you see the future?",
    "protective_factors": "What keeps you going at the moment?",
    "alcohol": "Tell me about your drinking.",
    "drugs": "Tell me about any smoking or drug use.",
    "psychiatric_history": "Tell me about any mental health problems or treatment you've had before.",
    "medical_history": "Tell me about your physical health.",
    "medication_allergies": "Tell me about any medication you take and any allergies.",
    "family_history": "Tell me about your family's health, including any mental illness.",
    "social_support_living": "Tell me about your home life: whether you live alone, and who you have around you.",
    "work_finances": "How are things with work and money?",
    "forensic": "Tell me about any trouble you've had with the police or the law.",
    "psychotic_symptoms": "Tell me about any unusual experiences, like hearing voices or seeing things other people can't.",
    "mania_symptoms": "Tell me about any times you've felt unusually high or full of energy, needing much less sleep.",
    "ideas_concerns_expectations": "What are you hoping we can do for you today?",
    "timeline": "When did all this start, and how has it changed over time?",
}


def content(text: str) -> set[str]:
    """What a turn or a reply is about: its words without grammar and filler, crudely stemmed."""
    def stem(w: str) -> str:
        for _ in range(2):  # "worries" and "worried", "mornings" and "morning"
            for end, new in (("ies", "y"), ("ied", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
                if w.endswith(end) and len(w) - len(end) >= 3:
                    w = w[: len(w) - len(end)] + new
                    break
        return w.rstrip("e")[:6]  # six letters: "nightmares" is not "nights"
    return {stem(w) for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and len(w) > 2}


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
    done: bool = False  # generated in full
    task: asyncio.Task | None = None

    def answers(self, text: str, open_question: bool, last: str) -> bool:
        """Does the reply talk about what this turn asks? Each content word of the question (the turn's last question
        with content words: what comes before it is acknowledgement or signposting, what follows a tag) has to be in the reply, in the canonical question it
        answers or in the topic's name; a detail the reply never mentions is one it does not answer. An open question
        invites the patient to talk about the topic, so only the words it takes from `last`, the patient's reply just
        before, have to be there: then the student is following something up, and the reply must be about that."""
        said = re.split(r"(?<=[.!?])\s+", text.strip())
        asked = content(([x for x in said if x.endswith("?")] or [x for x in said if content(x)] or [""])[-1])  # not "Thanks."
        if open_question:
            asked &= content(last)
        elif not asked:
            return False  # "How much?" leans on what came before, which the reply was not made hearing
        return asked <= content("".join(self.chunks)) | content(self.question) | content(self.topic.replace("_", " "))


Generate = Callable[[llm.ChatContext], AsyncIterator[str]]


class Pregen:
    def __init__(self, case: dict, generate: Generate, *, max_candidates: int = MAX_CANDIDATES,
                 concurrency: int = CONCURRENCY) -> None:
        self.case, self._generate, self.max = case, generate, max_candidates
        self._blocked = blocked(case)
        self._slots = asyncio.Semaphore(concurrency)
        self._open = True  # was the student's last question open? Interviews start with open questions
        self.outcome: str | None = None  # "hit" or "miss" for the turn being answered, posted with the patient turn
        self.candidates: list[Candidate] = []

    def topics(self, state: controller.State) -> list[str]:
        """Not yet asked, in interview order."""
        return [t for t in controller.TOPICS if t in QUESTIONS and t not in self._blocked and t not in state.asked]

    def after_reply(self, state: controller.State, chat_ctx: llm.ChatContext, interrupted: bool) -> None:
        """A patient reply was recorded. A cut-off reply makes the next guidance differ, so nothing is made for it."""
        if interrupted:
            self.clear()
        else:
            self.refresh(state, chat_ctx)

    def _plans(self, state: controller.State, h: tuple) -> Iterator[Candidate]:
        """Per topic the reply to an open question and the reply to a closed one: an open question raises the openness,
        so the controller's guidance for the two differs. Students mostly keep to one manner, so every topic comes
        first in the manner of the last question, and the cap cuts the other manner first."""
        for manner in ((OPEN, {}) if self._open else ({}, OPEN)):
            for topic in self.topics(state):
                st = copy.deepcopy(state)
                g = controller.step(self.case, st, {topic: 1.0, **manner}, QUESTIONS[topic], interrupted=False)
                cue = next((c for c in self.case.get("cues", []) if c["id"] == g.cue), {})
                if not g.revealed or st.unlocked != state.unlocked or cue.get("type") == "risk":
                    continue  # nothing topic-specific to say, a disclosure, or a risk cue: leave it to the live model
                yield Candidate(topic, QUESTIONS[topic], controller.instructions(self.case, st), g.text, h)

    def refresh(self, state: controller.State, chat_ctx: llm.ChatContext) -> None:
        """Throw the old candidates away and start new ones for the next student turn on this state and history."""
        self.clear()
        made: dict[tuple[str, str, str], Candidate] = {}
        for c in self._plans(state, history(chat_ctx)):
            if len(made) >= self.max:
                break
            made.setdefault((c.topic, c.instructions, c.guidance), c)  # at full openness open and closed are one reply
        self.candidates = list(made.values())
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
                    c.chunks.append(text)
            c.done = bool(c.chunks)
        except Exception as e:  # throttled or failed: drop it silently, the live model answers instead
            log.debug("pregen %s dropped: %r", c.topic, e)

    def clear(self) -> None:
        for c in self.candidates:
            if c.task and not c.task.done():
                c.task.cancel()
        self.candidates = []

    def match(self, instructions: str, guidance: str, chat_ctx: llm.ChatContext, labels: dict[str, float],
              text: str) -> Candidate | None:
        """The finished candidate made for exactly this plan and history, if the turn is a question it answers. The
        manner of the question is kept: the next candidates lead with it."""
        said = controller.counted(labels)  # a remark to someone in the room asks about nothing
        about, h = said & controller.TOPICS.keys(), history(chat_ctx, drop_user=True)
        opened = "open_question" in said
        if about:
            self._open = opened or "acknowledges_feelings" in said  # both raise the openness: the variant made with OPEN
        if labels and all(k in controller.FALLBACK and v == 1.0 for k, v in labels.items()):
            about = set()  # keyword fallback (Decisions failed): no manner labels, and the topic can be wrong
        last = next((t for role, t in reversed(h) if role == "assistant"), "")
        hit = next((c for c in self.candidates if c.done and about == {c.topic} and c.instructions == instructions
                    and c.guidance == guidance and c.history == h and c.answers(text, opened, last)), None)
        for c in self.candidates:  # the plan is known: an unfinished candidate on another topic can no longer be served
            if c.task and not c.task.done() and {c.topic} != about:  # on this one it may still serve the final transcript
                c.task.cancel()
        self.outcome = "hit" if hit else "miss"
        log.info("pregen %s", f"hit {hit.topic}" if hit else
                 f"miss {'+'.join(sorted(about)) or 'no topic'} {'open' if opened else 'closed'} "
                 f"({sum(c.done for c in self.candidates)} of {len(self.candidates)} candidates ready)")
        return hit


def of(agent, make_llm: Callable[[], llm.LLM]) -> Pregen | None:
    """The agent's pre-generator, made on first use; None when the feature is off."""
    if not ENABLED:
        return None
    if getattr(agent, "_pregen", None) is None:
        # Its own LLM object: the session listens for errors on the one it speaks with and closes itself after a few,
        # so a burst of throttled candidates on that one would end the interview.
        model = make_llm()

        async def generate(ctx: llm.ChatContext) -> AsyncIterator[str]:
            async with model.chat(chat_ctx=ctx, conn_options=NO_RETRY) as stream:
                async for chunk in stream:
                    if chunk.delta and chunk.delta.content:
                        yield chunk.delta.content

        agent._pregen = Pregen(agent.case, generate)
    return agent._pregen
