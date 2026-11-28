"""Robustness check on real speech: PriMock57 mock GP consultations (CC BY 4.0; doctor and patient audio + manual transcripts).

    uv run python scripts/primock.py fetch 6        # download 6 consultations and build session folders
    uv run trainr eval data/sessions/primock-* --reruns 2 --out data/eval-primock.json
    uv run python scripts/primock.py wer            # transcription accuracy of the doctor track vs the manual transcript

The doctor plays the student. There is no video and no planted cue, so this tests transcription, timing, evidence
verification, stability, abstention and wording on real conversations — not score accuracy.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "primock57"
SESS = ROOT / "data" / "sessions"
BASE = "https://media.githubusercontent.com/media/babylonhealth/primock57/main/audio/"
TG = "https://raw.githubusercontent.com/babylonhealth/primock57/main/transcripts/"
IDS = [f"day{d}_consultation{c:02d}" for d, c in ((1, 1), (1, 3), (2, 2), (3, 4), (4, 5), (5, 6), (2, 7), (3, 8))]


def textgrid(text: str) -> list[dict]:
    out = []
    for m in re.finditer(r'xmin = ([\d.]+)\s*\n\s*xmax = ([\d.]+)\s*\n\s*text = "(.*?)"\s*\n', text, re.S):
        t = clean(m.group(3))
        if t:
            out.append({"t_start": float(m.group(1)), "t_end": float(m.group(2)), "text": t})
    return out


def clean(t: str) -> str:
    t = re.sub(r"<UNIN/>", "", t)
    t = re.sub(r"</?UNSURE>", "", t)
    return re.sub(r"\s+", " ", t).strip()


def fetch(n: int) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for cid in IDS[:n]:
        for who in ("doctor", "patient"):
            for url, ext in ((BASE, "wav"), (TG, "TextGrid")):
                p = RAW / f"{cid}_{who}.{ext}"
                if not p.exists():
                    urllib.request.urlretrieve(f"{url}{cid}_{who}.{ext}", p)
        s = SESS / f"primock-{cid.replace('_consultation', '-c')}"
        s.mkdir(parents=True, exist_ok=True)
        shutil.copy(RAW / f"{cid}_doctor.wav", s / "student.wav")
        pat = textgrid((RAW / f"{cid}_patient.TextGrid").read_text())
        (s / "patient_log.json").write_text(json.dumps({"utterances": [{"id": f"P{i:03d}", **u} for i, u in enumerate(pat, 1)]}, indent=1))
        (s / "reference_student.json").write_text(json.dumps(textgrid((RAW / f"{cid}_doctor.TextGrid").read_text()), indent=1))
        shutil.copy(ROOT / "scenarios" / "cases" / "primary_care_mock.yaml", s / "case.yaml")
        (s / "manifest.json").write_text(json.dumps({"session_id": s.name, "scenario": "primary_care_mock", "student_media": "student.wav",
                                                     "recorder": "PriMock57"}, indent=1))
        print("built", s)


FILLERS = {"um", "uh", "er", "erm", "uhm", "hmm", "mm", "mhm"}


def words(text: str, fillers: bool) -> list[str]:
    w = re.findall(r"[a-z0-9']+", text.lower())
    return w if fillers else [x for x in w if x not in FILLERS]


def wer(ref: list[str], hyp: list[str]) -> float:
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1] / max(1, len(ref))


def report() -> None:
    rows = []
    for s in sorted(SESS.glob("primock-*")):
        ref = json.loads((s / "reference_student.json").read_text())
        hyp = json.loads((s / "out" / "transcribe.json").read_text())["words"]
        ref_text = " ".join(u["text"] for u in ref)
        hyp_text = " ".join(w["w"] for w in hyp)
        n_fill_ref = sum(1 for w in words(ref_text, True) if w in FILLERS)
        n_fill_hyp = sum(1 for w in words(hyp_text, True) if w in FILLERS)
        rows.append((s.name, wer(words(ref_text, False), words(hyp_text, False)), n_fill_ref, n_fill_hyp, len(words(ref_text, False))))
    for name, w, fr, fh, n in rows:
        print(f"{name:22} WER {w:.3f} on {n} words; fillers in reference {fr}, in ASR {fh}")
    if rows:
        tot = sum(r[4] for r in rows)
        print(f"word-weighted WER {sum(r[1] * r[4] for r in rows) / tot:.3f} over {tot} words")


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        fetch(int(sys.argv[2]) if len(sys.argv) > 2 else 6)
    else:
        report()
