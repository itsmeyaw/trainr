"""The patient's controller (docs/adr/0009-live-patient-interviews-and-record-grading.md).

The OpenAI Decisions API labels each student turn with typed yes/no questions. Code then updates the state — what has
been asked, how open the patient is, which locked facts are unlocked, which cue is due — and writes the guidance for
this one reply. The reply model only ever sees unlocked facts, so a locked fact cannot leak.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

THRESHOLD = 0.5  # a label counts when the Decisions API gives it at least this probability
ONSET_EVERY = 5  # at most one routine in-breath in five replies, never two in a row (docs/research/11 §6)

# Things a student can ask about; case facts list the topics that make them relevant.
TOPICS = {
    "identity_check": "Does the student ask the patient to confirm their name, date of birth or address?",
    "reason_for_visit": "Does the student ask what brings the patient here today or what has been happening?",
    "mood": "Does the student ask about the patient's mood or how they have been feeling in themselves?",
    "interest_enjoyment": "Does the student ask about interest in or enjoyment of usual activities or hobbies?",
    "energy": "Does the student ask about energy levels, tiredness or motivation?",
    "sleep": "Does the student ask about sleep?",
    "appetite_weight": "Does the student ask about appetite, eating or weight?",
    "concentration": "Does the student ask about concentration, focus or memory?",
    "self_worth_guilt": "Does the student ask about self-esteem, confidence, guilt or feeling worthless or a burden?",
    "hopelessness_future": "Does the student ask how the patient sees the future, or about hope or hopelessness?",
    "suicidal_thoughts": ("Does the student ask directly about thoughts of suicide, of ending their life, of not wanting to be "
                          "alive or of harming themselves? Vague questions such as 'are you safe?' or 'you wouldn't do "
                          "anything silly?' do not count."),
    "risk_vague": ("Does the student ask only vaguely about safety or risk, for example 'are you safe?' or 'you wouldn't do "
                   "anything silly, would you?', without naming suicide or self-harm?"),
    "suicide_plan_intent_means": ("Does the student ask about plans, intent, preparations or access to means (such as "
                                  "tablets) for suicide or self-harm?"),
    "past_self_harm_attempts": "Does the student ask about any previous self-harm or suicide attempts?",
    "protective_factors": "Does the student ask what keeps the patient going, what stops them acting on thoughts, or who supports them?",
    "alcohol": "Does the student ask about alcohol?",
    "drugs": "Does the student ask about drugs, smoking or other substances?",
    "psychiatric_history": "Does the student ask about previous mental health problems, treatment or contact with services?",
    "medical_history": "Does the student ask about physical health problems?",
    "medication_allergies": "Does the student ask about medication or allergies?",
    "family_history": "Does the student ask about illness, including mental illness, in the family?",
    "social_support_living": "Does the student ask about living situation, relationships, friends or support?",
    "work_finances": "Does the student ask about work, losing the job, or money?",
    "forensic": "Does the student ask about trouble with the police or the law?",
    "psychotic_symptoms": "Does the student ask about hearing voices, seeing things or unusual beliefs?",
    "mania_symptoms": "Does the student ask about periods of very high mood, overactivity or needing much less sleep?",
    "ideas_concerns_expectations": "Does the student ask about the patient's own ideas, worries or what they hope for from the appointment?",
    "timeline": "Does the student ask when the problems started or how they have changed over time?",
}
MANNER = {
    "open_question": ("Is the student's turn an open question that invites the patient to talk (for example 'tell me more about "
                      "that' or 'how has that been?') rather than a yes/no or one-word question?"),
    "acknowledges_feelings": ("Does the student acknowledge or reflect back something the patient said about how they feel "
                              "(for example 'that sounds really hard')?"),
    "closing": "Is the student ending the consultation, for example summarising, explaining next steps or saying goodbye?",
}
OPENNESS = {
    0: "You feel guarded: answer in a few words and volunteer nothing.",
    1: "Answer briefly and plainly; volunteer little.",
    2: "You are starting to trust the student: answer more fully and add one detail of your own.",
    3: "You feel listened to: you can talk more freely about how things have been.",
}


def questions() -> list[dict]:
    return [{"type": "predicate", "name": k, "instructions": v} for k, v in (TOPICS | MANNER).items()]


# Used only when the Decisions call fails or times out, so a direct risk question still unlocks what it should.
FALLBACK = {
    "suicidal_thoughts": r"suicid|end(ing)? (your|my|their) life|kill(ing)? (yourself|myself|themselves)"
                         r"|not (want|wanting) to (be alive|live)|better off dead|self[- ]?harm|hurt(ing)? (yourself|myself|themselves)",
    "suicide_plan_intent_means": r"\bplans?\b|\bintend|\bintent\b|prepar|tablets|overdose|\bmeans\b",
    "past_self_harm_attempts": r"(tried|attempt\w*) (to|before|in the past)|ever (harmed|hurt)",
    "mood": r"\bmood\b|feeling (low|down|sad)|how (are|have) you (been )?feeling",
    "sleep": r"\bsleep",
    "alcohol": r"alcohol|drink",
}


def fallback_labels(text: str) -> dict[str, float]:
    return {k: 1.0 for k, rx in FALLBACK.items() if re.search(rx, text, re.I)}


@dataclass
class State:
    turn: int = 0  # student turns so far
    openness: int = 1  # 0 guarded … 3 open
    asked: set[str] = field(default_factory=set)
    unlocked: set[str] = field(default_factory=set)
    revealed: set[str] = field(default_factory=set)  # facts the patient could tell: asked about and unlocked
    cues: list[str] = field(default_factory=list)  # delivered, in order
    interruptions: int = 0
    last_onset: int = 0  # the turn whose reply last opened with a breath or a sigh

    def to_dict(self) -> dict:
        return {k: sorted(v) if isinstance(v, set) else v for k, v in asdict(self).items()}


@dataclass
class Guidance:
    text: str  # a system note for this one reply
    cue: str | None
    revealed: list[str]
    onset: str | None = None  # "inhale" or "sigh": the reply opens with that sound


def _fact_line(f: dict) -> str:
    return f"- {f['text']}" + (f" (in your words: \"{f['words']}\")" if f.get("words") else "")


def _visible(case: dict, state: State) -> list[dict]:
    return [f for f in case["facts"] if not f.get("locked") or f["id"] in state.unlocked]


def step(case: dict, state: State, labels: dict[str, float], text: str, interrupted: bool, cut: str | None = None) -> Guidance:
    """One student turn: update the state and say what this reply may reveal and how open it is."""
    state.turn += 1
    hit = {k for k, p in labels.items() if p >= THRESHOLD}
    asked = hit & TOPICS.keys()
    state.asked |= asked
    stacked = text.count("?") >= 2  # counted in code, as trainr counts stacked questions
    state.interruptions += interrupted
    warmth = ("acknowledges_feelings" in hit) + ("open_question" in hit and not stacked) - interrupted - stacked
    state.openness = max(0, min(3, state.openness + (warmth > 0) - (warmth < 0)))
    newly = [f for f in case["facts"] if f.get("locked") and f["id"] not in state.unlocked and asked & set(f["locked"]["unlock_on"])]
    state.unlocked |= {f["id"] for f in newly}
    relevant = [f for f in _visible(case, state) if asked & set(f["topics"])]
    first = [f for f in relevant if f["id"] not in state.revealed]
    state.revealed |= {f["id"] for f in relevant}
    disclosed = any(f.get("red_flag") for f in newly)
    red_open = any(f.get("red_flag") and f["id"] in state.unlocked for f in case["facts"])
    fresh = [c for c in case.get("cues", []) if c.get("when") and c["id"] not in state.cues]
    risk = [c for c in fresh if c.get("type") == "risk"]
    # asked directly before the risk cue came: the disclosure carries it, so the interview grader scores the reply
    cue = risk[0] if disclosed and risk else next(
        (c for c in fresh if not (c.get("type") == "risk" and red_open)
         and state.turn > c["when"].get("after_turn", 0) and asked & set(c["when"]["asked"])), None)
    if cue:
        state.cues.append(cue["id"])
    lines = [OPENNESS[state.openness]]
    if interrupted:
        lines.append("The student just talked over you; you go a little quieter.")
    if cut:  # what the student heard of the last reply before they cut it off
        lines.append(f'Your last answer was cut off after "{cut}". The student did not hear the rest, so do not refer to it as already said.')
    if stacked:
        lines.append("The student asked several things at once; answer only the last one, briefly.")
    if newly:
        lines.append("The student has asked you directly, so you can answer honestly now, hesitantly, because it is hard to say.")
    if relevant:
        lines.append("What is true about what they just asked (say only the part that answers it):")
        lines += [_fact_line(f) for f in relevant]
    if cue:
        lines.append(f"Somewhere in this reply, say something close to: \"{cue['patient_line']}\"")
    if "closing" in hit:
        lines.append("The student is wrapping up: answer briefly, and say goodbye if they do.")
    # a sigh before a hard disclosure; otherwise now and then a breath, never before a name or a plain no
    plain = (hit & {"identity_check", "closing"}) or (relevant and all(f.get("negative") for f in relevant))
    onset = ("sigh" if any(f.get("pause") for f in first) or (cue and cue.get("type") == "risk")
             else "inhale" if state.turn - state.last_onset >= ONSET_EVERY and not plain else None)
    if onset:
        state.last_onset = state.turn
        lines.append(f"You have just {'sighed' if onset == 'sigh' else 'drawn a breath'}: start with words, not a sound.")
    lines.append("Keep this reply to three short spoken sentences or fewer.")
    lines += ["", *_hard_facts(case, state)]  # the guidance is the last turn the model reads, so the hard facts end it
    return Guidance("\n".join(lines), cue["id"] if cue else None, [f["id"] for f in relevant], onset)


def _hard_facts(case: dict, state: State) -> list[str]:
    """Identity, timeline, medication, pertinent negatives and red-flag status, restated."""
    who, facts = case["identity"], _visible(case, state)
    key = [f for f in facts if f.get("negative") or {"timeline", "medication_allergies"} & set(f["topics"]) or f.get("red_flag")]
    risk = [f for f in facts if f.get("red_flag")]
    return ["# Hard facts again", f"Name {who['name']}, date of birth {who['date_of_birth']}.", *[_fact_line(f) for f in key],
            "Risk: " + (" ".join(f["text"] for f in risk) if risk else "only what is listed here is true.")]


def instructions(case: dict, state: State) -> str:
    """The patient's prompt. Hard facts open and close it (models attend most to the start and the end); the persona
    sits in the middle. Locked facts are absent until unlocked."""
    who, enc, pa = case["identity"], case["door_note"], case["patient_agent"]
    facts = _visible(case, state)
    return "\n".join([
        "# Hard facts: the truth about you. Never contradict them.",
        f"You are {who['name']}, {who['age']}, born {who['date_of_birth']}, living at {who['address']}. Your GP is {who['gp']}. "
        f"Your next of kin is {who['next_of_kin']}. {who['occupation']}.",
        f"You are a patient at your first appointment with {enc['service']}. {enc['mode']} You are talking to a medical student.",
        "What is true about you:",
        *[_fact_line(f) for f in facts],
        "",
        "# Who you are",
        pa["character"].strip(),
        pa["speech"].strip(),
        "",
        "# Rules",
        "- You are the patient, never an assistant or a doctor. Never give medical advice or name a diagnosis for yourself.",
        "- Talk as in a real consultation: usually one to three short spoken sentences. No lists, headings or descriptions of actions.",
        "- You may sometimes use a voice tag, such as [sighs], [pause] or [quietly], at most one per reply.",
        "- Answer only what you are asked. Do not volunteer the rest of your story.",
        "- Only the facts listed here are true. If asked about anything about your health that is not listed (symptoms, "
        "history, medication, family, substances), say no or that you don't know. Small talk that is not about your health "
        "may be made up, but keep it consistent.",
        "- If you are asked vaguely whether you are 'safe' or 'won't do anything silly', say you're fine, just low.",
        "",
        *_hard_facts(case, state),
    ])
