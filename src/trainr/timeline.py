"""Timeline: numbered utterances (U###), behaviour events (E###) and measures, all on the student's clock."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from . import video
from .session import Session

BACKCHANNEL = {"mm", "mhm", "mm-hmm", "mmhmm", "uh-huh", "yeah", "yes", "okay", "ok", "right", "sure", "aha", "hmm", "i", "see"}
FILLERS = {"um", "uh", "er", "erm", "uhm"}
CUT_IN = 1.0  # s: the patient starting within this of the student's last word, and the student going on within this


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+(?:[-'][a-z]+)*", text.lower())


def syllables(word: str) -> int:
    """Rough English syllable count (vowel groups, silent final e)."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def fmt_t(t: float) -> str:
    m, s = divmod(max(0.0, t), 60)
    return f"{int(m):02d}:{s:04.1f}"


def student_utterances(words: list[dict], patient: list[dict], gap: float = 0.8) -> list[dict]:
    """Group ASR words into utterances; split on pauses > `gap` s or when the patient starts speaking."""
    starts = sorted(p["t_start"] for p in patient)
    groups: list[list[dict]] = []
    for w in words:
        if groups:
            prev = groups[-1][-1]
            if w["start"] - prev["end"] > gap or any(prev["end"] <= s < w["start"] for s in starts):
                groups.append([])
        else:
            groups.append([])
        groups[-1].append(w)
    out = []
    for g in groups:
        text = " ".join(x["w"] for x in g)
        toks = _tokens(text)
        dur = g[-1]["end"] - g[0]["start"]
        gaps = [b["start"] - a["end"] for a, b in zip(g, g[1:])]
        syl = sum(syllables(x["w"]) for x in g)
        out.append({
            "speaker": "student", "t_start": g[0]["start"], "t_end": g[-1]["end"], "text": text,
            "backchannel": len(toks) <= 3 and dur <= 1.5 and all(t in BACKCHANNEL for t in toks),
            "wpm": round(len(g) / dur * 60) if dur >= 2 and len(g) >= 6 else None,
            # syllables/s normalises for word length (technical terms are long words); short utterances are too noisy
            "syl_rate": round(syl / dur, 2) if dur >= 2.5 and syl >= 12 else None,
            "pauses": sum(1 for x in gaps if x >= 0.5),
            "fillers": sum(1 for t in toks if t in FILLERS),
            "asr_conf": round(float(np.mean([x["conf"] for x in g])), 2),
        })
    return out


def build(s: Session, words: list[dict], wav: Path | None, tr: video.Track | None, text_only: bool = False) -> dict:
    from .audio import voice_measures

    t0 = s.interview_start
    stu = [u for u in student_utterances(words, s.patient) if u["t_end"] > t0]
    voice = voice_measures(wav, [(u["t_start"], u["t_end"]) for u in stu]) if wav and stu else []
    for u, v in zip(stu, voice_for(stu, voice)):
        u.update(v)
    pat = [{"speaker": "patient", "log_id": p["id"], "t_start": p["t_start"], "t_end": p["t_end"],
            "text": p.get("played_text") or p["text"], "interrupted": bool(p.get("interrupted")),
            "cues": p.get("cues") or ([p["cue"]] if p.get("cue") else [])} for p in s.patient if p["t_end"] > t0]
    utts = sorted(stu + pat, key=lambda u: (u["t_start"], u["speaker"] != "patient"))
    for i, u in enumerate(utts, 1):
        u["id"] = f"U{i:03d}"

    ev: list[dict] = [] if text_only else _conversation_events(utts)  # transcript-only: no measured timing
    cal, region = None, None
    if tr is not None:
        cal = video.calibrate(tr, s.layout.get("calibration", []))
        region = video.gaze_regions(tr, cal)
        ev += [e for e in video.events(tr, cal) if e["t_end"] > t0]
    ev.sort(key=lambda e: (e["t_start"], e["type"]))
    for i, e in enumerate(ev, 1):
        e["id"] = f"E{i:03d}"

    windows = _listening_windows(utts, ev, tr, region)
    return {"session": s.id, "interview_start": t0, "utterances": utts, "events": ev, "windows": windows,
            "measures": _measures(utts, ev, tr, region, t0, cal is not None), "calibrated": cal is not None,
            "quality": _quality(s, utts, tr, cal is not None)}


def voice_for(stu: list[dict], voice: list[dict]) -> list[dict]:
    """Relative loudness (dB vs the student's median) alongside pitch measures."""
    db = [v.get("intensity_db") for v in voice]
    med = float(np.median([d for d in db if d is not None])) if any(d is not None for d in db) else None
    out = []
    for v in voice:
        rel = None if med is None or v.get("intensity_db") is None else round(v["intensity_db"] - med, 1)
        out.append({"f0_median_st": v.get("f0_median_st"), "f0_range_st": v.get("f0_range_st"), "loudness_rel_db": rel})
    return out + [{}] * (len(stu) - len(out))


def _cut_in(stu: list[dict], p: dict, u: dict) -> bool:
    """The patient began in the student's pause and the student carried on at once: the patient interrupted, not they."""
    before = [q["t_end"] for q in stu if not q["backchannel"] and q["t_end"] <= p["t_start"]]
    return bool(before) and p["t_start"] - max(before) < CUT_IN and u["t_start"] - p["t_start"] < CUT_IN


def _conversation_events(utts: list[dict]) -> list[dict]:
    ev: list[dict] = []
    stu = [u for u in utts if u["speaker"] == "student"]
    pat = [u for u in utts if u["speaker"] == "patient"]
    for u in stu:
        if u["backchannel"]:
            ev.append({"type": "verbal_backchannel", "t_start": u["t_start"], "t_end": u["t_end"], "utterance": u["id"], "source": "audio"})
            continue
        for p in pat:
            if p["t_start"] + 0.3 < u["t_start"] < p["t_end"] - 0.2 and not _cut_in(stu, p, u):
                ev.append({"type": "interruption", "t_start": u["t_start"], "t_end": min(p["t_end"], u["t_end"]),
                           "utterance": u["id"], "interrupted_utterance": p["id"],
                           "overlap_s": round(min(p["t_end"], u["t_end"]) - u["t_start"], 1),
                           "patient_stopped": p["interrupted"], "source": "audio"})
    for p in pat:
        nxt = next((u for u in utts if u["t_start"] >= p["t_end"] - 0.2 and u is not p), None)
        if nxt and nxt["speaker"] == "student" and not nxt["backchannel"]:
            gap = nxt["t_start"] - p["t_end"]
            p["reply_gap_s"] = round(gap, 1)
            if gap >= 2.0:
                ev.append({"type": "pause_before_reply", "t_start": p["t_end"], "t_end": nxt["t_start"], "after": p["id"],
                           "reply": nxt["id"], "gap_s": round(gap, 1), "source": "audio"})
    rates = [u["syl_rate"] for u in stu if u.get("syl_rate")]
    med = float(np.median(rates)) if rates else None
    for u in stu:
        if u.get("syl_rate") and med and u["syl_rate"] >= max(5.5, 1.2 * med):
            ev.append({"type": "fast_speech", "t_start": u["t_start"], "t_end": u["t_end"], "utterance": u["id"],
                       "syl_per_s": u["syl_rate"], "student_median": round(med, 2), "source": "audio"})
        rel = u.get("loudness_rel_db")
        if rel is not None and u["t_end"] - u["t_start"] >= 1.5:
            if rel >= 6:
                ev.append({"type": "louder_voice", "t_start": u["t_start"], "t_end": u["t_end"], "utterance": u["id"], "db_vs_median": rel, "source": "audio"})
            elif rel <= -8:
                ev.append({"type": "quieter_voice", "t_start": u["t_start"], "t_end": u["t_end"], "utterance": u["id"], "db_vs_median": rel, "source": "audio"})
    # long student turns: consecutive student speech with no patient utterance in between
    turn: list[dict] = []
    for u in utts + [{"speaker": "patient"}]:
        if u["speaker"] == "student" and not u.get("backchannel"):
            turn.append(u)
            continue
        if u["speaker"] == "patient" and turn:
            if turn[-1]["t_end"] - turn[0]["t_start"] >= 45:
                ev.append({"type": "long_turn", "t_start": turn[0]["t_start"], "t_end": turn[-1]["t_end"],
                           "utterances": [x["id"] for x in turn], "duration_s": round(turn[-1]["t_end"] - turn[0]["t_start"]), "source": "audio"})
            turn = []
    return ev


def _listening_windows(utts, ev, tr, region) -> list[dict]:
    out = []
    for p in (u for u in utts if u["speaker"] == "patient" and u["t_end"] - u["t_start"] >= 2):
        s, e = p["t_start"], p["t_end"]
        inside = [x for x in ev if x["t_start"] < e and x["t_end"] > s]
        w = {"utterance": p["id"],
             "nods": [x["id"] for x in inside if x["type"] == "nod"],
             "smiles": [x["id"] for x in inside if x["type"] == "smile"],
             "brow_lowered": [x["id"] for x in inside if x["type"] == "brow_lowered"],
             "verbal_backchannels": [x["id"] for x in inside if x["type"] == "verbal_backchannel"],
             "gaze_away": [x["id"] for x in inside if x["type"] in ("gaze_down", "gaze_side", "gaze_up", "gaze_notes", "face_not_visible")]}
        if tr is not None:
            w["gaze_share"] = video.gaze_share(tr, region, s, e)
        out.append(w)
    return out


ON_PATIENT = ("patient", "camera", "screen")


def _measures(utts, ev, tr, region, t0, calibrated) -> dict:
    stu = [u for u in utts if u["speaker"] == "student"]
    pat = [u for u in utts if u["speaker"] == "patient"]
    st = sum(u["t_end"] - u["t_start"] for u in stu)
    pt = sum(u["t_end"] - u["t_start"] for u in pat)
    wpms = [u["wpm"] for u in stu if u.get("wpm")]
    gaps = [p["reply_gap_s"] for p in pat if "reply_gap_s" in p]
    count = lambda k: sum(1 for e in ev if e["type"] == k)
    m = {
        "duration_s": round(max((u["t_end"] for u in utts), default=t0) - t0),
        "student_talk_share": round(st / (st + pt), 2) if st + pt else None,
        "student_median_wpm": round(float(np.median(wpms))) if wpms else None,
        "median_reply_gap_s": round(float(np.median(gaps)), 1) if gaps else None,
        "interruptions": count("interruption"), "verbal_backchannels": count("verbal_backchannel"),
        "nods": count("nod"), "smiles": count("smile"), "fillers": sum(u.get("fillers", 0) for u in stu),
    }
    if tr is not None:
        ok = tr.t >= t0
        listening = np.zeros(len(tr.t), bool)
        for p in pat:
            listening |= (tr.t >= p["t_start"]) & (tr.t < p["t_end"])
        on = np.isin(region.astype(str), ON_PATIENT)
        m["face_visible_share"] = round(float(tr.found[ok].mean()), 2) if ok.any() else None
        m["gaze_on_patient_share_listening"] = round(float(on[ok & listening].mean()), 2) if (ok & listening).any() else None
        m["gaze_on_patient_share_overall"] = round(float(on[ok].mean()), 2) if ok.any() else None
        m["gaze_calibrated"] = calibrated
    return m


def _quality(s: Session, utts, tr, calibrated) -> list[str]:
    q = []
    stu = [u for u in utts if u["speaker"] == "student"]
    conf = [u["asr_conf"] for u in stu]
    if conf and float(np.mean(conf)) < 0.8:
        q.append("low_asr_confidence")
    if not stu:
        q.append("no_student_speech")
    if tr is None:
        q.append("no_video")
    else:
        ok = tr.t >= s.interview_start
        if ok.any() and tr.found[ok].mean() < 0.8:
            q.append("face_often_not_visible")
        if not calibrated:
            q.append("gaze_uncalibrated")
    ap = s.manifest.get("audio_processing", {})
    if any(ap.get(k) for k in ("echoCancellation", "noiseSuppression", "autoGainControl")):
        q.append("browser_audio_processing_on")
    return q


# ---------------------------------------------------------------- text for the judge


def render(tl: dict, case: dict) -> str:
    lines = ["## Transcript", "U = utterance id. Times are mm:ss.s from the start of the recording. Cue tags mark the scenario's planted cues."]
    for u in tl["utterances"]:
        tag = f" [cue {', '.join(u['cues'])}]" if u.get("cues") else ""
        extra = " [cut off]" if u.get("interrupted") else ""
        who = "PATIENT" if u["speaker"] == "patient" else "STUDENT"
        lines.append(f"{u['id']} [{fmt_t(u['t_start'])}–{fmt_t(u['t_end'])}] {who}{tag}{extra}: {u['text']}")
    lines += ["", "## Behaviour events", "E = event id, measured by software from the student's audio and video. Describes behaviour only."]
    for e in tl["events"]:
        lines.append(f"{e['id']} [{fmt_t(e['t_start'])}–{fmt_t(e['t_end'])}] {describe(e)}")
    lines += ["", "## While the patient was speaking", "Per patient utterance ≥ 2 s: gaze share by region, and event ids."]
    for w in tl["windows"]:
        g = ", ".join(f"{k} {v:.0%}" for k, v in sorted(w.get("gaze_share", {}).items(), key=lambda kv: -kv[1]))
        parts = [f"gaze: {g}" if g else "gaze: n/a"]
        for k in ("nods", "smiles", "brow_lowered", "verbal_backchannels", "gaze_away"):
            if w[k]:
                parts.append(f"{k.replace('_', ' ')}: {', '.join(w[k])}")
        lines.append(f"{w['utterance']}: " + "; ".join(parts))
    lines += ["", "## Measures", ", ".join(f"{k} = {v}" for k, v in tl["measures"].items() if v is not None)]
    if tl["quality"]:
        lines.append("Quality flags: " + ", ".join(tl["quality"]))
    return "\n".join(lines)


def describe(e: dict) -> str:
    k = e["type"]
    if k == "interruption":
        return f"interruption: student {e['utterance']} began while patient {e['interrupted_utterance']} was speaking (overlap {e['overlap_s']} s{', patient stopped' if e.get('patient_stopped') else ''})"
    if k == "pause_before_reply":
        return f"pause of {e['gap_s']} s after patient {e['after']} before student reply {e['reply']}"
    if k == "fast_speech":
        return f"fast speech in {e['utterance']}: {e['syl_per_s']} syllables/s (student median {e['student_median']})"
    if k in ("louder_voice", "quieter_voice"):
        return f"{k.replace('_', ' ')} in {e['utterance']}: {e['db_vs_median']:+.1f} dB vs the student's median"
    if k == "long_turn":
        return f"long student turn of {e['duration_s']} s without the patient speaking ({e['utterances'][0]}–{e['utterances'][-1]})"
    if k == "verbal_backchannel":
        return f"verbal backchannel {e['utterance']}"
    if k == "smile":
        return f"smile (intensity {e['intensity']})"
    if k in ("nod", "head_shake"):
        return f"{k.replace('_', ' ')} ×{e['count']}"
    return k.replace("_", " ")


def save(tl: dict, path: Path) -> None:
    import json

    path.write_text(json.dumps(tl, indent=1, default=float))
