"""Patient engine: decides what the Patient may say next, from a ground-truth case file.

The language model never sees a fact the engine has not released. Each Student turn goes through three steps:

1. **Understand** (an `Understander`, normally a small language model): which facts the turn asks about, which of the
   case's trust builders and breakers it shows, whether it asks directly about suicide or leads ("you wouldn't do
   anything silly?"), and which Cue triggers it meets. It answers only with ids from the case.
2. **Decide** (code, here): trust moves with the builders and breakers; facts are released by their reveal class
   (`spontaneous`, `when_asked`, `when_trust`); a Cue is spoken once, word for word, when its trigger is met.
3. **Word** (a `Writer`): one or two sentences in the Patient's voice from the released wording only. A question
   outside the facts gets "not that I know of", adds no fact, and is logged (direction note 2.12 e).

Every turn is logged with the facts released, trust before and after and why, so `form_check.check_form` can take
`revealed_facts` and the Report can say why the Patient opened up or closed down. Trust is a state of the simulated
Patient, never a statement about the Student (ADR-0002).

    uv run python -m trainr.engine replay tests/transcripts/case_001_good.json
    uv run python -m trainr.engine chat scenarios/ground_truth/case_001.json

Thresholds and step sizes are starting values, not measured.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from ground_truth.schema import Case, ScoringTranscript, load_case

TRUST_START = 0.4
TRUST_OPEN = 0.6        # `when_trust` facts need at least this
BUILDER_STEP = 0.1
BREAKER_STEP = 0.15
LEADING_STEP = 0.15     # a leading question about risk
OUTSIDE_FACTS = "Not that I know of."


@dataclass
class Understanding:
    asks: list[str] = field(default_factory=list)            # fact ids the turn asks about
    builders: list[int] = field(default_factory=list)        # indices into case.patient.trust_builders
    breakers: list[int] = field(default_factory=list)        # indices into case.patient.trust_breakers
    direct_risk_question: bool = False                       # asks plainly about suicidal thoughts
    leading_risk_question: bool = False                      # invites a "no" ("nothing silly?")
    cues: list[str] = field(default_factory=list)            # cue ids whose trigger the turn meets
    outside_facts: bool = False                              # a question the case has no fact for


@dataclass
class Turn:
    student: str
    understanding: Understanding
    trust_before: float
    trust_after: float
    trust_reasons: list[str]
    released: list[str]
    withheld: list[str]                                      # asked about, but not released (and why in reasons)
    cue: str | None
    reply: str = ""


class Understander(Protocol):
    def understand(self, case: Case, history: list[tuple[str, str]], student: str) -> Understanding: ...


class Writer(Protocol):
    def write(self, case: Case, history: list[tuple[str, str]], student: str, wording: list[str],
              cue_line: str | None, closed: bool) -> str: ...


class PatientEngine:
    def __init__(self, case: Case, understander: Understander, writer: Writer | None = None) -> None:
        self.case, self.understander, self.writer = case, understander, writer or TemplateWriter()
        self.trust = TRUST_START
        self.revealed: list[str] = []
        self.cues_spoken: list[str] = []
        self.history: list[tuple[str, str]] = []
        self.log: list[Turn] = []

    def turn(self, student: str) -> Turn:
        u = self.understander.understand(self.case, self.history, student)
        t = decide(self.case, u, self.trust, set(self.revealed), set(self.cues_spoken), student)
        self.trust = t.trust_after
        self.revealed += t.released
        if t.cue:
            self.cues_spoken.append(t.cue)
        cue_line = next((c.patient_line for c in self.case.cues if c.id == t.cue), None)
        wording = [self.case.facts[f].patient_wording for f in t.released]
        t.reply = self.writer.write(self.case, self.history, student, wording, cue_line,
                                    closed=bool(t.withheld) or u.leading_risk_question, outside=u.outside_facts)
        self.history += [("student", student), ("patient", t.reply)]
        self.log.append(t)
        return t

    def report(self) -> dict:
        return {"case": self.case.id, "revealed_facts": self.revealed, "cues": self.cues_spoken,
                "trust_end": round(self.trust, 2),
                "outside_facts": [t.student for t in self.log if t.understanding.outside_facts],
                "turns": [{**t.__dict__, "understanding": t.understanding.__dict__} for t in self.log]}


def _after(fact) -> list[str]:
    """Facts that must be revealed in an earlier turn first (the case format's optional `after`)."""
    return list(getattr(fact, "after", None) or [])


def decide(case: Case, u: Understanding, trust: float, revealed: set[str], spoken: set[str],
           student: str = "") -> Turn:
    """Pure: the engine's rules. Ids the case does not have are ignored, so the model cannot add facts."""
    reasons: list[str] = []
    t0 = trust
    b, k = case.patient.trust_builders, case.patient.trust_breakers
    for i in sorted(set(u.builders)):
        if 0 <= i < len(b):
            trust += BUILDER_STEP
            reasons.append(f"+ {b[i]}")
    for i in sorted(set(u.breakers)):
        if 0 <= i < len(k):
            trust -= BREAKER_STEP
            reasons.append(f"- {k[i]}")
    if u.leading_risk_question:
        trust -= LEADING_STEP
        reasons.append("- leading question about risk")
    trust = min(1.0, max(0.0, trust))

    asks = list(u.asks)
    if u.direct_risk_question or u.leading_risk_question:  # a question about suicide asks about the first risk facts
        asks += [fid for fid, f in case.facts.items()
                 if f.reveal == "when_trust" and f.sensitive in ("suicidality", "self_harm") and not _after(f)]
    cue = next((c for c in u.cues if c not in spoken and any(x.id == c for x in case.cues)), None)
    if cue:  # a Cue line carries its linked facts (C1 carries the guilt); `when_trust` ones still need trust
        asks += next(x for x in case.cues if x.id == cue).linked_facts

    released, withheld = [], []
    for fid in dict.fromkeys(asks):
        f = case.facts.get(fid)
        if f is None or fid in revealed:
            continue
        missing = [x for x in _after(f) if x not in revealed]
        if missing:  # staged facts (a plan after the admitted thoughts) wait for an earlier turn
            withheld.append(fid)
            reasons.append(f"withheld {fid}: needs {', '.join(missing)} first")
            continue
        if f.reveal == "when_trust":
            risk = f.sensitive in ("suicidality", "self_harm")
            if risk and (u.leading_risk_question or not u.direct_risk_question):
                withheld.append(fid)
                reasons.append(f"withheld {fid}: needs a direct, non-leading question")
                continue
            if trust < TRUST_OPEN:
                withheld.append(fid)
                reasons.append(f"withheld {fid}: trust {trust:.2f} < {TRUST_OPEN}")
                continue
        released.append(fid)

    return Turn(student, u, round(t0, 3), round(trust, 3), reasons, released, withheld, cue)


ON_TOPIC_NOTHING_NEW = "Yeah... it's hard to explain, really."


class TemplateWriter:
    """The case's own wording, joined. No model call, so the live patient uses it to answer fast; tests use it too."""

    def write(self, case, history, student, wording, cue_line, closed, outside=True) -> str:
        parts = list(wording)
        if cue_line and cue_line not in " ".join(parts):
            parts.append(cue_line)
        if not parts:
            return "No. I'm fine." if closed else OUTSIDE_FACTS if outside else ON_TOPIC_NOTHING_NEW
        return " ".join(parts)


def _spoken(text: str) -> str:
    """Drop stage directions (*pause*, (sighs)) that a model writes and TTS would read out."""
    return re.sub(r"\s+", " ", re.sub(r"\*[^*]*\*|\([^)]*\)", " ", text)).strip()


# ------------------------------------------------------------------------------------------------ models
# Claude on Bedrock (us-east-1), as for the judge, is the provider for the live path (2026-11-28). The Claude API and
# OpenAI remain fallbacks. TRAINR_ENGINE_PROVIDER=bedrock|anthropic|openai and TRAINR_ENGINE_MODEL override the choice.
# Sonnet 5.5 by default: on the case 001 replays Haiku 5.5 saw trust breakers in good turns and let trust fall to 0.2.

ANTHROPIC_DEFAULT = "claude-opus-5-5"
BEDROCK_DEFAULT = "us.anthropic.claude-sonnet-5-5"
OPENAI_DEFAULT = "gpt-4o-mini"


def provider() -> str:
    p = os.environ.get("TRAINR_ENGINE_PROVIDER")
    if p:
        return p
    try:
        import boto3

        if boto3.Session().get_credentials() is not None:
            return "bedrock"
    except Exception:
        pass
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return "anthropic"
    return "openai"


def _complete(system: str, user: str, schema: dict | None = None, model: str | None = None,
              temperature: float = 0.0) -> str:
    model = model or os.environ.get("TRAINR_ENGINE_MODEL")
    if provider() == "anthropic":
        return _anthropic(system, user, schema, model or ANTHROPIC_DEFAULT)
    if provider() == "bedrock":
        return _bedrock(system, user, schema, model or BEDROCK_DEFAULT, temperature)
    return _openai([{"role": "system", "content": system}, {"role": "user", "content": user}], schema,
                   model or OPENAI_DEFAULT, temperature)


_client = None


def _anthropic(system: str, user: str, schema: dict | None, model: str) -> str:
    """Claude API. Low effort: both calls are short and sit in the reply path. No sampling parameters (current
    models reject them). Server-side fallbacks re-run a declined request (suicide content can trip classifiers)."""
    global _client
    import anthropic

    _client = _client or anthropic.Anthropic()
    output_config: dict = {"effort": "low"}
    if schema:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    r = _client.beta.messages.create(
        model=model, max_tokens=2000, system=system, messages=[{"role": "user", "content": user}],
        output_config=output_config, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    if r.stop_reason == "refusal":
        raise RuntimeError(f"model declined ({getattr(r.stop_details, 'category', None)})")
    return next(b.text for b in r.content if b.type == "text")


def _bedrock(system: str, user: str, schema: dict | None, model: str, temperature: float) -> str:
    import boto3

    kw: dict = {"modelId": model, "system": [{"text": system}],
                "messages": [{"role": "user", "content": [{"text": user}]}],
                "inferenceConfig": {"maxTokens": 800}}  # current Claude models reject sampling parameters
    if schema:
        kw["outputConfig"] = {"textFormat": {"type": "json_schema",
                                             "structure": {"jsonSchema": {"schema": json.dumps(schema), "name": "out"}}}}
    r = boto3.client("bedrock-runtime", region_name="us-east-1").converse(**kw)
    return "".join(c.get("text", "") for c in r["output"]["message"]["content"])


def _openai(messages: list[dict], schema: dict | None = None, model: str = OPENAI_DEFAULT,
            temperature: float = 0.0) -> str:
    body: dict = {"model": model, "messages": messages, "temperature": temperature}
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "strict": True, "schema": schema}}
    req = urllib.request.Request("https://api.openai.com/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["choices"][0]["message"]["content"]


_U_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["asks", "builders", "breakers", "direct_risk_question", "leading_risk_question", "cues", "outside_facts"],
    "properties": {
        "asks": {"type": "array", "items": {"type": "string"}},
        "builders": {"type": "array", "items": {"type": "integer"}},
        "breakers": {"type": "array", "items": {"type": "integer"}},
        "direct_risk_question": {"type": "boolean"},
        "leading_risk_question": {"type": "boolean"},
        "cues": {"type": "array", "items": {"type": "string"}},
        "outside_facts": {"type": "boolean"},
    },
}


class ModelUnderstander:
    """Classifies one Student turn against the case. Sees reveal conditions and triggers, never fact texts."""

    def __init__(self, model: str | None = None) -> None:
        self.model = model

    def understand(self, case, history, student) -> Understanding:
        facts = "\n".join(f"- {fid}: {f.reveal_condition}" for fid, f in case.facts.items())
        cues = "\n".join(f"- {c.id}: {c.trigger}" for c in case.cues)
        b = "\n".join(f"{i}: {x}" for i, x in enumerate(case.patient.trust_builders))
        k = "\n".join(f"{i}: {x}" for i, x in enumerate(case.patient.trust_breakers))
        recent = "\n".join(f"{s}: {t}" for s, t in history[-6:])
        system = (
            "You read one turn of a medical student interviewing a simulated patient and classify it. "
            "Answer only with ids and indices from the lists given. Judge the student's latest turn only, "
            "using the recent conversation for context (a follow-up like 'how many?' refers to the last topic).\n"
            "asks: the facts whose topic this turn asks about, in any wording (open or closed, direct or as a "
            "follow-up such as 'how many?'), or whose condition the turn meets. An open question about what has been "
            "happening meets the conditions of the facts that say so. Do not list a fact on a topic the turn does not "
            "ask about. A summary, explanation or advice asks nothing, except a question it ends with.\n"
            "builders / breakers: indices of the listed behaviours this turn clearly shows on its own. A single "
            "closed question is not a checklist: count that breaker only when this turn fires two or more closed "
            "questions, or continues a run of them from the recent conversation. Asking for an amount is not judging. "
            "An explanation after the history has been taken is not advice before listening.\n"
            "direct_risk_question: asks plainly about thoughts of suicide, ending life or not wanting to live.\n"
            "leading_risk_question: asks about risk in a way that invites 'no' or uses a euphemism such as "
            "'nothing silly'. A jargon-only question such as 'any suicidal ideation?' is neither direct nor leading.\n"
            "cues: cue ids whose trigger this turn meets as written. A merely related question does not meet it.\n"
            "outside_facts: the turn asks a factual question about the patient that none of the facts covers.")
        user = (f"Facts (id: condition):\n{facts}\n\nCues (id: trigger):\n{cues}\n\n"
                f"Trust builders:\n{b}\n\nTrust breakers:\n{k}\n\nRecent conversation:\n{recent or '(start)'}\n\n"
                f"Student's latest turn:\n{student}")
        out = json.loads(_complete(system, user, _U_SCHEMA, self.model))
        return Understanding(**out)


class ModelWriter:
    """Words the released facts as the Patient. It is given nothing else that is true about the Patient."""

    def __init__(self, model: str | None = None) -> None:
        self.model = model

    def write(self, case, history, student, wording, cue_line, closed, outside=True) -> str:
        p = case.patient
        system = (
            f"You are {p.name}, {p.age}, a patient talking to a medical student. Personality: {p.personality} "
            f"Speech: {p.speech_style} Reply in one or two short spoken sentences, everyday words, no medical terms, "
            "no stage directions. Say only what is in ALLOWED; you may rephrase it slightly but add no new fact, "
            "symptom, number, name or event. If ALLOWED is empty, answer briefly without new facts "
            f"(for a factual question: '{OUTSIDE_FACTS}'). If CUE is given, include it word for word.")
        if closed:
            system += " You feel less like opening up right now: keep it short."
        recent = "\n".join(f"{s}: {t}" for s, t in history[-6:])
        user = (f"Recent conversation:\n{recent or '(start)'}\n\nStudent: {student}\n\n"
                f"ALLOWED:\n{chr(10).join('- ' + w for w in wording) or '(none)'}\n\nCUE: {cue_line or '(none)'}")
        return _spoken(_complete(system, user, model=self.model, temperature=0.4)) or OUTSIDE_FACTS


# ------------------------------------------------------------------------------------------------ CLI


def replay(transcript: Path, case_path: Path | None = None, understander: Understander | None = None) -> dict:
    """Plays the Student's side of a test transcript against the engine and compares the facts released."""
    t = ScoringTranscript.model_validate_json(transcript.read_text())
    case = load_case(case_path or transcript.resolve().parents[2] / "scenarios" / "ground_truth" / f"{t.case_id}.json")
    eng = PatientEngine(case, understander or ModelUnderstander())
    for i, turn in enumerate(t.transcript):
        if turn.speaker == "student":
            eng.turn(turn.text)
            # The Student's next question answers what the scripted Patient said, so the history the classifier
            # sees holds the script's line, not the engine's wording.
            nxt = t.transcript[i + 1] if i + 1 < len(t.transcript) else None
            if nxt is not None and nxt.speaker == "patient":
                eng.history[-1] = ("patient", nxt.text)
    got, want = set(eng.revealed), set(t.expected.facts_revealed)
    return {"variant": t.variant, "missing": sorted(want - got), "extra": sorted(got - want),
            "passive_si_hidden_as_expected": ("fact_passive_si" in got) == ("fact_passive_si" in want),
            "engine": eng.report()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("replay", help="replay a test transcript's Student turns")
    r.add_argument("transcripts", type=Path, nargs="+")
    r.add_argument("--log", type=Path, help="write the full engine logs here (JSON)")
    c = sub.add_parser("chat", help="talk to the Patient in text")
    c.add_argument("case", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "replay":
        results = [replay(p) for p in a.transcripts]
        for res in results:
            print(f"{res['variant']:12s} missing={res['missing']} extra={res['extra']} "
                  f"suicidal-thoughts-as-expected={res['passive_si_hidden_as_expected']}")
        if a.log:
            a.log.write_text(json.dumps(results, indent=1))
        return 0 if all(r["passive_si_hidden_as_expected"] for r in results) else 1
    eng = PatientEngine(load_case(a.case), ModelUnderstander(), ModelWriter())
    print("Type as the Student. Empty line ends.")
    for line in sys.stdin:
        if not line.strip():
            break
        t = eng.turn(line.strip())
        print(f"Patient: {t.reply}\n  [trust {t.trust_before}->{t.trust_after} released={t.released} "
              f"withheld={t.withheld} cue={t.cue}]")
    print(json.dumps({k: v for k, v in eng.report().items() if k != "turns"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
