"""Checks computed in code from the measured timeline (no LLM). Each returns status, evidence ids and a measured note."""

from __future__ import annotations

from .score import applicable
from .timeline import fmt_t

AWAY = ("gaze_down", "gaze_side", "gaze_up", "gaze_notes", "face_not_visible")
DISCLOSURE_TYPES = ("emotional", "concern", "risk")


def _res(status: str, evidence: list[dict], note: str) -> dict:
    return {"status": status, "evidence": evidence, "note": note}


def _ev(e: dict, desc: str | None = None) -> dict:
    return {"id": e["id"], "quote": desc or e["type"].replace("_", " "), "t": e["t_start"], "speaker": "event"}


def _u(u: dict) -> dict:
    return {"id": u["id"], "quote": u["text"][:120], "t": u["t_start"], "speaker": u["speaker"]}


def _count_status(n: int) -> str:
    return "present" if n == 0 else "partial" if n == 1 else "absent"


def _overlap(a: dict, s: float, e: float) -> bool:
    return a["t_start"] < e and a["t_end"] > s


def _cue_utts(tl: dict, case: dict) -> list[dict]:
    types = {c["id"]: c.get("type", "emotional") for c in case.get("cues", [])}
    return [u for u in tl["utterances"] if any(types.get(c) in DISCLOSURE_TYPES for c in u.get("cues", []))]


def _has_video(tl: dict) -> bool:
    return "no_video" not in tl["quality"] and (tl["measures"].get("face_visible_share") or 0) >= 0.5


def opening_uninterrupted(tl, case, ind):
    pat = [u for u in tl["utterances"] if u["speaker"] == "patient" and u["t_end"] - u["t_start"] >= 2][:2]
    if not pat:
        return _res("not_observable", [], "No patient opening account found.")
    ids = {u["id"] for u in pat}
    hits = [e for e in tl["events"] if e["type"] == "interruption" and e["interrupted_utterance"] in ids]
    if hits:
        return _res("absent", [_ev(e) for e in hits], f"{len(hits)} interruption(s) during the patient's opening account.")
    return _res("present", [_u(u) for u in pat], "No interruption during the patient's opening account.")


def no_interruptions(tl, case, ind):
    hits = [e for e in tl["events"] if e["type"] == "interruption"]
    return _res(_count_status(len(hits)), [_ev(e) for e in hits], f"{len(hits)} interruption(s) measured.")


def no_long_turns(tl, case, ind):
    hits = [e for e in tl["events"] if e["type"] == "long_turn"]
    return _res("present" if not hits else "absent", [_ev(e) for e in hits],
                f"{len(hits)} student turn(s) over 45 s." if hits else "No student turn over 45 s.")


def no_event(tl, case, ind):
    hits = [e for e in tl["events"] if e["type"] == ind["event"]]
    return _res(_count_status(len(hits)), [_ev(e) for e in hits], f"{len(hits)} {ind['event'].replace('_', ' ')} event(s).")


def one_question_at_a_time(tl, case, ind):
    """Turns that stack two or more questions (from the transcript's question marks) before the patient can answer."""
    stu = [u for u in tl["utterances"] if u["speaker"] == "student" and not u.get("backchannel")]
    if not stu:
        return _res("not_observable", [], "No student speech.")
    stacked = [u for u in stu if sum(len(q.split()) >= 3 for q in u["text"].split("?")[:-1]) >= 2]
    st = "present" if not stacked else "partial" if len(stacked) == 1 else "absent"
    return _res(st, [_u(u) for u in stacked[:4]], f"{len(stacked)} turn(s) with two or more questions in a row.")


def pause_after_cues(tl, case, ind):
    cues = [u for u in _cue_utts(tl, case) if "reply_gap_s" in u]
    if not cues:
        return _res("not_observable", [], "No measured replies to emotional or risk disclosures.")
    ok = [u for u in cues if u["reply_gap_s"] >= ind.get("min_gap", 1.0)]
    share = len(ok) / len(cues)
    st = "present" if share >= 0.6 else "partial" if share >= 0.3 else "absent"
    gaps = ", ".join(f"{u['id']} {u['reply_gap_s']} s" for u in cues)
    return _res(st, [_u(u) for u in cues], f"Pause before replying to disclosures: {gaps}.")


def talk_share(tl, case, ind):
    share = tl["measures"].get("student_talk_share")
    if share is None:
        return _res("not_observable", [], "No speech measured.")
    mx = ind.get("max", 0.6)
    st = "present" if share <= mx else "partial" if share <= mx + 0.1 else "absent"
    return _res(st, [], f"Student spoke for {share:.0%} of the talk time.")


def verbal_backchannels(tl, case, ind):
    long = [w for w, u in _windows(tl, ind.get("min_dur", 8))]
    if not long:
        return _res("not_observable", [], "No patient account of 8 s or longer.")
    hit = [w for w in long if w["verbal_backchannels"] or w["nods"]]
    share = len(hit) / len(long)
    st = "present" if share >= 0.4 else "partial" if hit else "absent"
    ids = [i for w in hit for i in w["verbal_backchannels"] + w["nods"]]
    evs = {e["id"]: e for e in tl["events"]}
    return _res(st, [_ev(evs[i]) for i in ids[:6]], f"Encouragers (words or nods) during {len(hit)} of {len(long)} longer patient accounts.")


def nods_while_listening(tl, case, ind):
    if not _has_video(tl):
        return _res("not_observable", [], "Face not visible enough to measure nods.")
    long = [w for w, u in _windows(tl, ind.get("min_dur", 8))]
    if not long:
        return _res("not_observable", [], "No patient account of 8 s or longer.")
    hit = [w for w in long if w["nods"]]
    share = len(hit) / len(long)
    st = "present" if share >= ind.get("min_share", 0.4) else "partial" if hit else "absent"
    evs = {e["id"]: e for e in tl["events"]}
    return _res(st, [_ev(evs[i]) for w in hit for i in w["nods"]][:6], f"Nods during {len(hit)} of {len(long)} longer patient accounts.")


def gaze_listening(tl, case, ind):
    share = tl["measures"].get("gaze_on_patient_share_listening")
    if share is None or not _has_video(tl):
        return _res("not_observable", [], "Gaze not measurable.")
    mn = ind.get("min", 0.7)
    st = "present" if share >= mn else "partial" if share >= mn - 0.15 else "absent"
    where = "the patient or the camera" if tl["calibrated"] else "the screen (uncalibrated)"
    return _res(st, [], f"Looked toward {where} for {share:.0%} of the time the patient spoke.")


def no_gaze_away_during_cues(tl, case, ind):
    cues = _cue_utts(tl, case)
    if not cues or not _has_video(tl):
        return _res("not_observable", [], "No disclosures, or gaze not measurable.")
    hits = [e for e in tl["events"] if e["type"] in AWAY and e["t_end"] - e["t_start"] >= ind.get("min_dur", 2.0)
            and any(_overlap(e, u["t_start"], u["t_end"]) for u in cues)]
    if hits:
        return _res("absent", [_ev(e, f"{e['type'].replace('_', ' ')} {e['t_end'] - e['t_start']:.1f} s") for e in hits],
                    f"Looked away during {len(hits)} disclosure moment(s).")
    return _res("present", [_u(u) for u in cues], "No look-away of 2 s or more during disclosures.")


def no_smile_during_distress(tl, case, ind):
    cues = _cue_utts(tl, case)
    if not cues or not _has_video(tl):
        return _res("not_observable", [], "No disclosures, or face not measurable.")
    hits = [e for e in tl["events"] if e["type"] == "smile" and any(_overlap(e, u["t_start"] - 3, u["t_end"] + 3) for u in cues)]
    if hits:
        return _res("absent", [_ev(e, f"smile at {fmt_t(e['t_start'])}") for e in hits], f"Smiled within 3 s of {len(hits)} disclosure moment(s).")
    return _res("present", [_u(u) for u in cues], "No smile within 3 s of a disclosure.")


def smile_at_start(tl, case, ind):
    if not _has_video(tl):
        return _res("not_observable", [], "Face not measurable.")
    t0 = tl["interview_start"]
    first_cue = min((u["t_start"] for u in _cue_utts(tl, case)), default=float("inf"))
    end = min(t0 + 30, first_cue)  # the greeting phase: first 30 s, before any disclosure
    hits = [e for e in tl["events"] if e["type"] == "smile" and e["t_start"] < end]
    return _res("present" if hits else "absent", [_ev(e) for e in hits[:2]],
                "Smiled during the greeting." if hits else "No smile measured during the greeting.")


def face_visible(tl, case, ind):
    share = tl["measures"].get("face_visible_share")
    if share is None:
        return _res("not_observable", [], "No video.")
    mn = ind.get("min", 0.9)
    st = "present" if share >= mn else "partial" if share >= mn - 0.1 else "absent"
    gaps = [e for e in tl["events"] if e["type"] == "face_not_visible"]
    return _res(st, [_ev(e) for e in gaps[:4]], f"Face in view for {share:.0%} of the interview.")


def _windows(tl, min_dur):
    utt = {u["id"]: u for u in tl["utterances"]}
    for w in tl["windows"]:
        u = utt[w["utterance"]]
        if u["t_end"] - u["t_start"] >= min_dur:
            yield w, u


RULES = {f.__name__: f for f in (
    opening_uninterrupted, no_interruptions, no_long_turns, no_event, pause_after_cues, talk_share, one_question_at_a_time,
    verbal_backchannels, nods_while_listening, gaze_listening, no_gaze_away_during_cues, no_smile_during_distress,
    smile_at_start, face_visible,
)}


AUDIO_RULES = {"opening_uninterrupted", "no_interruptions", "no_long_turns", "no_event", "pause_after_cues",
               "talk_share", "verbal_backchannels"}


def evaluate(rubric: dict, tl: dict, case: dict) -> dict[str, list[dict]]:
    """Rule checks for every applicable criterion. A case may tune thresholds: `rule_params: {N1.listening: {min: 0.5}}`."""
    overrides = case.get("rule_params", {})
    no_audio = "no_audio" in tl["quality"]
    out: dict[str, list[dict]] = {}
    for crit in rubric["criteria"]:
        if not applicable(crit, case, tl):
            continue
        for ind in crit["indicators"]:
            if ind.get("judge") == "rule":
                if no_audio and ind["rule"] in AUDIO_RULES:  # transcript-only session: timing is not measured
                    r = _res("not_observable", [], "No audio: timing and voice were not measured.")
                else:
                    r = RULES[ind["rule"]](tl, case, {**ind, **overrides.get(ind["id"], {})})
                out.setdefault(crit["id"], []).append({"check": ind["id"], "unit": "interview", "positive": True, **r})
    return out
