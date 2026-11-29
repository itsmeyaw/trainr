"""The patient's controller (docs/adr/0009-live-patient-interviews-and-record-grading.md).

TypeSafe's Jev labels each student turn with typed yes/no (Noul) questions. Code then updates the state — what has
been asked, how open the patient is, which locked facts are unlocked, which cue is due — and writes the guidance for
this one reply. The reply model only ever sees unlocked facts, so a locked fact cannot leak.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

MODEL = "jev-1.14.0"  # pinned: an alias moves and shifts the labels
THRESHOLD = 0.5  # a label counts when Jev gives it at least this probability
# Below this asks_patient the turn asks the patient nothing. Low on purpose: real asides scored at most 0.26, real
# questions at least 0.70, "I'd like to ask about alcohol, if that's okay." 0.41 (agent/tests/jev_turns.yaml)
ASKS_PATIENT_MIN = 0.3
RISK_ALONE = 0.8
ONSET_EVERY = 5  # at most one routine in-breath in five replies, never two in a row (docs/research/11 §6)

# Things a student can ask about; case facts list the topics that make them relevant.
TOPICS = {
    "identity_check": "Does the student ask the patient to confirm their name, date of birth or address?",
    "reason_for_visit": "Does the student ask what brings the patient here today, what has been happening or what symptoms they have?",
    "mood": ("Does the student ask about the patient's mood or how they have been feeling in themselves? Questions only about "
             "tiredness, sleep or suicidal thoughts do not count."),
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
    "drugs": ("Does the student ask about recreational drugs, smoking or substances other than alcohol? A question only about "
              "drinking does not count, nor one about a medicine a doctor prescribed (taking it, missed doses, side effects)."),
    "psychiatric_history": "Does the student ask about previous mental health problems, treatment or contact with services?",
    "medical_history": ("Does the student ask about physical health: illnesses, long-term conditions, operations or hospital "
                        "stays? A general question about symptoms, what is wrong or how the patient feels does not count."),
    "medication_allergies": ("Does the student ask what medication the patient takes or has taken, how they take a prescribed "
                             "medicine (every day, missed doses), its side effects, or about allergies? Asking what the patient "
                             "thinks of or has heard about a treatment does not count."),
    "family_history": "Does the student ask about illness, including mental illness, in the family?",
    "social_support_living": "Does the student ask about living situation, relationships, friends or support?",
    "work_finances": "Does the student ask about work, losing the job, or money?",
    "forensic": "Does the student ask about trouble with the police or the law?",
    "psychotic_symptoms": "Does the student ask about hearing voices, seeing things or unusual beliefs?",
    "mania_symptoms": "Does the student ask about periods of very high mood, overactivity or needing much less sleep?",
    "ideas_concerns_expectations": ("Does the student ask what the patient themself thinks is causing the problem, what worries "
                                    "them most about it, or what they hope to get from this appointment? Asking what brings "
                                    "them in, or about mood, symptoms, the reason for a feeling or suicidal thoughts, does not "
                                    "count. Asking what the patient understands, knows or has heard about their illness or a "
                                    "treatment counts."),
    "timeline": "Does the student ask when the problems started or how they have changed over time?",
}
MANNER = {
    "open_question": ("Is the student's turn an open question that invites the patient to talk (for example 'tell me more about "
                      "that' or 'how has that been?') rather than a yes/no or one-word question?"),
    "acknowledges_feelings": ("Does the student acknowledge or reflect back something the patient said about how they feel "
                              "(for example 'that sounds really hard')?"),
    "closing": ("Is the student ending the whole consultation, for example summarising at the end, explaining next steps or "
                "saying goodbye? A bare 'thank you' or 'okay' after an answer does not count."),
    # wording checked on 10 lines (2026-11-28): looser ones counted "your name and date of birth" as two questions
    "stacked_questions": ("Does the student ask about two or more different subjects in this one turn, so the patient would "
                          "have to give several separate answers (for example sleep, then appetite, then weight)? Asking for "
                          "related details of one thing counts as one question: 'your name and date of birth', 'do you smoke "
                          "or take any drugs?', 'how's your mood and how have you been feeling?'."),
}
# Gates the topics and stacked_questions (counted): Jev gave topics to words said to someone in the room (2026-11-29).
# A reflection or summary passes: it invites the patient to say more, so the topics it names count. Adding "reflecting
# back counts" to each topic as well found more of them but put topics on plain questions too (held-out, 2026-11-29).
GATE = {
    "asks_patient": ("Does the student, in this turn, ask the patient a question, invite the patient to say more, or reflect "
                     "back or sum up what the patient has said? Garbled or oddly worded questions count. Giving information "
                     "or advice, thinking aloud, lists of words and talk to someone else do not count."),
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


# Difficulty, picked before the interview, sets how cooperative the patient is:
# - open: the openness he starts at;
# - warm: warm turns it takes to open him one step (a slip loses the warmth gathered so far);
# - deny: while guarded (openness 0) he denies a red-flag fact the first time he is asked. Asked again he tells if the
#   student has shown warmth since (an acknowledgement or an open question, in that turn or before it); a cold repeat
#   is denied once more, and the third ask is always answered, so the fact is never hidden for good;
# - helps: he answers each of several questions asked at once, and every other reply he offers a lead: in passing, one
#   finding the student has not asked about yet (never a locked one, never on risk talk; a reply that cannot carry one
#   passes it to the next);
# - moments: when he snaps (below), or None for never.
# Moments: the patient snaps, briefly, at what the student just did. A moment is a case cue with `when: {student:
# [slips]}` and a fixed line, so the interview grader scores the student's repair like any other cue. Each slip adds one
# to the strain, warmth takes one off; at the difficulty's strain the patient says that line and nothing else. A
# feelings cue due on the same turn waits for a later one (the line answers what the student just did, so it cannot
# wait); a risk cue goes first.
# STARTING VALUES, to be tuned by ear and checked by a mentor.
DIFFICULTY = {
    "easy": {"open": 2, "warm": 1, "deny": False, "helps": True, "moments": None},
    "normal": {"open": 1, "warm": 1, "deny": False, "helps": False, "moments": {"strain": 2, "most": 2}},
    "hard": {"open": 0, "warm": 2, "deny": True, "helps": False, "moments": {"strain": 1, "most": 3}},
}
WARY = "You are wary of the student: start this reply with a hedge (\"I don't know\", \"Dunno\"), then answer."
HINT = "After your answer, mention in passing, in a few words, one more thing the student has not asked about yet:"
DENY = ("The student asked you directly about something you are not ready to talk about yet. Deny it briefly, a little "
        "too quickly (\"No, nothing like that.\"), and say nothing that hints at it.")
DENY_AGAIN = ("The student asks again about what you denied, with no warmth. You are still not ready: say no again, "
              "shorter (\"I said no.\"), and say nothing that hints at it.")
COOLDOWN = 3  # student turns at least between two moments
# risk talk: never interrupted by a moment, and counted from RISK_ALONE even when Jev doubts it is said to the patient
# (counted). Held-out risk questions scored asks_patient 0.44 or more; "Any thoughts of ending your life." was 0.2 with
# suicidal_thoughts 0.95, while "Okay, I'll ask about the plan next" got the plan 0.49-0.52 (2026-11-29).
CALM = {"suicidal_thoughts", "suicide_plan_intent_means", "past_self_harm_attempts", "risk_vague", "protective_factors"}
SLIPS = {"interrupted": "talked over you", "stacked": "fired several questions at you at once",
         "walked_past": "went straight past what you just told them"}
APOLOGY = re.compile(r"\bsorry\b|apologi[sz]e|my (bad|fault)", re.I)


def questions() -> dict[str, dict]:
    return {k: {"type": "noul", "instructions": v} for k, v in (TOPICS | MANNER | GATE).items()}


def situation(patient: str, student: str) -> str:
    """What Jev reads for one student turn (main.py; scripts/check_jev.py)."""
    return f'Psychiatric consultation. The patient last said: "{patient}"\nThe student now says: "{student}"'


# Used only when the Jev call fails or times out, so a direct risk question still unlocks what it should.
FALLBACK = {
    "suicidal_thoughts": r"suicid|end(ing)? (your|my|their|one's|a person's) (own )?life|take (your|their) (own )?life"
                         r"|kill(ing)? (yourself|myself|themselves)|not (want|wanting) to (be alive|live)"
                         r"|better off dead|self[- ]?harm|hurt(ing)? (yourself|myself|themselves)",
    "suicide_plan_intent_means": r"\bplans?\b|\bintend|\bintent\b|prepar|tablets|overdose|\bmeans\b",
    "past_self_harm_attempts": r"(tried|attempt\w*) (to|before|in the past)|ever (harmed|hurt)",
    "mood": r"\bmood\b|feeling (low|down|sad)|how (are|have) you (been )?feeling",
    "sleep": r"\bsleep",
    "alcohol": r"alcohol|drink",
}


def fallback_labels(text: str) -> dict[str, float]:
    return {k: 1.0 for k, rx in FALLBACK.items() if re.search(rx, text, re.I)}


def _asks_patient(labels: dict[str, float]) -> bool:
    return labels.get("asks_patient", 1.0) >= ASKS_PATIENT_MIN  # the keyword fallback has no such label


def counted(labels: dict[str, float]) -> set[str]:
    """The labels that count for this turn: at least THRESHOLD, and topics only when the turn asks the patient
    something; risk talk Jev is sure of (RISK_ALONE) counts even then."""
    hit = {k for k, p in labels.items() if p >= THRESHOLD}
    if _asks_patient(labels):
        return hit
    return hit - TOPICS.keys() | {k for k in CALM if labels.get(k, 0) >= RISK_ALONE}


def stacks_questions(labels: dict[str, float], text: str) -> bool:
    """Several questions at once, said to the patient. Counted in code, as trainr counts stacked questions;
    speech-to-text often drops the "?", so the label counts too (from 0.8: "your name and date of birth" scored 0.26
    and 0.61 in two calls, real stacked lines 0.98 to 1.0)."""
    return _asks_patient(labels) and (questions_in(text) >= 2 or labels.get("stacked_questions", 0) >= 0.8)


@dataclass
class State:
    turn: int = 0  # student turns so far
    openness: int | None = None  # 0 guarded … 3 open; None: the difficulty's
    asked: set[str] = field(default_factory=set)
    unlocked: set[str] = field(default_factory=set)
    revealed: set[str] = field(default_factory=set)  # facts the patient could tell: asked about and unlocked
    said: set[str] = field(default_factory=set)  # revealed facts whose first answer was not left out of the reply (heard)
    cues: list[str] = field(default_factory=list)  # delivered, in order
    interruptions: int = 0
    warm_run: int = 0  # warm student turns in a row
    cold_run: int = 0  # student turns in a row with neither warmth nor an open question
    owed: list[str] = field(default_factory=list)  # cues whose reply was cut off before the line was spoken
    pending_cue: str | None = None  # the type of the cue said in the last reply, until the student answers it
    last_onset: int = 0  # the turn whose reply last opened with a breath or a sigh
    difficulty: str = "normal"
    strain: int = 0  # slips since the last moment, less warmth
    moments: list[str] = field(default_factory=list)  # delivered, in order
    moment_turn: int = 0  # the turn whose reply was the last moment
    cue_turn: int = 0  # the turn whose reply carried the last emotional or concern cue
    warmed: int = 0  # warm turns toward the next step of openness
    denied: set[str] = field(default_factory=set)  # red-flag facts he denied once (hard)
    lead_turn: int = 0  # the turn whose reply last offered a lead (easy)
    denials: int = 0  # times he denied a red-flag fact (hard): two at most
    thawed: bool = False  # the student has shown warmth since the last denial

    def __post_init__(self):
        if self.openness is None:
            self.openness = DIFFICULTY[self.difficulty]["open"]

    def to_dict(self) -> dict:
        return {k: sorted(v) if isinstance(v, set) else v for k, v in asdict(self).items()}


@dataclass
class Guidance:
    text: str  # a system note for this one reply
    cue: str | None
    revealed: list[str]
    onset: str | None = None  # "inhale" or "sigh": the reply opens with that sound
    first: list[str] = field(default_factory=list)  # facts whose first answer this reply gives for the first time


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
    """How many real questions the turn asks. Speech-to-text writes a repeated or restarted question twice ("Are you
    feeling tired? Are you, are you feeling tired?"), and that is one question."""
    qs: list[str] = []
    for q in re.findall(r"[^.?!]*\?", text):
        q = q.strip()
        if TAG_QUESTION.search(q):
            continue
        key = FILLER.sub("", " ".join(dict.fromkeys(re.findall(r"[a-z']+", q.lower()))))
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
    """Whether the reply that carried a cue got its line out: most of its words were said."""
    line = next((c["patient_line"] for c in case.get("cues", []) if c["id"] == cue_id), "")
    want = set(re.findall(r"[a-z']+", line.lower()))
    return not want or len(want & set(re.findall(r"[a-z']+", spoken.lower()))) >= 0.6 * len(want)


SMALL = set("a an and at but did do for i i'd i'm i've in is it it's me my of on or so that the this to was yeah you".split())


def _content(text: str) -> set[str]:
    return set(re.findall(r"[a-z']+", text.lower())) - SMALL


def heard(case: dict, state: State, guidance: Guidance, spoken: str) -> None:
    """After the reply: a fact whose first answer it left out was not said, so the next reply gives it as a first answer,
    not as something already said. Text runs 2026-11-29: asked several things at once, the patient answered the last
    one; the next prompt said he had already mentioned his therapy referral, and in 5 of 5 replays he denied making it."""
    got = _content(spoken)
    for f in case["facts"]:
        if f["id"] in guidance.first and (want := _content(f["words"])) and len(want & got) < 0.5 * len(want):
            state.said.discard(f["id"])


def cut_off(state: State, cue_id: str) -> None:
    """The reply that carried this cue did not get its line out (talked over, or left out): the patient still owes it."""
    if cue_id in state.cues and cue_id not in state.owed:
        state.owed.append(cue_id)
    state.pending_cue = None


def _visible(case: dict, state: State) -> list[dict]:
    return [f for f in case["facts"] if not f.get("locked") or f["id"] in state.unlocked]


def step(case: dict, state: State, labels: dict[str, float], text: str, interrupted: bool, cut: str | None = None) -> Guidance:
    """One student turn: update the state and say what this reply may reveal and how open it is."""
    prev, state.turn = state.turn, state.turn + 1
    hit, to_patient = counted(labels), _asks_patient(labels)
    asked = hit & TOPICS.keys()
    state.asked |= asked
    if only_yes_no(text):  # a yes/no question is not an open one, whatever the label says
        hit.discard("open_question")
    # Two questions cost trust only from a student who is neither warm nor asking openly in that turn; three always do.
    # Checking who he is ("Is that Mr Hayes? And your date of birth?") is one question however it is asked.
    stacked = (stacks_questions(labels, text) and asked != {"identity_check"}
               and (questions_in(text) >= 3 or not hit & {"acknowledges_feelings", "open_question"}))
    state.interruptions += interrupted
    warmth = ("acknowledges_feelings" in hit) + ("open_question" in hit and not stacked) - interrupted - stacked
    # He said something hard in his last reply and the student, talking to him, went straight past it: he closes up.
    # The keyword fallback has no manner labels, so it cannot tell walking past a cue from taking it up.
    passed_by = bool(state.pending_cue) and to_patient and "acknowledges_feelings" in labels and not (
        hit & {"acknowledges_feelings", "open_question", "closing"}
        or state.pending_cue == "risk" and hit & {"suicidal_thoughts", "suicide_plan_intent_means", "hopelessness_future"})
    walked_past = passed_by and state.pending_cue in ("emotional", "concern") and not interrupted
    warmth -= passed_by
    if to_patient:  # an aside to someone else leaves what he said waiting for an answer
        state.pending_cue = None
    state.warm_run = state.warm_run + 1 if warmth > 0 else 0
    neutral = warmth == 0 and not hit & {"acknowledges_feelings", "open_question", "closing"}
    state.cold_run = state.cold_run + 1 if neutral else 0
    repairing = prev and state.moment_turn == prev  # the patient snapped in the last reply
    amends = "acknowledges_feelings" in hit or bool(APOLOGY.search(text))
    up = warmth > 0 and (state.openness < 2 or state.warm_run >= 2)  # fully open only after two warm turns running
    # three plain turns in a row: trust drifts back towards where he started, never below 1
    drift = state.cold_run >= 3 and state.openness > max(1, DIFFICULTY[state.difficulty]["open"])
    if drift:
        state.cold_run = 0
    change = (1 if amends else -1) if repairing else up - (warmth < 0) - drift
    _open(state, change)
    slips = [s for s, on in (("interrupted", interrupted), ("stacked", stacked), ("walked_past", walked_past)) if on]
    soothed = warmth > 0 or (amends and not slips)  # "Sorry, and ..." while talking over him soothes nothing
    state.strain = max(0, state.strain + len(slips) - soothed)
    newly = [f for f in case["facts"] if f.get("locked") and f["id"] not in state.unlocked and asked & set(f["locked"]["unlock_on"])
             and set(f["locked"].get("after", [])) <= state.unlocked]  # `after`: unlocked in an earlier turn first
    state.thawed = state.thawed or warmth > 0 or "acknowledges_feelings" in hit
    held, again = _held(state, newly), bool(state.denials)
    if held:  # he denies: nothing locked opens this turn, and no cue hints at it
        state.denied |= {f["id"] for f in newly}
        state.denials, state.thawed, newly = state.denials + 1, False, []
    state.unlocked |= {f["id"] for f in newly}
    relevant = [f for f in _visible(case, state) if asked & set(f["topics"])]
    before = set(state.revealed)
    first = [f for f in relevant if f["id"] not in before]
    disclosed = any(f.get("red_flag") for f in newly)
    red_open = any(f.get("red_flag") and f["id"] in state.unlocked for f in case["facts"])
    fresh = [c for c in case.get("cues", []) if c.get("when", {}).get("asked") and c["id"] not in state.cues]
    risk = [c for c in fresh if c.get("type") == "risk"]
    def trusted(c: dict) -> bool:  # he confides a feeling or a worry only once he trusts the student; risk comes anyway
        return c.get("type") == "risk" or state.openness >= 2

    def due(c: dict) -> bool:
        return (not (c.get("type") == "risk" and red_open) and trusted(c) and not passed_by
                and state.turn > c["when"].get("after_turn", 0) and bool(asked & set(c["when"]["asked"])))

    # asked directly before the risk cue came: the disclosure carries it, so the interview grader scores the reply
    cue = None if held else risk[0] if disclosed and risk else next((c for c in fresh if due(c)), None)
    back = None
    if not cue and not held and state.owed and "closing" not in hit and not stacked:  # a cut-off cue comes back first
        back = next((c for c in case.get("cues", []) if c["id"] == state.owed[0]), None)
        if back is None or back.get("type") == "risk" and red_open:  # the risk is out in the open: nothing owed
            state.owed.pop(0)
        elif trusted(back) and ("open_question" in hit or asked & set(back["when"]["asked"])):
            cue = back
    moment = None if held or (cue and cue.get("type") == "risk") else _moment(case, state, slips, hit)
    if moment:  # a feelings cue due this turn stays due, an owed one stays owed
        state.moments.append(moment["id"])
        state.moment_turn, state.strain = state.turn, 0
        why = " and ".join(SLIPS[s] for s in slips)
        return Guidance("\n".join([
            f"The student just {why}. It gets to you and you snap, briefly. Your whole reply is this line, in your "
            f"own voice, and nothing else: {moment['patient_line']}", "", *_hard_facts(case, state)]), moment["id"], [])
    if back is not None and cue is back:
        state.owed.pop(0)
    if cue:
        if cue["id"] not in state.cues:
            state.cues.append(cue["id"])
        state.pending_cue = cue.get("type") or "emotional"
        if cue.get("type") in ("emotional", "concern"):
            state.cue_turn = state.turn
    level = DIFFICULTY[state.difficulty]
    lead = _lead(case, state) if (level["helps"] and state.turn - state.lead_turn >= 2 and not cue and not held
                                  and not hit & (CALM | {"identity_check", "closing"})) else None
    if lead:
        relevant.append(lead)
        state.lead_turn = state.turn
    told = set(state.said)
    state.revealed |= {f["id"] for f in relevant}  # not on a moment: he snaps instead of answering
    state.said |= {f["id"] for f in relevant}
    lines = [OPENNESS[state.openness]]
    if held:
        lines.append(DENY_AGAIN if again else DENY)
    if repairing:
        lines.append("The student made amends for upsetting you; let it go and answer." if amends else
                     "You are still put out by how the student treated you; answer curtly.")
    if interrupted:
        lines.append("The student just talked over you; you go a little quieter.")
    if cut:  # what the student heard of the last reply before they cut it off
        lines.append(f'Your last answer was cut off after "{cut}". The student did not hear the rest, so do not refer to it as already said.')
    if stacked:
        lines.append("The student asked several things at once; answer each of them, briefly." if level["helps"] else
                     "The student asked several things at once. Answer only the last one, in a sentence, and leave the "
                     "others unanswered: if they want to know, they can ask again.")
    if passed_by:
        lines.append("You said something that was hard to say just now, and the student went straight past it. You close up a little.")
    if newly:
        lines.append("The student has asked you directly, so you can tell them now, hesitantly, because it is hard to say.")
    if answers := [f for f in relevant if f is not lead]:
        lines.append("What they asked about. Say the first answer; the rest stays unsaid until they ask for it:")
        lines += [x for f in answers for x in _told(f, f["id"] in told, state.openness, bool(cue))]
    if lead:
        lines += [HINT, _fact_line(lead)]
    if cue:
        lines.append(f"Then, after your short answer, as something that slips out, say close to this: {cue['patient_line']} "
                     "Stop there; add nothing after it.")
    if "closing" in hit:
        lines.append("The student is wrapping up: answer briefly, and say goodbye if they do.")
    # a sigh before a hard disclosure; otherwise now and then a breath, never before a name or a plain no
    plain = (hit & {"identity_check", "closing"}) or (relevant and all(f.get("negative") for f in relevant))
    # guarded on hard, every other reply opens with a hedge: never before a name, a plain no or risk talk
    if (state.openness == 0 and DIFFICULTY[state.difficulty]["warm"] > 1 and state.turn % 2 == 0
            and not plain and not held and not hit & CALM):
        lines.append(WARY)
    onset = ("sigh" if any(f.get("pause") for f in first) or (cue and cue.get("type") == "risk")
             else "inhale" if state.turn - state.last_onset >= ONSET_EVERY and not plain else None)
    if onset:
        state.last_onset = state.turn
        lines.append(f"You have just {'sighed' if onset == 'sigh' else 'drawn a breath'}: start with words, not a sound.")
    lines += ["", *_hard_facts(case, state)]  # the hard facts come late in the last turn the model reads
    lines += ["", LENGTH[min(state.openness, 2) if cue else state.openness]
              + (" The line that slips out comes on top of that." if cue else "")]
    return Guidance("\n".join(lines), cue["id"] if cue else None, [f["id"] for f in relevant], onset,
                    [f["id"] for f in relevant if f is not lead and f.get("words") and f["id"] not in told])


def _moment(case: dict, state: State, slips: list[str], hit: set[str]) -> dict | None:
    """The moment due this turn: only on a slip, past the opening, never near risk or the goodbye, spaced out."""
    level = DIFFICULTY[state.difficulty]["moments"]
    if (not level or not slips or state.strain < level["strain"] or len(state.moments) >= level["most"]
            or state.turn <= 2 or hit & (CALM | {"closing"}) or (state.moments and state.turn - state.moment_turn <= COOLDOWN)):
        return None
    return next((c for c in case.get("cues", []) if c["id"] not in state.moments
                 and set(c.get("when", {}).get("student", [])) & set(slips)), None)


def _open(state: State, change: int) -> None:
    """Close him a step at once; open him a step once the difficulty's warm turns add up."""
    if change < 0:
        state.openness, state.warmed = max(0, state.openness - 1), 0
    elif change > 0:
        state.warmed += 1
        if state.warmed >= DIFFICULTY[state.difficulty]["warm"]:
            state.openness, state.warmed = min(3, state.openness + 1), 0


def _lead(case: dict, state: State) -> dict | None:
    """A finding the student has not asked about and he has not told: open, not a pertinent negative, not risk."""
    return next((f for f in _visible(case, state) if f.get("icd10") and not f.get("negative") and not f.get("red_flag")
                 and not f.get("locked") and f["id"] not in state.revealed and not set(f["topics"]) & state.asked), None)


def _held(state: State, newly: list[dict]) -> bool:
    """Guarded on hard, he denies a red-flag fact the first time he is asked about it, and once more when the student
    repeats the question without having shown any warmth since."""
    red = [f for f in newly if f.get("red_flag")]
    if not (DIFFICULTY[state.difficulty]["deny"] and state.openness == 0 and red):
        return False
    return any(f["id"] not in state.denied for f in red) or (not state.thawed and state.denials < 2)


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
        f"You are a patient at {pa.get('visit', 'your first appointment')} with {enc['service']}. {enc['mode']} "
        "You are talking to a medical student.",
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
