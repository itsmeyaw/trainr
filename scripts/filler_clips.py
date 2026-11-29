"""Generate the takes for a case's filler clips (agent/trainr_agent/fillers.py) with ElevenLabs.

Each sound in SOUNDS is synthesised a few times with the case's own voice, the live patient's TTS model and the voice's
default settings (the agent passes none), so a clip sounds like the patient. Every take is trimmed to the sound itself,
levelled against a sentence of the same voice as it is heard live (a breath or a sigh is never made louder
than speech) and written to
out/fillers/<case>/<sound>-<take>.wav with a JSON summary. Copy the takes you choose into
scenarios/cases/fillers/<case>/ and list them in its clips.yaml.

Run from the repo root with ELEVENLABS_API_KEY set:
  python scripts/filler_clips.py depression_risk [--takes 3] [--transcribe] [--only erm,well]
--transcribe runs ElevenLabs speech-to-text on each take, to flag a take where a tag was read out as a word.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import urllib.request
import uuid
import wave
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
MODEL = "eleven_v4_turbo"  # the live patient's TTS model (agent/trainr_agent/main.py)
SR = 24000
REFERENCE = "I've just felt really low. Most days, all day really."  # levelled against this sentence
SOUNDS = {  # id: (text sent to ElevenLabs, voiced: True when it is a word-like sound levelled to speech)
    "sigh": ("[sighs]...", False),  # ElevenLabs rejects a text that is only a tag; "..." is spoken as nothing
    # Two weights of sigh (2026-11-29): a short, light "hah" for a heavy question, a long deep one for the hardest.
    "sigh_light": ("[sighs softly]...", False),
    "sigh_hah": ("[exhales] Hah...", False),
    "sigh_deep": ("[sighs deeply]...", False),
    "sigh_long": ("[long, heavy sigh]...", False),
    "breath_in": ("[inhales]...", False),
    "exhale": ("[exhales]...", False),
    "sigh_hmm": ("[sighs] Hmm.", True),
    "hmm": ("Hmm.", True),
    "mm": ("Mm.", True),
    "um": ("Um...", True),
    # Words and short phrases: none of them answers anything, so none can contradict the reply that follows.
    # Tried and longer than MAX_S in this voice: "I don't know..." 1.1 s, "Not sure..." 1.1 s, "Let me think..." 1.2 s,
    # "It's hard to say..." 1.4 s.
    "erm": ("Erm...", True),
    "well": ("Well...", True),
    "i_mean": ("I mean...", True),
    "i_dunno": ("I dunno...", True),
    "lets_see": ("Let's see...", True),
    # More words of the same sort (2026-11-29): the patient says a word before most answers, so there must be many.
    # Left out on purpose: "Mm" and "yeah" (heard as agreement), "I guess" and "kind of" (they shape the answer).
    "uh": ("Uh...", True),
    "so": ("So...", True),
    "you_know": ("You know...", True),
    "honestly": ("Honestly...", True),
    "thing_is": ("Thing is...", True),
    "um_well": ("Um, well...", True),
    "hard_to_say": ("Hard to say...", True),
    "dunno": ("Dunno...", True),
    "uh_lets_see": ("Uh, let's see...", True),
    "hmm_well": ("Hmm, well...", True),
    # Short takes of the same words, for a turn confirmed late: with the reply 0.65 s away only a word that short still
    # plays. A comma instead of "..." and less silence kept around the sound (SHORT_PAD_S). Tried the same way and not
    # short enough in this voice, best take each: "Erm," 0.64 s (and heard as "um"), "Dunno," 0.65 s, "I dunno," 0.76 s,
    # "Let's see," 0.82 s.
    "um_short": ("Um,", True),
    "well_short": ("Well,", True),
    "i_mean_short": ("I mean,", True),
    "uh_short": ("Uh,", True),
    "so_short": ("So,", True),
}
PAD_S, SHORT_PAD_S = 0.03, 0.01  # silence kept around a sound; around a *_short take, where every 10 ms counts
LIVE_OFFSET_DB = 2.7  # measured 2026-11-28: the live patient reaches the student 2.7 dB louder than this script's
# pcm output of the same voice (-16.4 vs -19.1 dB RMS), so every take is raised by that much
MAX_S = 1.0  # longer clips risk still playing when the reply starts (~1.2 s after the turn is confirmed)


def tts(voice: str, text: str, seed: int) -> np.ndarray:
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=pcm_{SR}", method="POST",
        data=json.dumps({"text": text, "model_id": MODEL, "seed": seed}).encode(),
        headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return np.frombuffer(r.read(), dtype=np.int16).astype(np.float32) / 32768


def transcribe(x: np.ndarray) -> str:
    boundary = uuid.uuid4().hex
    body = b"".join([
        f'--{boundary}\r\nContent-Disposition: form-data; name="model_id"\r\n\r\nscribe_v1\r\n'.encode(),
        f'--{boundary}\r\nContent-Disposition: form-data; name="tag_audio_events"\r\n\r\ntrue\r\n'.encode(),
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
        f"Content-Type: audio/wav\r\n\r\n".encode(), wav_bytes(x), f"\r\n--{boundary}--\r\n".encode()])
    req = urllib.request.Request("https://api.elevenlabs.io/v1/speech-to-text", method="POST", data=body, headers={
        "xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("text", "")


def db(v: float) -> float:
    return round(20 * np.log10(max(v, 1e-9)), 1)


def active_rms(x: np.ndarray, floor_db: float = -45) -> float:
    """RMS over the 20 ms windows above the floor: the level of the sound, not of the silence around it."""
    w = SR // 50
    frames = x[: len(x) // w * w].reshape(-1, w)
    rms = np.sqrt(np.mean(frames**2, axis=1))
    loud = rms[rms > 10 ** (floor_db / 20)]
    return float(np.sqrt(np.mean(loud**2))) if len(loud) else 0.0


def trim(x: np.ndarray, floor_db: float = -45, pad_s: float = PAD_S, fade_s: float = 0.01) -> np.ndarray:
    w = SR // 100
    rms = np.array([np.sqrt(np.mean(x[i:i + w] ** 2)) for i in range(0, max(len(x) - w, 1), w)])
    on = np.nonzero(rms > 10 ** (floor_db / 20))[0]
    if not len(on):
        return x[:0]
    a, b = max(0, on[0] * w - int(pad_s * SR)), min(len(x), (on[-1] + 1) * w + int(pad_s * SR))
    y = x[a:b].copy()
    n = min(int(fade_s * SR), len(y) // 2)
    if n:
        ramp = np.linspace(0, 1, n, dtype=np.float32)
        y[:n] *= ramp
        y[-n:] *= ramp[::-1]
    return y


def wav_bytes(x: np.ndarray) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("case")
    ap.add_argument("--takes", type=int, default=3)
    ap.add_argument("--transcribe", action="store_true")
    ap.add_argument("--only", default="", help="comma-separated sound ids; the other takes on disk are left alone")
    a = ap.parse_args()
    only = set(filter(None, a.only.split(",")))
    if only - SOUNDS.keys():
        raise SystemExit(f"unknown sounds: {sorted(only - SOUNDS.keys())}")
    case = yaml.safe_load((ROOT / "scenarios" / "cases" / f"{a.case}.yaml").read_text())
    voice = case["patient_agent"]["voice_id"]
    out = ROOT / "out" / "fillers" / a.case
    out.mkdir(parents=True, exist_ok=True)
    before = json.loads((out / "takes.json").read_text()) if (out / "takes.json").exists() else None
    if before and before["voice_id"] == voice and before["reference"] == REFERENCE:
        summary = before  # same voice and sentence: keep its level, so new takes sit with the ones already made
        ref_rms = 10 ** (summary["reference_rms_db"] / 20)
    else:
        ref = tts(voice, REFERENCE, seed=1)
        ref_rms = active_rms(ref)
        (out / "reference.wav").write_bytes(wav_bytes(trim(ref)))
        summary = {"voice_id": voice, "model": MODEL, "sample_rate": SR, "reference": REFERENCE,
                   "reference_rms_db": db(ref_rms), "reference_peak_db": db(float(np.max(np.abs(ref)))), "takes": []}
    summary["live_offset_db"] = LIVE_OFFSET_DB
    for sound, (text, voiced) in SOUNDS.items():
        if only and sound not in only:
            continue
        for take in range(1, a.takes + 1):
            raw = tts(voice, text, seed=take)
            y = trim(raw, pad_s=SHORT_PAD_S if sound.endswith("_short") else PAD_S)
            rms = active_rms(y)
            # voiced sounds sit at speech level; a breath or sigh only comes down if it is louder than speech
            gain_db = float(np.clip(db(ref_rms) - db(rms), -12, 6)) if voiced else min(0.0, db(ref_rms) - db(rms))
            gain_db += LIVE_OFFSET_DB
            if len(y):  # never into clipping: a take with sharp peaks stays a little quieter instead
                gain_db = min(gain_db, -1.0 - db(float(np.max(np.abs(y)))))
            y = y * 10 ** (gain_db / 20)
            name = f"{sound}-{take}.wav"
            (out / name).write_bytes(wav_bytes(y))
            row = {"file": name, "sound": sound, "text": text, "seed": take, "raw_s": round(len(raw) / SR, 2),
                   "s": round(len(y) / SR, 2), "too_long": len(y) / SR > MAX_S, "silent": len(y) == 0,
                   "raw_rms_db": db(rms), "gain_db": round(gain_db, 1), "rms_db": db(active_rms(y)),
                   "peak_db": db(float(np.max(np.abs(y)))) if len(y) else None}
            if a.transcribe and len(y):
                row["heard_as"] = transcribe(y)
            summary["takes"] = [r for r in summary["takes"] if r["file"] != name] + [row]
            print(json.dumps(row), flush=True)
    (out / "takes.json").write_text(json.dumps(summary, indent=1))
    print(f"reference {summary['reference_rms_db']} dB RMS; takes in {out}")


if __name__ == "__main__":
    main()
