"""What each model call must return (Bedrock structured output)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .profiles import DEPRESSION, topics

Topic = Literal[topics()]  # the patient's topic labels (agent controller TOPICS)
CriterionId = Literal[tuple(DEPRESSION.criteria)]


class Classification(BaseModel):
    feasible: bool = Field(description="false if this cannot be a realistic adult psychiatric interview case")
    reason: str = Field(description="if not feasible: why, in one sentence for the author; else a one-line summary")
    diagnosis: Literal["first_depressive_episode", "recurrent_depression", "bipolar", "other_psychiatric", "not_psychiatric"]
    severity: Literal["mild", "moderate", "severe"]
    psychotic_features: bool
    duration_weeks: float = Field(description="how long the current episode has lasted")
    age: int
    sex: Literal["male", "female"]
    present: list[CriterionId] = Field(description="only the depressive symptoms the description itself states are "
                                                   "present; never typical ones added (the rules choose the rest)")
    absent: list[CriterionId] = Field(description="only the depressive symptoms the description itself states are absent")
    ideation: Literal["none", "passive", "active"] = Field(description="suicidal thoughts: none, passive (wishing to be "
                                                                      "dead, not waking up) or active (thinking of killing oneself)")
    plan: bool
    intent: bool
    past_attempt: bool
    stressor: str = Field(description="the precipitating life event, or empty")
    personality: str = Field(description="how the patient comes across and talks, from the description or chosen")
    context: Literal["general", "late_life", "perinatal"]
    search_terms: list[str] = Field(description="0-2 short phrases for finding review articles specific to this "
                                                "presentation, e.g. 'late-life depression'; empty if nothing specific")
    assumptions: list[str] = Field(description="every detail you chose because the description did not say it")


class Pick(BaseModel):
    pmcids: list[str] = Field(description="at most 3 articles, best first")


class Evidence(BaseModel):
    passage_id: str
    quote: str = Field(description="5-80 words copied word for word from that passage")


class FactDraft(BaseModel):
    slot: str
    text: str = Field(description="clinician wording: one or two specific sentences (since when, how often, how much)")
    words: str = Field(description="what the patient would say, in plain spoken words, one or two short sentences")
    kind: Literal["clinical", "persona", "negative"]
    evidence: list[Evidence] = Field(description="required for clinical facts; empty for persona and negative facts")


class ExtraFact(FactDraft):
    topics: list[Topic]


class Identity(BaseModel):
    name: str
    occupation: str
    address: str = Field(description="fictional street address in the service's city, with a postcode")
    gp: str = Field(description="GP name and surgery")
    next_of_kin: str = Field(description="name and relation, no phone number")


class Cue(BaseModel):
    type: Literal["emotional", "concern", "risk"]
    patient_line: str
    asked: list[Topic] = Field(description="topics that make this the right moment")
    after_turn: int = Field(description="earliest student turn, 2-6")


class Cited(BaseModel):
    text: str
    evidence: list[Evidence]


class Summary(BaseModel):
    """Prose around the facts. It may only restate facts from the facts list, never add a clinical one."""
    title: str = Field(description="short, clinical, no name")
    setting: str
    presenting_complaint: str
    background: str
    patient_persona: str
    hidden_concerns: list[str]
    referral_from: str
    referral_text: str = Field(description="the GP's referral letter, 2-4 sentences")
    service: str
    mode: str
    appearance: str = Field(description="what the student sees on screen, one sentence")
    speech: str = Field(description="how the patient talks, second person ('You speak ...')")
    character: str = Field(description="life story and personality, second person, no clinical facts")


class CaseDraft(BaseModel):
    """A complete first draft: the writer's answer (`Written`) must validate as this."""
    summary: Summary
    identity: Identity
    facts: list[FactDraft]
    extra_facts: list[ExtraFact] = Field(description="0-4 more facts that make the patient real")
    cues: list[Cue]
    differentials: list[Cited] = Field(description="2-4 differential diagnoses to consider, each cited")
    demographics: Cited = Field(description="one sentence on why this age and sex fit this presentation, cited")
    terms: list[str] = Field(description="3-6 words the speech recogniser should know")


class Written(BaseModel):
    """The writer's one output schema, for the first draft and every rewrite. Bedrock renders the output schema
    ahead of the cached passages, so a second schema for rewrites would make each rewrite pay for every passage
    again, and nesting two in one is a grammar too large for Bedrock. A rewrite fills only what failed."""
    summary: Summary | None = Field(description="first draft: always; rewrite: only if the summary failed")
    identity: Identity | None = Field(description="first draft: always; rewrite: null")
    facts: list[FactDraft] = Field(description="first draft: one per slot; rewrite: replacements for failed facts only")
    extra_facts: list[ExtraFact] = Field(description="first draft: 0-4 more facts that make the patient real; "
                                                     "rewrite: empty")
    cues: list[Cue] | None = Field(description="first draft: always; rewrite: all cues again only if the summary "
                                               "failed because of a cue line")
    differentials: list[Cited] = Field(description="first draft: 2-4 differential diagnoses to consider, each cited; "
                                                   "rewrite: replacements for failed ones only")
    demographics: Cited | None = Field(description="first draft: one sentence on why this age and sex fit this "
                                                   "presentation, cited; rewrite: only if it failed")
    terms: list[str] = Field(description="first draft: 3-6 words the speech recogniser should know; rewrite: empty")


class Check(BaseModel):
    ref: str
    supported: bool = Field(description="the quotes state or directly imply the claim")
    words_faithful: bool = Field(description="the patient's words say the same as the clinical text and add no clinical fact")
    clinical_claim: bool = Field(description="for persona or negative items: the text asserts a medical fact (symptom, "
                                             "diagnosis, medication, substance amount, risk) that would need a source")
    reason: str


class Verdicts(BaseModel):
    checks: list[Check]


class Clash(BaseModel):
    refs: list[str] = Field(description="the refs of the parts that cannot all be true")
    fix: str = Field(description="the one ref to rewrite: the part that is wrong, or else the less central one")
    problem: str = Field(description="one sentence: what disagrees and what the rewrite must change")


class Clashes(BaseModel):
    clashes: list[Clash]


class ReplyCheck(BaseModel):
    turn: int
    contradicts: bool = Field(description="the reply says something that contradicts the case facts")
    invents: bool = Field(description="the reply adds a health fact that is not in the case")
    volunteers: bool = Field(description="the reply tells facts about topics the student did not ask about")
    note: str


class Rehearsal(BaseModel):
    replies: list[ReplyCheck]
    realism: int = Field(description="1-5: how much this sounds like a real patient rather than a chart being read")
    summary: str
