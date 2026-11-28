"""Synthetic test sessions: TTS voices (Amazon Polly) + stock video of a real person, with planted behaviours.

For pipeline tests only — not the accuracy benchmark (that needs real recordings, docs/design.md).
Script format: see scenarios/scripts/*.yaml.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import wave
from pathlib import Path

import cv2
import numpy as np
import yaml

from .audio import SR

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "synth" / "tts"
STOCK = ROOT / "data" / "stock"
FPS = 30
W, H = 1280, 720
# Stock clips (Mixkit free licence): the same doctor facing the camera (base, smile) and looking down at a tablet.
CLIPS = {
    "base": ("mixkit-4834", 4.0, 11.0),    # facing the camera, talking, no smile
    "smile": ("mixkit-4834", 11.5, 14.5),  # smiling at the camera
    "down": ("mixkit-4833", 0.0, 3.8),     # looking down at a tablet, no smile
}
CAL = [("patient", 0.5, 5.5), ("notes", 6.0, 11.0)]
INTERVIEW_START = 12.0


def tts(text: str, voice: str, engine: str = "generative") -> np.ndarray:
    """16 kHz float audio from Polly, cached by text and voice."""
    CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{engine}|{voice}|{text}".encode()).hexdigest()
    p = CACHE / f"{key}.pcm"
    if not p.exists():
        import boto3

        r = boto3.client("polly", region_name="us-east-1").synthesize_speech(
            Engine=engine, VoiceId=voice, OutputFormat="pcm", SampleRate=str(SR), Text=text)
        p.write_bytes(r["AudioStream"].read())
    return np.frombuffer(p.read_bytes(), dtype=np.int16).astype(np.float32) / 32768


def _tempo(x: np.ndarray, rate: float) -> np.ndarray:
    if abs(rate - 1) < 1e-3:
        return x
    raw = (np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes()
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-filter:a", f"atempo={rate}", "-f", "s16le", "-"], input=raw, capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768


def _trim(x: np.ndarray) -> np.ndarray:
    """Drop leading/trailing silence so line times are speech times."""
    idx = np.flatnonzero(np.abs(x) > 0.01)
    return x[max(0, idx[0] - 160): idx[-1] + 160] if idx.size else x


def _write_wav(path: Path, x: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


def _frames(name: str) -> list[np.ndarray]:
    clip, a, b = CLIPS[name]
    path = STOCK / f"{clip}.mp4"
    if not path.exists():
        import urllib.request

        STOCK.mkdir(parents=True, exist_ok=True)
        n = clip.split("-")[1]
        urllib.request.urlretrieve(f"https://assets.mixkit.co/videos/{n}/{n}-720.mp4", path)
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    out, i = [], 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if a <= i / fps < b:
            out.append(cv2.resize(f, (W, H)))
        i += 1
    cap.release()
    return out + out[::-1]  # ping-pong, so loops have no jump


def plan(script: dict) -> dict:
    """Place every line on the timeline; return audio tracks, patient log, video plants and labels."""
    voices = script["voices"]
    t = INTERVIEW_START + 1.0
    stu, pat = [], []
    log, labels, nv = [], [], []
    last_patient, prev_who = None, None
    for n, line in enumerate(script["lines"], 1):
        who = "student" if "student" in line else "patient"
        text = line[who]
        x = _trim(tts(text, voices[who]))
        x = _tempo(x, float(line.get("rate", 1.0))) * 10 ** (float(line.get("gain_db", 0)) / 20)
        dur = len(x) / SR
        if who == "student" and line.get("interrupt") and last_patient:
            start = last_patient["t_end"] - float(line["interrupt"])
            cut = start + 0.5  # the patient agent stops about half a second after being talked over
            frac = (cut - last_patient["t_start"]) / (last_patient["t_end"] - last_patient["t_start"])
            words = last_patient["text"].split()
            last_patient.update(t_end=round(cut, 3), interrupted=True,
                                played_text=" ".join(words[:max(1, int(len(words) * frac))]) + "—")
            pat[-1] = (pat[-1][0], pat[-1][1][: int((cut - pat[-1][0]) * SR)])
            labels.append({"behaviour": "interruption", "t_start": round(start, 2), "t_end": round(cut, 2), "detect": ["interruption"]})
        else:
            gap = float(line.get("gap", 0.7))
            start = t + gap
            if who == "student" and gap >= 2.0 and prev_who == "patient":
                labels.append({"behaviour": "pause_before_reply", "t_start": round(t, 2), "t_end": round(start, 2), "detect": ["pause_before_reply"]})
        end = start + dur
        if who == "student":
            stu.append((start, x))
            if float(line.get("rate", 1.0)) >= 1.25:
                labels.append({"behaviour": "fast_speech", "t_start": round(start, 2), "t_end": round(end, 2), "detect": ["fast_speech"]})
            if float(line.get("gain_db", 0)) >= 6:
                labels.append({"behaviour": "louder_voice", "t_start": round(start, 2), "t_end": round(end, 2), "detect": ["louder_voice"]})
        else:
            pat.append((start, x))
            cues = line.get("cues") or ([line["cue"]] if line.get("cue") else [])
            last_patient = {"id": f"P{len(log) + 1:02d}", "text": text, "t_start": round(start, 3), "t_end": round(end, 3),
                            "interrupted": False, "cues": cues}
            log.append(last_patient)
        for p in line.get("nv", []):
            s = start + float(p.get("at", 0))
            e = s + float(p["dur"])
            nv.append({"type": p["type"], "t_start": s, "t_end": e})
            detect = {"gaze_down": ["gaze_down", "gaze_notes"], "smile": ["smile"], "lean_in": ["lean_in"]}[p["type"]]
            labels.append({"behaviour": p["type"], "t_start": round(s, 2), "t_end": round(e, 2), "detect": detect})
        t = end if line.get("interrupt") else max(t, end)
        prev_who = who
    total = t + 2.0
    return {"stu": stu, "pat": pat, "log": log, "nv": nv, "labels": labels, "duration": total}


def _mix(parts: list[tuple[float, np.ndarray]], total: float) -> np.ndarray:
    y = np.zeros(int(total * SR) + 1, np.float32)
    for s, x in parts:
        i = int(s * SR)
        y[i: i + len(x)] += x[: len(y) - i]
    return y


def render_video(nv: list[dict], total: float, audio_wav: Path, out: Path) -> None:
    clips = {k: _frames(k) for k in CLIPS}
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(audio_wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(total * FPS)
    cal = {"patient": "base", "notes": "down"}
    for k in range(n):
        t = k / FPS
        src, offset = "base", t
        for target, a, b in CAL:
            if a <= t < b:
                src = cal[target]
        lean = False
        for p in nv:
            if p["t_start"] <= t < p["t_end"]:
                if p["type"] == "lean_in":
                    lean = True
                else:
                    src, offset = {"smile": "smile", "gaze_down": "down"}[p["type"]], t - p["t_start"]
        frames = clips[src]
        f = frames[int(offset * FPS) % len(frames)]
        if lean:  # leaning toward the camera: the face fills more of the frame
            z = 1.2
            cw, ch = int(W / z), int(H / z)
            x0, y0 = (W - cw) // 2, (H - ch) // 3
            f = cv2.resize(f[y0: y0 + ch, x0: x0 + cw], (W, H))
        proc.stdin.write(f.tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg failed")


def build(script_path: Path, out: Path) -> Path:
    script = yaml.safe_load(script_path.read_text())
    out.mkdir(parents=True, exist_ok=True)
    p = plan(script)
    tmp = out / "student_audio.wav"
    _write_wav(tmp, _mix(p["stu"], p["duration"]))
    _write_wav(out / "patient.wav", _mix(p["pat"], p["duration"]))
    render_video(p["nv"], p["duration"], tmp, out / "student.mp4")
    tmp.unlink()
    case = (script_path.parent.parent / "cases" / f"{script['case']}.yaml")
    shutil.copy(case, out / "case.yaml")
    (out / "patient_log.json").write_text(json.dumps({"utterances": p["log"]}, indent=1))
    (out / "layout.json").write_text(json.dumps({
        "screen": {"w": 1512, "h": 982}, "camera": {"x": 756, "y": 0},
        "patient_tile": {"x": 556, "y": 40, "w": 400, "h": 300},  # tile right under the camera, so tile gaze ≈ camera gaze
        "calibration": [{"target": tg, "t_start": a, "t_end": b} for tg, a, b in CAL],
        "interview_start": INTERVIEW_START}, indent=1))
    (out / "manifest.json").write_text(json.dumps({
        "session_id": script["session_id"], "scenario": script["case"], "student_media": "student.mp4",
        "patient_audio": "patient.wav", "fps": FPS, "recorder": "trainr-synth",
        "audio_processing": {"echoCancellation": False, "noiseSuppression": False, "autoGainControl": False}}, indent=1))
    exp = script.get("expect", {})
    (out / "labels.json").write_text(json.dumps({
        "version": script.get("version"), "planted": p["labels"],
        "checks": exp.get("checks", {}), "levels": exp.get("levels", {})}, indent=1))
    return out
