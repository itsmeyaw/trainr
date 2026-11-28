"""Command line: trainr score | eval | synth | ingest | agreement | rating-sheet | rubric-doc."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

from . import audio, judge, report, rules, score, session, timeline, video


def _fresh(out: Path, src: Path) -> bool:
    return out.exists() and out.stat().st_mtime >= src.stat().st_mtime


def has_video(media: Path) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=index", "-of", "csv=p=0", str(media)],
                       capture_output=True, text=True)
    return bool(r.stdout.strip())


def transcript_words(utts: list[dict]) -> list[dict]:
    """Utterance-level transcript → words with times spread evenly across each utterance."""
    words = []
    for u in utts:
        toks = u["text"].split()
        step = (u["t_end"] - u["t_start"]) / max(1, len(toks))
        words += [{"w": w, "start": u["t_start"] + i * step, "end": u["t_start"] + (i + 1) * step - 0.01, "conf": 1.0}
                  for i, w in enumerate(toks)]
    return words


def measure(path: str | Path, use_video: bool = True) -> tuple[session.Session, dict]:
    """Perception → timeline (cached in <session>/out)."""
    s = session.load(path)
    if s.text_only:
        words = transcript_words(json.loads((s.root / "student_transcript.json").read_text())["utterances"])
        tl = timeline.build(s, words, None, None, text_only=True)
        tl["quality"].append("no_audio")
        tl["measures"] = {}  # timings in a transcript are approximate: do not show them as measurements
        timeline.save(tl, s.out / "timeline.json")
        (s.out / "timeline.txt").write_text(timeline.render(tl, s.case))
        return s, tl
    conv = s.root / "conversation.wav"  # optional stereo: student mic left, patient as played right
    src = conv if conv.exists() else s.media
    wav = s.out / "student.wav"
    if not _fresh(wav, src):
        audio.to_wav(src, wav, channel=0 if conv.exists() else None)
    terms = s.case.get("terms", [])
    if os.environ.get("TRAINR_ASR", "transcribe") == "elevenlabs":
        words = audio.transcribe_elevenlabs(wav, s.out / "transcribe.json", terms)
    else:
        words = audio.transcribe(wav, s.out / "transcribe.json", vocabulary=audio.ensure_vocabulary(terms))
    tr = None
    if use_video and has_video(s.media):
        tp = s.out / "track.npz"
        if _fresh(tp, s.media):
            tr = video.Track.load(tp)
        else:
            tr = video.track(s.media)
            tr.save(tp)
    tl = timeline.build(s, words, wav, tr)
    timeline.save(tl, s.out / "timeline.json")
    (s.out / "timeline.txt").write_text(timeline.render(tl, s.case))
    return s, tl


def judge_key(text: str, case: dict, rubric: dict, model: str, runs: int, criteria: list[str] | None) -> str:
    """Cache key over everything the judge sees: timeline, case file, prompt and the judged parts of the rubric."""
    judged = [{k: c.get(k) for k in ("id", "name", "unit", "cue_types", "applies_if", "anchors")}
              | {"indicators": [i for i in c["indicators"] if i.get("judge") == "llm"]} for c in rubric["criteria"]]
    blob = json.dumps([text, judge.case_text(case), judge.RULES, judged, model, runs, criteria], sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()


def score_session(path: str | Path, model: str = "sonnet", runs: int = 3, use_video: bool = True,
                  rejudge: bool = False, tag: str = "", criteria: list[str] | None = None) -> dict:
    s, tl = measure(path, use_video)
    rubric = score.load_rubric()
    if criteria:
        rubric["criteria"] = [c for c in rubric["criteria"] if c["id"] in criteria]
    text = (s.out / "timeline.txt").read_text()
    key = judge_key(text, s.case, rubric, model, runs, criteria)
    jpath = s.out / f"judge-{model}{tag}.json"
    judged = json.loads(jpath.read_text()) if jpath.exists() and not rejudge else {}
    if judged.pop("_key", None) != key:  # timeline, rubric or prompt changed: judge again
        judged = judge.assess(tl, s.case, rubric, text, model=model, runs=runs)
        jpath.write_text(json.dumps({"_key": key, **judged}, indent=1))
    result = score.score(rubric, judged, rules.evaluate(rubric, tl, s.case), s.case, tl)
    usage = Counter()
    for v in judged.values():
        usage.update(v.get("usage", {}))
    rep = report.build(result, rubric, s, tl, {"model": judge.MODELS.get(model, model), "runs": runs, "usage": dict(usage)})
    rtag = tag if model == "sonnet" else f"-{model}{tag}"  # comparison models never overwrite the main report
    if rtag:  # stability reruns and model comparisons keep their own JSON and leave the main report alone
        (s.out / f"report{rtag}.json").write_text(json.dumps(rep, indent=1))
    else:
        report.write(rep, s.out, s.media)
    return rep


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="trainr", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("score", help="score one session folder")
    p.add_argument("session")
    p.add_argument("--model", default="sonnet", help=f"judge model: {', '.join(judge.MODELS)} or a Bedrock model id")
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--no-video", action="store_true")
    p.add_argument("--rejudge", action="store_true", help="ignore cached judge results")
    e = sub.add_parser("eval", help="score labelled sessions and report accuracy against their labels")
    e.add_argument("sessions", nargs="+")
    e.add_argument("--model", default="sonnet")
    e.add_argument("--runs", type=int, default=3)
    e.add_argument("--reruns", type=int, default=0, help="extra full judge runs per session to measure stability")
    e.add_argument("--jobs", type=int, default=3, help="sessions processed in parallel")
    e.add_argument("--criteria", help="comma-separated criterion ids to judge (default: all)")
    e.add_argument("--out", default="eval-results.json")
    y = sub.add_parser("synth", help="build a synthetic session from a script (TTS voices + stock video)")
    y.add_argument("script")
    y.add_argument("out")
    g = sub.add_parser("ingest", help="convert a recording-kit capture into a session folder")
    g.add_argument("raw")
    g.add_argument("out")
    g.add_argument("--case", required=True, help="case id in scenarios/cases/")
    r = sub.add_parser("agreement", help="agreement of trainr's levels with human raters (QWK, ICC, exact/±1)")
    r.add_argument("ratings", help="CSV: session, criterion, rater, level")
    r.add_argument("sessions", nargs="+")
    s = sub.add_parser("rating-sheet", help="blank rating sheet for human raters")
    s.add_argument("sessions", nargs="+")
    s.add_argument("--raters", default="R1,R2,R3")
    s.add_argument("--out", default="ratings.csv")
    d = sub.add_parser("rubric-doc", help="print the rubric as a rater guide (Markdown)")
    a = ap.parse_args(argv)
    if a.cmd == "score":
        rep = score_session(a.session, a.model, a.runs, not a.no_video, a.rejudge)
        print(f"{rep['session']}: grade {rep['grade']} ({rep['overall']}/5) → {Path(a.session) / 'out' / 'report.html'}")
        for c in rep["criteria"]:
            print(f"  {c['id']:3} {c['level'] or '-':>2}  {c['state']:22} {c['name']}")
    elif a.cmd == "eval":
        from . import evaluate

        summary = evaluate.run(a.sessions, a.model, a.runs, a.reruns, a.jobs, a.criteria.split(",") if a.criteria else None)
        Path(a.out).write_text(json.dumps(summary, indent=1))
        evaluate.print_summary(summary)
    elif a.cmd == "synth":
        from . import synth

        synth.build(Path(a.script), Path(a.out))
        print(f"wrote {a.out}")
    elif a.cmd == "ingest":
        from . import ingest

        ingest.ingest(Path(a.raw), Path(a.out), a.case)
        print(f"wrote {a.out}")
    elif a.cmd == "agreement":
        from . import agreement

        res = agreement.agreement(Path(a.ratings), [Path(p) for p in a.sessions])
        print(json.dumps(res, indent=1))
    elif a.cmd == "rating-sheet":
        from . import agreement

        agreement.rating_sheet([Path(p) for p in a.sessions], a.raters.split(","), score.load_rubric(), Path(a.out))
        print(f"wrote {a.out}")
    elif a.cmd == "rubric-doc":
        print(rubric_doc(score.load_rubric()))
    return 0


def rubric_doc(rubric: dict) -> str:
    lines = [f"# trainr rubric v{rubric['version']} — rater guide", "",
             "Rate what was observable in the recording, 1–5 per criterion (anchors at 1, 3 and 5; 2 and 4 lie between). "
             "Leave blank if the criterion does not apply. Rate behaviour only — not what the student may have felt.", ""]
    for d in rubric["domains"]:
        lines += [f"## {d['name']} ({d['weight']:.0%})", ""]
        for c in (c for c in rubric["criteria"] if c["domain"] == d["id"]):
            scope = f" — per {c['unit']}" if c.get("unit") else ""
            cond = c.get("applies_if") or {}
            when = (f" — only when the patient raises a {'/'.join(cond['cue_types'])} cue" if "cue_types" in cond else "") + \
                   (f" — only in {'/'.join(cond['tags'])} scenarios" if "tags" in cond else "")
            lines += [f"### {c['id']} {c['name']}{scope}{when}", ""]
            lines += [f"- {'Avoid: ' if i.get('polarity', 1) < 0 else ''}{i['text']}" for i in c["indicators"]]
            lines += ["", *(f"**{k}** — {v}  " for k, v in c["anchors"].items()), ""]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
