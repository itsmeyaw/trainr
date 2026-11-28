"""ElevenLabs speech for the live patient: text to speech for the Patient, speech to text for the Student.

All voice in trainr goes through ElevenLabs (owner's decision, 2026-11-28). ELEVENLABS_API_KEY must be set, e.g.
`uv run --env-file ../trainr/.env ...`. ELEVENLABS_TTS_MODEL and ELEVENLABS_STT_MODEL override the models.
"""

from __future__ import annotations

import io
import json
import os
import urllib.request
import uuid
import wave

import numpy as np

API = "https://api.elevenlabs.io/v1"
TTS_MODEL = "eleven_v4_turbo"  # newest (owner's choice, 2026-11-28); about 0.8 s a reply, flash v2.5 about 0.35 s
STT_MODEL = "scribe_v3"  # newest
SR = 16000


def _post(path: str, body: bytes, content_type: str) -> bytes:
    req = urllib.request.Request(f"{API}{path}", data=body, method="POST", headers={
        "xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": content_type})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def speak(text: str, voice_id: str, settings: dict | None = None) -> np.ndarray:
    """16 kHz mono float audio of `text` in the given ElevenLabs voice."""
    body = {"text": text, "model_id": os.environ.get("ELEVENLABS_TTS_MODEL", TTS_MODEL)}
    if settings:
        body["voice_settings"] = settings
    pcm = _post(f"/text-to-speech/{voice_id}?output_format=pcm_{SR}", json.dumps(body).encode(), "application/json")
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768


def _wav(x: np.ndarray, sr: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


def transcribe(x: np.ndarray, sr: int = SR, language: str = "en") -> str:
    """Text of one Student turn (mono float audio)."""
    b = uuid.uuid4().hex
    parts = [(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n').encode() for k, v in
             {"model_id": os.environ.get("ELEVENLABS_STT_MODEL", STT_MODEL), "language_code": language}.items()]
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="turn.wav"\r\n'
                 f"Content-Type: audio/wav\r\n\r\n".encode() + _wav(x, sr) + b"\r\n")
    out = _post("/speech-to-text", b"".join(parts) + f"--{b}--\r\n".encode(), f"multipart/form-data; boundary={b}")
    return json.loads(out).get("text", "").strip()
