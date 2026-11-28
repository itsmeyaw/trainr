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
# How much this reply says; the last line of the guidance, so it is the last thing the model reads.
EXACT = "A number, amount or time they ask for is said exactly as it is true."
LENGTH = {
    0: f"This reply: a few words, one short phrase. Nothing of your own. {EXACT}",
    1: f"This reply: one short sentence, about ten words at most. Nothing of your own. {EXACT}",
    2: "This reply: one or two short sentences.",
    3: "This reply: two short sentences, three at most. You may add one small thing of your own.",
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
    warm_run: int = 0  # warm student turns in a row
    cold_run: int = 0  # student turns in a row with neither warmth nor an open question
    owed: list[str] = field(default_factory=list)  # cues whose reply was cut off before the line was spoken
    pending_cue: str | None = None  # the type of the cue said in the last reply, until the student answers it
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
    return f"- {f['text']}"


def _told(f: dict, said: bool, openness: int, short: bool) -> list[str]:
    """A fact in two steps: the first answer in the patient's words, the detail only when the student asks for it.
    `said`: told in an earlier turn. `short`: this reply also carries a cue."""
    if not f.get("words"):
        return [_fact_line(f)]
    words, detail = f["words"], f.get("detail")
    if said:
        if detail:
            return [f"- You already said this much: {words}",
                    f"  Do not say that again. If they are asking for more about it, the rest is: {detail}"]
        return [f"- You already said: {words}", "  Do not say it again in the same words; a word or two is enough."]
    out = [f"- First answer, put close to this: {words}"]
    if detail and not short:
        out.append("  The rest, only if this question asks for exactly that (how often, how much, how long, since when, "
                   f"what exactly): {detail}")
        if openness >= 3:
            out.append("  You trust them, so you may add one piece of the rest yourself.")
    return out


# Stacked questions are two real questions in one turn, not two question marks: a greeting or line check ("Hello? Can
# you hear me?"), asking back ("What is that?"), a tag question ("..., right?") and a question said twice do not count.
TAG_QUESTION = re.compile(r",\s*(right|okay|ok|yeah|you know|isn't it|don't you)\s*\?$", re.I)
FILLER = re.compile(r"^((yeah|yes|okay|ok|so|um|uh|oh|and|well|right|hello|hi|hey|mm+|hmm+)\b[\s,.-]*)+", re.I)
PHATIC = re.compile(r"^(|hello|hi|sorry|pardon|really|what|huh|(can|could) you (hear|see)( (and|or) (hear|see))? me.*|how is it going|how's it going"
                    r"|how are you( doing)?( today)?|is (now|this) a good time|((what|who|where),? )+(is|was) (that|this|it)"
                    r"|what's (that|this)|what do you mean|right|okay|ok|you know|kind of like( that)?|what do you think)$", re.I)


def questions_in(text: str) -> int:
    """How many real questions the turn asks."""
    qs: list[str] = []
    for q in re.findall(r"[^.?!]*\?", text):
        q = q.strip()
        if TAG_QUESTION.search(q):
            continue
        key = FILLER.sub("", " ".join(re.findall(r"[a-z']+", q.lower())))
        if PHATIC.match(key) or key in qs:
            continue
        qs.append(key)
    return len(qs)


# A question that starts like this can be answered yes or no.
YES_NO = re.compile(r"^((and|so|okay|ok|right|um|uh|well),? )*(is|are|was|were|do|does|did|have|has|had|can|could|would|will|any|ever)\b")


def only_yes_no(text: str) -> bool:
    qs = [q.strip().lower() for q in re.findall(r"[^.?!]*\?", text)]
    return bool(qs) and all(YES_NO.match(q) for q in qs)


def line_spoken(case: dict, cue_id: str, spoken: str) -> bool:
    """Whether a reply cut off by the student got the cue's line out: most of its words were said."""
    line = next((c["patient_line"] for c in case.get("cues", []) if c["id"] == cue_id), "")
    want = set(re.findall(r"[a-z']+", line.lower()))
    return not want or len(want & set(re.findall(r"[a-z']+", spoken.lower()))) >= 0.6 * len(want)


def cut_off(state: State, cue_id: str) -> None:
    """The reply that carried this cue was talked over before the line came: the patient still owes it."""
    if cue_id in state.cues and cue_id not in state.owed:
        state.owed.append(cue_id)
    state.pending_cue = None


def _visible(case: dict, state: State) -> list[dict]:
    return [f for f in case["facts"] if not f.get("locked") or f["id"] in state.unlocked]


def step(case: dict, state: State, labels: dict[str, float], text: str, interrupted: bool) -> Guidance:
    """One student turn: update the state and say what this reply may reveal and how open it is."""
    state.turn += 1
    hit = {k for k, p in labels.items() if p >= THRESHOLD}
    asked = hit & TOPICS.keys()
    state.asked |= asked
    if only_yes_no(text):  # a yes/no question is not an open one, whatever the label says
        hit.discard("open_question")
    n = questions_in(text)
    # two questions cost trust only from a student who is neither warm nor asking openly in that turn; three always do
    many = n >= 3 or (n == 2 and not hit & {"acknowledges_feelings", "open_question"})
    state.interruptions += interrupted
    warmth = ("acknowledges_feelings" in hit) + ("open_question" in hit and not many) - interrupted - many
    # he said something hard in his last reply: a student who goes straight past it makes him close up
    passed_by = bool(state.pending_cue) and not (
        hit & {"acknowledges_feelings", "open_question", "closing"}
        or state.pending_cue == "risk" and hit & {"suicidal_thoughts", "suicide_plan_intent_means", "hopelessness_future"})
    warmth -= passed_by
    state.pending_cue = None
    state.warm_run = state.warm_run + 1 if warmth > 0 else 0
    neutral = warmth == 0 and not hit & {"acknowledges_feelings", "open_question", "closing"}
    state.cold_run = state.cold_run + 1 if neutral else 0
    up = warmth > 0 and (state.openness < 2 or state.warm_run >= 2)  # fully open only after two warm turns running
    drift = state.cold_run >= 3 and state.openness > 1  # three plain turns in a row: trust drifts back towards the start
    if drift:
        state.cold_run = 0
    state.openness = max(0, min(3, state.openness + up - (warmth < 0) - drift))
    newly = [f for f in case["facts"] if f.get("locked") and f["id"] not in state.unlocked and asked & set(f["locked"]["unlock_on"])]
    state.unlocked |= {f["id"] for f in newly}
    relevant = [f for f in _visible(case, state) if asked & set(f["topics"])]
    before = set(state.revealed)
    first = [f for f in relevant if f["id"] not in before]
    state.revealed |= {f["id"] for f in relevant}
    disclosed = any(f.get("red_flag") for f in newly)
    red_open = any(f.get("red_flag") and f["id"] in state.unlocked for f in case["facts"])
    fresh = [c for c in case.get("cues", []) if c.get("when") and c["id"] not in state.cues]
    risk = [c for c in fresh if c.get("type") == "risk"]
    def trusted(c: dict) -> bool:  # he confides a feeling or a worry only once he trusts the student; risk comes anyway
        return c.get("type") == "risk" or state.openness >= 2

    def due(c: dict) -> bool:
        return (not (c.get("type") == "risk" and red_open) and trusted(c) and not passed_by
                and state.turn > c["when"].get("after_turn", 0) and bool(asked & set(c["when"]["asked"])))

    # asked directly before the risk cue came: the disclosure carries it, so the interview grader scores the reply
    cue = risk[0] if disclosed and risk else next((c for c in fresh if due(c)), None)
    if not cue and state.owed and "closing" not in hit and not many:  # a cue that was cut off comes back first
        back = next((c for c in case.get("cues", []) if c["id"] == state.owed[0]), None)
        gone = back is None or back.get("type") == "risk" and red_open  # the risk is out in the open: nothing owed
        if not gone and trusted(back) and ("open_question" in hit or asked & set(back["when"]["asked"])):
            cue = back
        if gone or cue:
            state.owed.pop(0)
    if cue:
        if cue["id"] not in state.cues:
            state.cues.append(cue["id"])
        state.pending_cue = cue.get("type") or "emotional"
    lines = [OPENNESS[state.openness]]
    if interrupted:
        lines.append("The student just talked over you; you go a little quieter.")
    if many:
        lines.append("The student asked several things at once; answer only the last one, briefly.")
    if passed_by:
        lines.append("You said something that was hard to say just now, and the student went straight past it. You close up a little.")
    if newly:
        lines.append("The student has asked you directly, so you can tell them now, hesitantly, because it is hard to say.")
    if relevant:
        lines.append("What they asked about. Say the first answer; the rest stays unsaid until they ask for it:")
        lines += [x for f in relevant for x in _told(f, f["id"] in before, state.openness, bool(cue))]
    if cue:
        lines.append(f"Then, after your short answer, as something that slips out, say close to this: {cue['patient_line']} "
                     "Stop there; add nothing after it.")
    if "closing" in hit:
        lines.append("The student is wrapping up: answer briefly, and say goodbye if they do.")
    # a sigh before a hard disclosure; otherwise now and then a breath, never before a name or a plain no
    plain = (hit & {"identity_check", "closing"}) or (relevant and all(f.get("negative") for f in relevant))
    onset = ("sigh" if any(f.get("pause") for f in first) or (cue and cue.get("type") == "risk")
             else "inhale" if state.turn - state.last_onset >= ONSET_EVERY and not plain else None)
    if onset:
        state.last_onset = state.turn
        lines.append(f"You have just {'sighed' if onset == 'sigh' else 'drawn a breath'}: start with words, not a sound.")
    lines += ["", *_hard_facts(case, state)]  # the hard facts come late in the last turn the model reads
    lines += ["", LENGTH[min(state.openness, 2) if cue else state.openness]
              + (" The line that slips out comes on top of that." if cue else "")]
    return Guidance("\n".join(lines), cue["id"] if cue else None, [f["id"] for f in relevant], onset)


def _hard_facts(case: dict, state: State) -> list[str]:
    """Identity, timeline, medication, pertinent negatives and red-flag status, restated."""
    who, facts = case["identity"], _visible(case, state)
    key = [f for f in facts if f.get("negative") or {"timeline", "medication_allergies"} & set(f["topics"]) or f.get("red_flag")]
    risk = [f for f in facts if f.get("red_flag")]
    return ["# Hard facts again (never contradict them; never recite them)", f"Name {who['name']}, date of birth {who['date_of_birth']}.", *[_fact_line(f) for f in key],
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
        "What is true about you. This is for you to know; you never recite it. The note that comes with each question "
        "says how much of it you say:",
        *[_fact_line(f) for f in facts],
        "",
        "# Who you are",
        pa["character"].strip(),
        pa["speech"].strip(),
        "",
        "# Rules",
        "- You are the patient, never an assistant or a doctor. Never give medical advice or name a diagnosis for yourself.",
        "- Your reply is only the words you say aloud, with no quotation marks around them.",
        "- Talk as in a real consultation. The note with each question says how long this reply is. No lists, headings or "
        "descriptions of actions.",
        "- Voice tags: most of your replies have none. Now and then, before something that is hard to say, one [sighs] or "
        "one [pause]. Never in two replies running, never more than one, never any other tag, never asterisks.",
        "- Answer only what you are asked. Do not volunteer the rest of your story.",
        "- Only the facts listed here are true. If asked about anything about your health that is not listed (symptoms, "
        "history, medication, family, substances), say no or that you don't know. Small talk that is not about your health "
        "may be made up, but keep it consistent.",
        "- If you are asked vaguely whether you are 'safe' or 'won't do anything silly', say you're fine, just low.",
        "",
        *_hard_facts(case, state),
    ])
