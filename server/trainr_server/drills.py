"""Drills (GLOSSARY, docs/adr/0010): from a graded Interview, the student goes back to one Moment, the patient says
its line again in the same state, and the student has two minutes to answer it differently.

Practice only: nothing here writes to the Interview's Session or changes a grade. The feedback is what the patient
did (from the controller replay, no model) and, a few seconds later, the Report's own checks for that cue, answered by
the unchanged trainr judge on the Drill's transcript, with no level and no grade.
"""

from __future__ import annotations

import json
import logging
import re
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timezone
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import object_session

from trainr import judge, score, verify

from . import cases, config, db as store, replay
from .db import Drill, Session, Turn, now

log = logging.getLogger("trainr.drills")
AFTER_NOTE = ("submitted", "grading", "done", "failed")  # a Drill shows locked facts, so never before the note is in
KIND = {"risk": "Risk", "emotional": "Emotional", "concern": "Concern"}
CRITERION = {"risk": "R1", "emotional": "E1", "concern": "E1"}
LINE_MATCH = 0.75  # how close a reply must come to the cue's patient_line to count as having said it
MAX_RESUME = 48_000  # bytes of start data in the dispatch metadata; the oldest history goes first beyond it
STALE = 120  # seconds past a Drill's time after which an unfinished one is closed when the Moments are listed
RUNS = 3


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def drill_of(s: Session) -> Drill | None:
    db = object_session(s)
    return db.get(Drill, s.id) if db is not None else None


def turns_of(db, sid: str) -> list[dict]:
    return [replay.as_dict(t) for t in db.scalars(select(Turn).where(Turn.session_id == sid).order_by(Turn.id))]


# ---------------------------------------------------------------- moments of an Interview


def moments(case: dict, w: replay.Walk) -> list[dict]:
    """One per reply that carried a cue and really said its line (the agent tags every item of the reply)."""
    cues = {c["id"]: c for c in case.get("cues", [])}
    out = []
    for i, s in enumerate(w.steps):
        c = cues.get(s.cue)
        if c is None:
            continue
        p = next((p for p in s.patient if c["id"] in (p["cues"] or [])
                  and verify.quote_matches(c["patient_line"], p["text"] or "", LINE_MATCH)), None)
        if p is not None:
            out.append({"step": i, "turn": p, "cue": c})
    return out


def _opening(text: str, line: str, interrupted: bool) -> str:
    """The line to say again: the stored reply, cut after the cue's sentence if the student talked over its end. A
    Moment is found by a close match, so when the line is not in the reply word for word the cut goes at the first
    clause end where the reply comes close to it."""
    if not interrupted:
        return text
    m = re.search(re.escape(line.rstrip(".!? ")), text, re.I)
    if m:
        cut = m.end()
    else:
        ends = [x.start() for x in re.finditer(r"[,;:.!?]", text)]
        cut = next((e for r in (0.9, LINE_MATCH) for e in ends if verify.quote_matches(line, text[:e], r)), None)
        if cut is None:
            return text
    return text[:cut].rstrip(",;: ") + "."


def start_data(case: dict, turns: list[dict], w: replay.Walk, m: dict, seconds: int) -> dict:
    """What the patient agent starts a Drill from (dispatch metadata `resume`)."""
    s = w.steps[m["step"]]
    # the whole reply up to the item that said the line is said again (the agent posts one turn per item)
    reply = s.patient[:s.patient.index(m["turn"]) + 1]
    k = next(i for i, t in enumerate(turns) if t["id"] == reply[0]["id"])
    before = turns[:k]
    history = [["assistant" if t["speaker"] == "patient" else "user", t.get("played_text") or t["text"]]
               for t in before if (t["text"] or "").strip()]
    opening = " ".join([t["text"] for t in reply[:-1]] + [_opening(m["turn"]["text"], m["cue"]["patient_line"],
                                                                   bool(m["turn"]["interrupted"]))])
    replies = bool(w.lead) + sum(bool(x.patient) for x in w.steps[:m["step"]])  # replies, not items, as the agent counts
    data = {"state": s.after, "history": history, "opening": opening, "cue": s.cue, "revealed": s.revealed,
            "replies": replies, "max_seconds": seconds}
    while len(json.dumps(data)) > MAX_RESUME and len(data["history"]) > 2:
        data["history"] = data["history"][2:]
    return data


def interview_after(case: dict, w: replay.Walk, m: dict, seconds: int) -> dict:
    """What the patient did in the Interview in the `seconds` after the line (patient times: student times may be missing)."""
    p = m["turn"]
    t = p["t_end"] or p["t_start"]
    s = w.steps[m["step"]]
    return replay.outcome(case, w.steps[m["step"] + 1:], s.after, None if t is None else t + seconds)


def report_checks(sid: str, cue: str) -> dict[str, str]:
    """The Interview Report's check statuses for this cue, when it was graded."""
    f = config.DATA / "sessions" / sid / "out" / "report.json"
    if not f.is_file():
        return {}
    try:
        r = json.loads(f.read_text())
    except ValueError:
        return {}
    return {k["id"]: k["status"] for c in r.get("criteria", []) for k in c.get("checks", []) if k.get("unit") == cue}


def _offer(db, s: Session) -> tuple[dict, list[dict], replay.Walk, list[dict], str | None]:
    case = cases.load(s.case_id)
    turns = turns_of(db, s.id)
    w = replay.walk(case, turns, difficulty=s.difficulty)
    why = ("off" if not config.DRILLS else "drill" if db.get(Drill, s.id) is not None
           else "note" if s.status not in AFTER_NOTE else "replay" if replay.problems(case, w, s.state or None) else None)
    return case, turns, w, moments(case, w), why


def _started(d_sessions: list[Session]) -> int:
    return sum(x.status != "created" for x in d_sessions)


def check_start(db, d: Drill) -> None:
    """At connect: waiting Drills do not count toward the limit, so it is checked again when one starts."""
    others = [db.get(Session, x.id) for x in db.scalars(select(Drill).where(Drill.parent_id == d.parent_id)).all()]
    if _started(others) >= config.DRILL_LIMIT:
        raise Refused(409, f"all {config.DRILL_LIMIT} Drills of this Interview are used")


REASON = {
    "off": "Drills are not switched on here.",
    "drill": "This is already a Drill.",
    "note": "Drills open once your note is submitted.",
    "replay": "This Interview's turns could not be replayed exactly, so a Drill would not start from the same point.",
}


def listing(db, s: Session) -> dict:
    """GET /api/sessions/{sid}/moments"""
    case, turns, w, ms, why = _offer(db, s)
    drills = db.scalars(select(Drill).where(Drill.parent_id == s.id)).all()
    sessions = {d.id: db.get(Session, d.id) for d in drills}
    for d in drills:  # a closed tab leaves a Drill in the interview: finish it once its time is long over
        x = sessions[d.id]
        if x.status == "interview" and x.interview_started_at and \
                (now() - _aware(x.interview_started_at)).total_seconds() > d.resume.get("max_seconds", 120) + STALE:
            x.status, x.interview_ended_at = "done", now()
            db.commit()
            finish(d.id, wait=0, checks=False)  # no judge calls inside a GET
            db.refresh(x)
    seconds = config.DRILL_SECONDS
    out = []
    for m in sorted(ms, key=lambda m: (m["cue"].get("type") != "risk", m["turn"]["id"])):
        p = m["turn"]
        tries = [{"id": d.id, "status": sessions[d.id].status, "created_at": sessions[d.id].created_at,
                  "result": (sessions[d.id].result or {}).get("drill")}
                 for d in sorted(drills, key=lambda d: sessions[d.id].created_at) if d.turn_id == p["id"]
                 and sessions[d.id].status != "created"]
        out.append({"turn_id": p["id"], "cue": m["cue"]["id"], "kind": KIND.get(m["cue"].get("type"), "Cue"),
                    "line": p["text"], "at_s": None if p["t_start"] is None or s.begin_received is None
                    else round(p["t_start"] - s.begin_received, 1),
                    "before": interview_after(case, w, m, seconds), "checks": report_checks(s.id, m["cue"]["id"]),
                    "drills": tries})
    return {"enabled": why is None, "why": why, "reason": REASON.get(why), "limit": config.DRILL_LIMIT,
            "used": _started(list(sessions.values())), "seconds": seconds, "moments": out}


def _aware(t):
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)  # sqlite drops the zone


def create(db, s: Session, turn_id: int) -> Session:
    """POST /api/sessions/{sid}/drills: a new Drill Session at that Moment (or the one not yet started there)."""
    case, turns, w, ms, why = _offer(db, s)
    if why:
        raise Refused(409, REASON[why])
    m = next((m for m in ms if m["turn"]["id"] == turn_id), None)
    if m is None:
        raise Refused(422, "that turn is not a Moment of this Interview")
    drills = db.scalars(select(Drill).where(Drill.parent_id == s.id)).all()
    sessions = [db.get(Session, d.id) for d in drills]
    waiting = next((x for d, x in zip(drills, sessions) if d.turn_id == turn_id and x.status == "created"), None)
    if waiting is not None:
        return waiting
    if _started(sessions) >= config.DRILL_LIMIT:
        raise Refused(409, f"all {config.DRILL_LIMIT} Drills of this Interview are used")
    x = Session(id=secrets.token_hex(12), case_id=s.case_id, difficulty=s.difficulty)
    db.add(x)
    db.flush()
    db.add(Drill(id=x.id, parent_id=s.id, turn_id=turn_id, cue=m["cue"]["id"],
                 resume=start_data(case, turns, w, m, config.DRILL_SECONDS)))
    db.commit()
    return x


def info(d: Drill, case: dict) -> dict:
    """The Drill part of a Session's detail: what the page shows before Start."""
    c = next((c for c in case.get("cues", []) if c["id"] == d.cue), {})
    return {"parent_id": d.parent_id, "turn_id": d.turn_id, "cue": d.cue, "kind": KIND.get(c.get("type"), "Cue"),
            "line": d.resume["opening"], "context": d.resume["history"][-6:],  # the last three exchanges
            "max_seconds": d.resume["max_seconds"]}


# ---------------------------------------------------------------- the result of a Drill


def finish(did: str, wait: float = 5.0, llm: Callable | None = None, checks: bool = True) -> None:
    """After end-drill: wait briefly for the agent's last posts, write what the patient did, then run the cue checks."""
    with store.SessionLocal() as db:
        s, d = db.get(Session, did), db.get(Drill, did)
        case = cases.load(s.case_id)
        deadline = time.time() + wait
        while True:
            turns = turns_of(db, did)
            w = replay.walk(case, turns, start=d.resume["state"], lead_guidance=(d.resume["cue"], d.resume["revealed"]))
            if (s.state and s.state == w.state) or time.time() >= deadline:
                break
            time.sleep(0.5)
            db.expire_all()
            s = db.get(Session, did)
        res = patient_side(db, case, d, s, turns, w)
        s.result = {"drill": res}
        db.commit()
        if res["checks"]["status"] != "running":
            return
        if not checks:
            s.result = {"drill": {**res, "checks": {**res["checks"], "status": "off"}}}
            db.commit()
            return
        try:
            res = {**res, "checks": cue_checks(db, case, d, turns, llm)}
        except Exception as e:  # practice feedback: a failed check run must not break the page
            log.exception("drill checks failed")
            res = {**res, "checks": {**res["checks"], "status": "failed", "error": str(e)[:300]}}
        s.result = {"drill": res}
        db.commit()


def patient_side(db, case: dict, d: Drill, s: Session, turns: list[dict], w: replay.Walk) -> dict:
    probs = replay.problems(case, w, s.state or None)
    if not w.lead:
        probs.append("the patient did not say the line again")
    elif not verify.quote_matches(d.resume["opening"], w.lead[0]["text"] or "", 0.9):
        probs.append("the patient's first line was not the Moment's line")
    parent = db.get(Session, d.parent_id)
    pcase, pturns = case, turns_of(db, parent.id)
    pw = replay.walk(pcase, pturns, difficulty=parent.difficulty)
    m = next((m for m in moments(pcase, pw) if m["turn"]["id"] == d.turn_id), None)
    seconds = d.resume.get("max_seconds", config.DRILL_SECONDS)
    ok = not probs
    crit = CRITERION.get(next((c.get("type", "emotional") for c in case.get("cues", []) if c["id"] == d.cue), ""))
    students = sum(t["speaker"] == "student" for t in turns)
    status = "off" if not config.DRILL_CHECKS or crit is None else "none" if not students else "running"
    return {"ok": ok, "problems": probs,
            "turns": [{"speaker": t["speaker"], "text": t["text"], "interrupted": bool(t["interrupted"])} for t in turns],
            "before": interview_after(pcase, pw, m, seconds) if m else None,
            "after": replay.outcome(case, w.steps, d.resume["state"]) if ok else None,
            "checks": {"status": status, "criterion": crit, "items": []}}


def _times(turns: list[dict]) -> list[tuple[float, float]]:
    """Start and end of each turn on the agent's clock, filling the student times the agent did not get."""
    out, last = [], None
    for i, t in enumerate(turns):
        a, b = t["t_start"], t["t_end"]
        if a is None and b is None:
            nxt = next((x["t_start"] for x in turns[i + 1:] if x["t_start"] is not None), None)
            b = (nxt - 0.5) if nxt is not None else (last or 0) + 3
        if a is None:
            a = min(b, b - 3 if last is None else max(last + 0.1, b - 3))
        if b is None:
            b = a + 2
        out.append((a, max(a, b)))
        last = max(a, b)
    return out


def timeline(case: dict, d: Drill, lead_in: dict | None, turns: list[dict]) -> dict:
    """The judge's input: the student turn that led to the line (it counts, as in the Report), then the Drill. Only the
    Moment's own cue is tagged, so only it is checked."""
    times = _times(turns)
    utts = []
    if lead_in is not None and times:
        utts.append({"speaker": "student", "text": lead_in["text"], "t_start": times[0][0] - 4, "t_end": times[0][0] - 1,
                     "cues": [], "interrupted": False})
    for i, (t, (a, b)) in enumerate(zip(turns, times)):
        utts.append({"speaker": t["speaker"], "text": t["text"], "t_start": a, "t_end": b,
                     "cues": [d.cue] if i == 0 and t["speaker"] == "patient" else [], "interrupted": bool(t["interrupted"])})
    t0 = utts[0]["t_start"] if utts else 0
    for k, u in enumerate(utts, 1):
        u.update(id=f"U{k:03d}", t_start=round(u["t_start"] - t0, 2), t_end=round(u["t_end"] - t0, 2))
    return {"utterances": utts, "events": [], "windows": [], "measures": {}, "quality": ["no_recording"]}


def render(tl: dict) -> str:
    clock = lambda t: f"{int(t // 60):02d}:{t % 60:04.1f}"  # noqa: E731
    lines = ["## Transcript", "A short practice exchange, transcript only. U = utterance id. Times are mm:ss.s from its start. "
             "Cue tags mark the case's planted cues."]
    for u in tl["utterances"]:
        tag = f" [cue {', '.join(u['cues'])}]" if u["cues"] else ""
        cut = " [cut off]" if u["interrupted"] else ""
        lines.append(f"{u['id']} [{clock(u['t_start'])}–{clock(u['t_end'])}] {u['speaker'].upper()}{tag}{cut}: {u['text']}")
    lines += ["", "## Behaviour events", "None: this exchange has no recording, so only what was said can be judged."]
    return "\n".join(lines)


def _bedrock_llm(system: list, prompt: str, feedback: str | None) -> dict:
    from .record import _bedrock

    return judge._call(_bedrock(), judge.MODELS["sonnet"], system, prompt, feedback)[0]


def _run(llm: Callable, system: list, crit: dict, units: list, tl: dict) -> dict:
    """One judge run with the code checks and one retry, as judge.run_criterion does."""
    prompt = judge.criterion_prompt(crit, units)
    raw = llm(system, prompt, None)
    checked, problems = verify.check(raw, crit, units, tl)
    if problems:
        fb = "Some of your answer failed verification. Fix these and return the complete answer again:\n- " + "\n- ".join(problems[:20])
        checked, problems = verify.check(llm(system, prompt, fb), crit, units, tl)
    return {"results": checked, "problems": problems, "usage": {}}


def _plain(note: str) -> str:
    """The judge's note for the page: no utterance ids (the page shows none), no claims about feelings (ADR-0002)."""
    if verify.emotion_claims(note):
        return ""
    note = re.sub(r"\s*\((?:U\d{3}(?:[–,-]\s*U?\d{3})*\s*)\)", "", note)
    note = re.sub(r"(^|[.!?]\s+)U\d{3}\b", lambda m: m.group(1) + "That line", note)
    return re.sub(r"\s{2,}", " ", re.sub(r"\bU\d{3}\b", "that line", note)).strip()


def cue_checks(db, case: dict, d: Drill, turns: list[dict], llm: Callable | None = None) -> dict:
    """The Report's checks for this cue (R1 or E1) on the Drill's transcript: statuses, votes and the student's quoted
    words. No level and no grade (ADR-0001, ADR-0005)."""
    llm = llm or _bedrock_llm
    c = next(c for c in case["cues"] if c["id"] == d.cue)
    crit = next(x for x in score.load_rubric()["criteria"] if x["id"] == CRITERION[c.get("type", "emotional")])
    pturns = turns_of(db, d.parent_id)
    k = next((i for i, t in enumerate(pturns) if t["id"] == d.turn_id), 0)
    lead_in = next((t for t in reversed(pturns[:k]) if t["speaker"] == "student"), None)
    tl = timeline(case, d, lead_in, turns)
    units = [u for u in judge.units_for(crit, case, tl) if u.id == d.cue]
    if not units:
        return {"status": "none", "criterion": crit["id"], "items": []}
    system = [{"text": judge.RULES}, {"text": judge.case_text(case) + "\n\n" + render(tl)}, {"cachePoint": {"type": "default"}}]
    first = _run(llm, system, crit, units, tl)  # warms the prompt cache before the parallel runs
    with ThreadPoolExecutor(RUNS - 1) as pool:
        rest = list(pool.map(lambda _: _run(llm, system, crit, units, tl), range(RUNS - 1)))
    merged = judge.majority(crit, [first, *rest])
    before = report_checks(d.parent_id, d.cue)
    by = {r["check"]: r for r in merged["results"] if r["unit"] == d.cue}
    items = []
    for ind in crit["indicators"]:
        if ind.get("judge") != "llm" or ind["id"] not in by:
            continue
        r = by[ind["id"]]
        items.append({"id": ind["id"], "text": ind["text"], "polarity": ind.get("polarity", 1), "status": r["status"],
                      "votes": r["votes"], "quotes": [e["quote"] for e in r["evidence"] if e["speaker"] == "student"][:3],
                      "note": _plain(r["note"]), "before": before.get(ind["id"])})
    return {"status": "done", "criterion": crit["id"], "items": items}
