"""The generation pipeline as a LangGraph graph.

classify -> plan -> gather -> write -> verify -(failed required parts, at most 2 rounds)-> repair -> verify
                                              `-> settle -> assemble -> rehearse -> END
Code owns the clinical truth it can own (which criteria are met, the ICD-10 code, the risk ratings); the model writes
the story inside it, and every clinical statement must quote a fetched passage that code finds word for word and a
second call judges as support. A third call reads the whole draft for parts that contradict each other or the givens.
Anything that fails is dropped, never filled in.
"""

from __future__ import annotations

import json
import random
from typing import Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from . import profiles, rules, sources
from .assemble import assemble
from .llm import SONNET, WRITER
from .passages import Passage, quote_problem
from .rehearse import rehearse
from .schema import CaseDraft, Clashes, Classification, Pick, Verdicts, Written

MAX_REPAIRS = 2
MAX_SOURCE_CHARS = 170_000  # ~42k tokens of passages in the cached prompt prefix


class State(TypedDict, total=False):
    job_id: str
    description: str
    seed: int
    step: str  # the last finished step, for the progress shown in the app
    failed: str | None  # why the case could not be made
    classification: dict
    plan: dict
    passages: list[dict]
    draft: dict
    problems: list[dict]  # {ref, problem} from the last verification
    dropped: list[dict]  # optional items removed for good
    rewritten: list[dict]  # every verification failure, with the repair round it was found in
    repairs: int
    case: dict
    rehearsal: dict


def _models(config: RunnableConfig):
    return config["configurable"]["models"]


# ---------------------------------------------------------------- classify

CLASSIFY = """You turn a teacher's short description of a psychiatric patient into the parameters of a training case for
a medical-student interview (adult community mental health team, UK). Read only the description. Record what it says;
where it says nothing, choose what is most typical and list that choice under assumptions. Do not invent anything the
description contradicts. A description that is not an adult psychiatric presentation, is self-contradictory, or is
clinically impossible is not feasible: say why in one sentence.
Symptoms are the exception: list as present or absent only those the description itself states. Leave every other
symptom out of both lists, and do not list it as an assumption: the ICD-10 rules choose the rest to fit the severity, so a
typical symptom you add can push a mild case over into moderate."""


def classify(state: State, config: RunnableConfig) -> State:
    c: Classification = _models(config).structured("classify", SONNET, [{"type": "text", "text": CLASSIFY}],
                                                   f"Description:\n{state['description']}", Classification, 2000)
    out: State = {"classification": c.model_dump(), "step": "classify"}
    why = None
    if not c.feasible:
        why = c.reason
    elif c.diagnosis != "first_depressive_episode":
        why = (f"This looks like {c.diagnosis.replace('_', ' ')}. The generator can only make a first depressive episode "
               "(ICD-10 F32.0-F32.2) so far, because the patient's topics and the record grader cover only that.")
    elif c.psychotic_features:
        why = "Depression with psychotic symptoms (F32.3) is not supported yet."
    elif c.age < 18:
        why = "The cases are set in an adult mental health service; describe a patient aged 18 or over."
    elif c.duration_weeks < rules.DEPRESSIVE_EPISODE.min_duration_weeks:
        why = "A depressive episode needs symptoms for at least two weeks."
    return out | ({"failed": why} if why else {})


# ---------------------------------------------------------------- plan (code only)


def plan(state: State, config: RunnableConfig) -> State:
    c = state["classification"]
    try:
        met = profiles.choose_criteria(c["severity"], set(c["present"]), set(c["absent"]), c["ideation"] != "none",
                                       state["seed"])
    except profiles.Infeasible as e:
        return {"failed": f"The description cannot be a valid case: {e}.", "step": "plan"}
    course = rules.Course(duration_weeks=c["duration_weeks"])
    res = rules.evaluate(rules.DEPRESSIVE_EPISODE, met, course)
    slots = profiles.slots(profiles.DEPRESSION, met, c["ideation"], c["plan"], c["intent"], c["past_attempt"])
    return {"step": "plan", "plan": {
        "met": sorted(met), "code": res.code, "level": res.level, "reasons": list(res.reasons),
        "overall_risk": profiles.overall_risk(c["ideation"], c["plan"], c["intent"], c["past_attempt"]),
        "slots": [s.__dict__ for s in slots]}}


# ---------------------------------------------------------------- gather


PICK = """Choose the open-access review articles that best describe how this kind of patient presents: symptoms, course,
risk factors, comorbidity, differential diagnosis, suicide risk. Prefer adult clinical overviews over treatment trials,
biomarkers, imaging or drug-delivery papers. Choose none if none fits."""


def gather(state: State, config: RunnableConfig) -> State:
    p, c = profiles.DEPRESSION, state["classification"]
    chapters = list(p.statpearls)
    if c["context"] in p.extra_statpearls:
        chapters.insert(1, p.extra_statpearls[c["context"]])
    found: list[Passage] = []
    for i, (title, skip) in enumerate(chapters, 1):
        found += sources.statpearls_passages(title, f"S{i}", skip)
    found += sources.medlineplus_passages(p.medlineplus, "M1")
    cands = {a["pmcid"]: a for q in [p.epmc_query, *[f'TITLE:"{t}"' for t in c["search_terms"][:2] if t.strip()]]
             for a in sources.epmc_search(q)}
    if cands:
        listing = "\n\n".join(f"{a['pmcid']} ({a['year']}, {a['license']}): {a['title']}\n{a['abstract'][:700]}"
                              for a in cands.values())
        pick: Pick = _models(config).structured(
            "pick_articles", SONNET, [{"type": "text", "text": PICK}],
            f"Patient: {c['reason']}\n\nCandidates:\n{listing}", Pick, 300)
        for i, pmcid in enumerate([x for x in pick.pmcids if x in cands][:3], 1):
            found += sources.epmc_passages(cands[pmcid], f"E{i}")
    kept, used = [], 0
    for ps in found:  # StatPearls first, then MedlinePlus, then the articles; a passage that would pass the cap is skipped
        if used + len(ps.text) > MAX_SOURCE_CHARS:
            continue
        used += len(ps.text)
        kept.append(ps.dict())
    return {"passages": kept, "step": "gather"}


def passages_text(passages: list[dict]) -> str:
    return "# Source passages\n\n" + "\n\n".join(
        f"[{p['id']}] {p['doc']} | {p['section']}\n{p['text']}" for p in passages)


# ---------------------------------------------------------------- write and repair

WRITE = """You write the knowledge graph of a simulated psychiatric patient for a medical-student interview in an NHS adult
community mental health team. The case must be clinically accurate and feel like a real person.

Clinical truth comes only from the source passages above:
- Every fact of kind "clinical" must carry evidence: the passage id and a quote of 5-80 words copied word for word
  from that passage, which shows that the clinical content of the fact is a recognised part of this presentation.
  Personal specifics (a time of night, a name, a hobby) may be invented as long as they add no new clinical element.
- A fact of kind "negative" states plainly that something is absent; it needs no evidence.
- A fact of kind "persona" is the patient's life (people, work, home, wishes). It must not contain a symptom, diagnosis,
  medication, substance amount or risk statement; if it needs one, it is clinical.
- A clinical fact holds only the features its quotes' passages show. A named pattern (waking early, worse in the
  morning, drinking to get to sleep, how it developed over time, an absence such as no morning drinking) is a feature:
  quote a passage that names it, or leave it out. Numbers and times (how often, how long, how much) may be invented
  only to size a feature that is quoted, never to add one.
- In a criterion slot the symptom itself is chosen by the rules: quote the passage that best shows this kind of
  symptom belongs to depression, even if it is broader (for concentration: cognitive changes). Anything you add to
  the symptom is a feature as above.
- A passage that only lists questions to ask or areas to assess is not evidence that the patient has anything.
- The demographics sentence says only what its quotes say about this age and sex.
- Never quote, name or paraphrase DSM criteria. Never use a passage that is not listed above.
- If no passage supports something, leave it out rather than guess.

The person:
- `words` are what the patient says aloud: plain everyday words, short, never medical terms, never the chart read out,
  never in quotation marks. They say the same as `text`, nothing more.
- Every part must agree with every other part, with the met and absent criteria and with the risk profile you are
  given: how they sleep and drink, what keeps them going, how they feel about getting help, how they came to be seen.
- Work, home and social life must fit the function given for the level of the episode.
- Identity is fictional and UK-based. Use the age, sex and duration given.
- The summary prose may only restate facts from the facts list; it adds no clinical detail.
- Suicidal thoughts are described in plain terms (thoughts of ending her life, no method chosen), not as "passive" or
  "active": sources define those labels differently.
- Alcohol is given as drinks and how often (three large glasses of wine most nights). Give units only if they add up
  (a large glass of wine is about 3 units, a pint of ordinary beer about 2).
- A differential names the other diagnosis to consider, not this patient's own grading.
- Hidden concerns are what the patient has told no one yet. The GP's referral letter, the presenting complaint and
  anything else the student is shown must not already say them.
- Cues: one emotional and one concern cue; a risk cue only if there are suicidal thoughts. The patient line is one
  short spoken sentence."""


# How far daily life still works at each level of a depressive episode (our wording of the ICD-10 grading).
FUNCTION = {
    "mild": "distressed, but still keeps up most of work, home and social life, with some difficulty",
    "moderate": "has considerable difficulty keeping up work, home and social life",
    "severe": "can keep up very little of work, home or social life: typically off work, only just managing at home",
}


def _givens(state: State) -> str:
    """What the description and the rules fixed: the writer must keep it, the judge may take it as given."""
    c, pl = state["classification"], state["plan"]
    return f"""Fixed by the rules (do not change): ICD-10 {pl['code']} ({pl['level']} depressive episode, first episode).
Function at this level: {FUNCTION[pl['level']]}.
Present: {'; '.join(rules.DEPRESSIVE_EPISODE.criterion(x).label for x in pl['met'])}
Absent: {'; '.join(_absent(state)) or 'none'}
Duration: {c['duration_weeks']:g} weeks. Age {c['age']}, {c['sex']}.
Suicidal thoughts: {c['ideation']}; plan: {c['plan']}; intent: {c['intent']}; past attempt: {c['past_attempt']}.
Stressor: {c['stressor'] or 'none given'}."""


def _absent(state: State) -> list[str]:
    met = state["plan"]["met"]
    return [rules.DEPRESSIVE_EPISODE.criterion(x).label for x in profiles.DEPRESSION.criteria if x not in met]


def _plan_prompt(state: State) -> str:
    c, pl = state["classification"], state["plan"]
    slot_lines = "\n".join(f"- {s['id']} ({s['kind']}): {s['description']}" for s in pl["slots"])
    return f"""Teacher's description: {state['description']}

{_givens(state)}
Personality: {c['personality']}.
Other choices already made: {'; '.join(c['assumptions']) or 'none'}

Write one fact per slot, with the slot id, in this order:
{slot_lines}"""


def _writer_system(state: State) -> list[dict]:
    """Passages, then the writing rules, each followed by a cache point: write and repair share this prefix."""
    return [{"type": "text", "text": passages_text(state["passages"])}, {"cachePoint": {"type": "default"}},
            {"type": "text", "text": WRITE}, {"cachePoint": {"type": "default"}}]


def write(state: State, config: RunnableConfig) -> State:
    system = _writer_system(state)
    w: Written = _models(config).structured("write", WRITER, system,
                                            _plan_prompt(state) + "\n\nThis is the first draft: fill every part.",
                                            Written, 16000)
    try:
        d = CaseDraft.model_validate(w.model_dump())
    except ValueError as e:
        raise RuntimeError(f"write: the first draft left a part empty: {e}") from e
    return {"draft": d.model_dump(), "repairs": 0, "dropped": [], "step": "write"}


def repair(state: State, config: RunnableConfig) -> State:
    system = _writer_system(state)
    draft = state["draft"]
    problems = "\n".join(f"- {p['ref']}: {p['problem']}" for p in state["problems"])
    prompt = (f"{_plan_prompt(state)}\n\nYour draft:\n{json.dumps(draft, indent=1)}\n\nThese parts failed verification. "
              f"Rewrite only them, fixing each problem; if no passage can support a fact, write it so that it needs "
              f"none (a negative or a persona fact) only when that is still true to the case. Return only those "
              f"parts; leave every other part null or empty.\n{problems}")
    r: Written = _models(config).structured("repair", WRITER, system, prompt, Written, 8000)
    by_slot = {f.slot: f.model_dump() for f in r.facts}
    draft = {**draft, "facts": [by_slot.pop(f["slot"], f) for f in draft["facts"]] + list(by_slot.values())}
    if r.differentials:
        failed = {p["ref"] for p in state["problems"]}
        draft["differentials"] = [d for i, d in enumerate(draft["differentials"]) if f"D{i + 1}" not in failed] + \
                                 [d.model_dump() for d in r.differentials]
    if r.demographics:
        draft["demographics"] = r.demographics.model_dump()
    if r.summary:
        draft["summary"] = r.summary.model_dump()
    if r.cues:
        draft["cues"] = [c.model_dump() for c in r.cues]
    return {"draft": draft, "repairs": state.get("repairs", 0) + 1, "step": "repair"}


# ---------------------------------------------------------------- verify

VERIFY = """You check a simulated patient case against its sources. For each item judge only from the quoted passages and
what the item says. Be strict: a quote that is merely on the same topic does not support a claim.
- supported: for clinical items, true only if the quotes state or directly imply the clinical content of the claim (the
  symptom, pattern, risk factor or finding is a recognised part of this presentation). Check each clinical feature on
  its own: a named pattern (waking early, worse in the morning, drinking to get to sleep, a course over time, an
  absence such as no morning drinking) must be in the quoted passages, or supported is false. A number or time (how
  often, how long, how much, which hour) is a personal specific only when it sizes a feature the passages state and
  adds no new one. Names and places are fine. A passage that only lists questions to ask or areas to assess shows no
  feature. A statement that something is "typical" needs a passage that says so. For persona and negative items
  answer true.
- An item with "given_by_rules" is an ICD-10 criterion the rules chose for this patient: the symptom it names, with
  its usual definition (for mood: most of the day, nearly every day), is given. The quotes need only show that this
  kind of symptom belongs to depression, and a broader statement that covers it (for concentration: cognitive
  changes) is enough for that. Judge every feature beyond the given symptom as above.
- Personal specifics include how often (most nights), when and where (lying awake in bed), how long (half an hour),
  and who and what it is about. They are fine on a supported feature and never need a quote of their own.
- words_faithful: the patient's words say the same as the clinical text and add no clinical fact. True when there are
  no words.
- clinical_claim: for persona items, true if the text or words assert a medical fact that would need a source. For
  negative items, true if they assert anything clinical as present (a symptom, illness, medication, substance use,
  event) rather than only absent; what is kept at home (access to means) is a life detail, not a clinical claim.
  False otherwise.
- For the item "summary" (the prose, the patient's cue lines and the identity): supported is false if any of it states a
  clinical detail that is in neither its facts list nor its givens. Saying a listed fact again in other or everyday
  words is supported. Ages, names, places, jobs, relationships and who referred the patient are not clinical details.
- reason: one short sentence."""


def _items(state: State) -> tuple[list[dict], list[dict]]:
    """(items for the model, problems found by code). Code checks slot coverage, kinds and every quote."""
    by_id = {p["id"]: Passage(**p) for p in state["passages"]}
    slots = {s["id"]: s for s in state["plan"]["slots"]}
    d, items, problems = state["draft"], [], []
    if len(d["facts"]) != len({f["slot"] for f in d["facts"]}) or any(f["slot"] not in slots for f in d["facts"]):
        raise ValueError("call _one_per_slot first")

    def quotes_ok(ref: str, ev: list[dict]) -> list[dict] | None:
        if not ev:
            problems.append({"ref": ref, "problem": "a clinical statement needs at least one quote"})
            return None
        bad = [(e, quote_problem(e["quote"], by_id.get(e["passage_id"]))) for e in ev]
        bad = [f"{e['passage_id']}: {why}" for e, why in bad if why]
        if bad:
            problems.append({"ref": ref, "problem": "; ".join(bad)})
            return None
        return [{**e, "passage": by_id[e["passage_id"]].text} for e in ev]

    seen = {f["slot"] for f in d["facts"]}
    for f in d["facts"]:
        want = slots[f["slot"]]["kind"]
        if want in ("criterion", "clinical") and f["kind"] != "clinical":
            problems.append({"ref": f["slot"], "problem": "this fact is clinical and must be cited"})
            continue
        if want == "negative" and f["kind"] != "negative":
            problems.append({"ref": f["slot"], "problem": "this fact must state an absence (kind negative)"})
            continue
        if want == "persona" and f["kind"] != "persona":
            problems.append({"ref": f["slot"], "problem": "this fact is about the patient's life (kind persona)"})
            continue
        ev = quotes_ok(f["slot"], f["evidence"]) if f["kind"] == "clinical" else []
        if ev is not None:
            item = {"ref": f["slot"], "kind": f["kind"], "claim": f["text"], "words": f["words"], "quotes": ev}
            if want == "criterion":  # e.g. "Reduced concentration and attention: present", chosen by the rules
                item["given_by_rules"] = slots[f["slot"]]["description"].split(";")[0]
            items.append(item)
    problems += [{"ref": sid, "problem": "missing"} for sid, s in slots.items() if s["required"] and sid not in seen]
    for i, f in enumerate(d.get("extra_facts", []), 1):
        ref = f"X{i}"
        ev = quotes_ok(ref, f["evidence"]) if f["kind"] == "clinical" else []
        if ev is not None:
            items.append({"ref": ref, "kind": f["kind"], "claim": f["text"], "words": f["words"], "quotes": ev})
    for i, x in enumerate(d["differentials"], 1):
        if (ev := quotes_ok(f"D{i}", x["evidence"])) is not None:
            items.append({"ref": f"D{i}", "kind": "clinical", "claim": f"Differential diagnosis to consider: {x['text']}",
                          "words": "", "quotes": ev})
    if (ev := quotes_ok("demographics", d["demographics"]["evidence"])) is not None:
        items.append({"ref": "demographics", "kind": "clinical", "claim": d["demographics"]["text"], "words": "", "quotes": ev})
    # only required facts: they all survive or the job fails, so the prose cannot lean on a fact that gets dropped
    facts = "\n".join(f"- {f['text']}" for f in d["facts"] if slots[f["slot"]]["required"])
    prose = {"summary": d["summary"], "cue_lines": [c["patient_line"] for c in d["cues"]], "identity": d["identity"]}
    items.append({"ref": "summary", "kind": "summary", "claim": json.dumps(prose, indent=1), "words": "",
                  "quotes": [], "facts": facts, "givens": _givens(state)})
    return items, problems


CONSISTENT = """You read a whole simulated patient case and find the parts that cannot all be true together. Report only
real clashes:
- two parts that contradict each other;
- a part that goes against the fixed givens, including how well the patient still functions at this level;
- numbers that do not add up (amounts, units, dates, ages, durations);
- a hidden concern that the referral letter, the presenting complaint or another part the student is shown already
  says.
The same thing in other words is not a clash, and nor is a detail that one part has and another leaves out. For each
clash give the refs involved, the one ref to rewrite, and the problem in one sentence that tells the writer what to
change. Return no clashes if there are none."""


def _parts(d: dict) -> dict[str, Any]:
    """The whole draft by ref, as verification and repair name its parts."""
    parts: dict[str, Any] = {f["slot"]: {"text": f["text"], "words": f["words"]} for f in d["facts"]}
    parts |= {f"X{i}": {"text": f["text"], "words": f["words"]} for i, f in enumerate(d.get("extra_facts", []), 1)}
    parts |= {f"D{i}": x["text"] for i, x in enumerate(d["differentials"], 1)}
    parts["demographics"] = d["demographics"]["text"]
    parts["summary"] = {"summary": d["summary"], "cue_lines": [c["patient_line"] for c in d["cues"]],
                        "identity": d["identity"]}
    return parts


def _clashes(state: State, config: RunnableConfig) -> list[dict]:
    """Parts of the draft that disagree with each other or with the givens, as problems on the part to rewrite."""
    parts = _parts(state["draft"])
    c: Clashes = _models(config).structured(
        "consistency", SONNET, [{"type": "text", "text": CONSISTENT}],
        f"{_givens(state)}\n\nParts:\n{json.dumps(parts, indent=1)}\n\nList the clashes.", Clashes, 3000)
    out = []
    for x in c.clashes:
        ref = x.fix if x.fix in parts else next((r for r in x.refs if r in parts), "summary")
        others = [r for r in x.refs if r != ref and r in parts]
        out.append({"ref": ref, "problem": f"disagrees with {', '.join(others) or 'the givens'}: {x.problem}"})
    return out


def _one_per_slot(state: State) -> tuple[dict, list[dict]]:
    """The draft with one fact per planned slot (the first); repeats and unplanned slots are dropped as problems."""
    slots, seen, keep, gone = {s["id"] for s in state["plan"]["slots"]}, set(), [], []
    for f in state["draft"]["facts"]:
        if f["slot"] in slots and f["slot"] not in seen:
            seen.add(f["slot"])
            keep.append(f)
        else:
            gone.append({"ref": f"slot {f['slot']}", "problem": "a second fact for this slot, or a slot that was not asked for"})
    return {**state["draft"], "facts": keep}, gone


def verify(state: State, config: RunnableConfig) -> State:
    draft, gone = _one_per_slot(state)
    state = {**state, "draft": draft}
    items, problems = _items(state)
    problems = gone + problems
    v: Verdicts = _models(config).structured(
        "verify", SONNET, [{"type": "text", "text": VERIFY}],
        "Items:\n" + json.dumps(items, indent=1) + "\n\nReturn one check per item ref.", Verdicts, 8000)
    checks = {c.ref: c for c in v.checks}
    kinds = {i["ref"]: i["kind"] for i in items}
    for ref, kind in kinds.items():
        c = checks.get(ref)
        if c is None:
            problems.append({"ref": ref, "problem": "not checked"})
        elif not c.supported:
            problems.append({"ref": ref, "problem": f"not supported by the quotes: {c.reason}"})
        elif not c.words_faithful:
            problems.append({"ref": ref, "problem": f"the patient's words do not match the fact: {c.reason}"})
        elif kind in ("persona", "negative") and c.clinical_claim:
            problems.append({"ref": ref, "problem": f"a {kind} fact carries an uncited clinical claim: {c.reason}"})
    problems += _clashes(state, config)
    # every failure is kept for the review, including those a rewrite fixed
    rewritten = state.get("rewritten", []) + [p | {"round": state.get("repairs", 0)} for p in problems]
    return {"draft": draft, "problems": problems, "rewritten": rewritten, "step": "verify"}


def _required(state: State) -> set[str]:
    return {s["id"] for s in state["plan"]["slots"] if s["required"]} | {"demographics", "summary"}


def after_verify(state: State) -> str:
    blocking = [p for p in state["problems"] if p["ref"] in _required(state)]
    if blocking and state.get("repairs", 0) < MAX_REPAIRS:
        return "repair"
    return "settle"


def settle(state: State, config: RunnableConfig) -> State:
    """Drop what failed. A case missing a required part is not saved at all."""
    req = _required(state)
    blocking = [p for p in state["problems"] if p["ref"] in req]
    if blocking:
        return {"failed": "Some required parts could not be backed by the sources after two rewrites: " +
                          "; ".join(f"{p['ref']} ({p['problem']})" for p in blocking[:6]), "step": "settle"}
    bad = {p["ref"] for p in state["problems"]}
    d = state["draft"]
    dropped = list(state["problems"])
    differentials = [x for i, x in enumerate(d["differentials"], 1) if f"D{i}" not in bad]
    if not differentials:
        return {"failed": "No differential diagnosis could be backed by the sources.", "step": "settle"}
    draft = {**d, "facts": [f for f in d["facts"] if f["slot"] not in bad],
             "extra_facts": [f for i, f in enumerate(d.get("extra_facts", []), 1) if f"X{i}" not in bad],
             "differentials": differentials}
    return {"draft": draft, "dropped": dropped, "step": "settle"}


# ---------------------------------------------------------------- assemble and rehearse


def assemble_node(state: State, config: RunnableConfig) -> State:
    return {"case": assemble(state), "step": "assemble"}


def rehearse_node(state: State, config: RunnableConfig) -> State:
    return {"rehearsal": rehearse(state["case"], _models(config)), "step": "rehearse"}


def _stop_if_failed(nxt: str):
    return lambda state: END if state.get("failed") else nxt


def build(checkpointer=None):
    g = StateGraph(State)
    for name, fn in [("classify", classify), ("plan", plan), ("gather", gather), ("write", write), ("verify", verify),
                     ("repair", repair), ("settle", settle), ("assemble", assemble_node), ("rehearse", rehearse_node)]:
        g.add_node(name, fn)
    g.add_edge(START, "classify")
    g.add_conditional_edges("classify", _stop_if_failed("plan"))
    g.add_conditional_edges("plan", _stop_if_failed("gather"))
    g.add_edge("gather", "write")
    g.add_edge("write", "verify")
    g.add_conditional_edges("verify", after_verify, {"repair": "repair", "settle": "settle"})
    g.add_edge("repair", "verify")
    g.add_conditional_edges("settle", _stop_if_failed("assemble"))
    g.add_edge("assemble", "rehearse")
    g.add_edge("rehearse", END)
    return g.compile(checkpointer=checkpointer)


def seed_for(job_id: str) -> int:
    return random.Random(job_id).randrange(1 << 30)


def initial(job_id: str, description: str) -> dict[str, Any]:
    return {"job_id": job_id, "description": description, "seed": seed_for(job_id), "step": "queued"}
