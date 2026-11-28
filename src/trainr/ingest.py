"""Turn a recording-kit capture (data/raw/<session>/) into a session folder (docs/design.md).

The student's browser recorded camera + stereo audio (left: microphone, right: patient as heard) on one clock.
Patient utterances from the agent's log are mapped onto that clock and snapped to the speech onsets in the right channel,
so network delay is not mistaken for the student interrupting or pausing.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from . import audio

ROOT = Path(__file__).resolve().parents[2]


def _ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def snap(utts: list[dict], segments: list[tuple[float, float]], offset: float, tol: float = 0.75) -> list[dict]:
    """Agent-clock utterances → recording clock, aligned to detected speech in the patient channel.

    A reply that opened with a breath or sigh (`onset_s`, from the agent) is the patient's words only: Silero hears no
    speech in the breath, so the words' own start is snapped and the breath kept as `onset_start`."""
    out = []
    for u in utts:
        lead = u.get("onset_s") or 0.0
        s_est, e_est = u["t_start"] - offset + lead, u["t_end"] - offset
        near = [g for g in segments if g[1] > s_est - tol and g[0] < e_est + tol]
        start = next((g[0] for g in near if abs(g[0] - s_est) <= tol), s_est)
        end = max((g[1] for g in near if g[0] < e_est + tol / 2), default=e_est)
        out.append({**u, "t_start": round(start, 3), "t_end": round(max(end, start + 0.2), 3),
                    "snap_ms": round((start - s_est) * 1000), **({"onset_start": round(start - lead, 3)} if lead else {})})
    return out


def ingest(raw: Path, out: Path, case_id: str) -> Path:
    client = json.loads((raw / "client_log.json").read_text())
    plog = json.loads((raw / "patient_log.raw.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    src = raw / "student.webm"
    _ffmpeg("-i", str(src), "-vf", "fps=30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ac", "2", str(out / "student.mp4"))
    _ffmpeg("-i", str(src), "-vn", "-ac", "2", "-ar", "48000", str(out / "conversation.wav"))
    right = out / "out" / "patient_channel.wav"
    right.parent.mkdir(exist_ok=True)
    audio.to_wav(out / "conversation.wav", right, channel=1)
    segments = audio.speech_segments(right)
    begin = next(e["t"] for e in client["events"] if e["type"] == "begin_sent")
    offset = plog["begin_received"] - begin
    utts = snap(plog["utterances"], segments, offset)
    (out / "patient_log.json").write_text(json.dumps({"utterances": utts}, indent=1))
    lay = client.get("layout", {})
    (out / "layout.json").write_text(json.dumps({
        "screen": lay.get("screen"), "window": lay.get("window"), "patient_tile": lay.get("patient_tile"), "dpr": lay.get("dpr"),
        "calibration": client.get("calibration", []), "interview_start": client.get("interview_start", 0.0)}, indent=1))
    mic = client.get("mic_settings", {})
    (out / "manifest.json").write_text(json.dumps({
        "session_id": client["session"], "scenario": case_id, "student_media": "student.mp4", "recorder": "trainr-kit",
        "user_agent": client.get("user_agent"), "mime": client.get("mime"),
        "audio_processing": {k: mic.get(k) for k in ("echoCancellation", "noiseSuppression", "autoGainControl")},
        "qc": {"patient_snap_ms": [u["snap_ms"] for u in utts], "clock_offset_s": round(offset, 3)}}, indent=1))
    shutil.copy(ROOT / "scenarios" / "cases" / f"{case_id}.yaml", out / "case.yaml")
    return out
