"""Patient for test sessions over LiveKit: scripted (--script) or live from a case file (--case).

Scripted: speaks the script's patient lines in order. Live: transcribes each Student turn with ElevenLabs, lets the
patient engine (src/trainr/engine.py) decide what the Patient reveals, and speaks the reply with ElevenLabs. Both wait
for the student to finish each turn, stop when talked over, and log what was played (Unix time on this machine).
`trainr ingest` maps the log onto the student's recording; the live log adds the fact ids each reply released.

    uv run --group kit python kit/patient.py --room demo --script scenarios/scripts/depression_risk-strong.yaml --out data/raw/demo
    uv run --group kit --env-file ../trainr/.env python kit/patient.py --room demo --case scenarios/ground_truth/case_001.json --out data/raw/live
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
from pathlib import Path

import numpy as np
import yaml
from livekit import api, rtc

from trainr.synth import tts

SR = 48000
FRAME = SR // 100  # 10 ms


class TurnDetector:
    """Energy-based voice activity on the student's audio, with an adaptive noise floor."""

    def __init__(self) -> None:
        self.floor = -70.0
        self.last_voice = 0.0
        self.voice_since: float | None = None
        self.spoke_since_mark = False
        self.recording: list[np.ndarray] | None = None  # Student audio since the last mark, kept in live mode

    def push(self, x: np.ndarray, now: float) -> None:
        if self.recording is not None:
            self.recording.append(x)
        db = 20 * np.log10(float(np.sqrt(np.mean(x * x))) + 1e-9)
        if db < self.floor + 6:
            self.floor = 0.98 * self.floor + 0.02 * db
        if db > max(self.floor + 15, -50):
            self.last_voice = now
            self.voice_since = self.voice_since or now
            self.spoke_since_mark = True
        elif now - self.last_voice > 0.3:
            self.voice_since = None

    def talking_for(self, now: float) -> float:
        return now - self.voice_since if self.voice_since else 0.0

    async def wait_turn_end(self, silence: float = 0.9, timeout: float = 25.0, stop: asyncio.Event | None = None) -> None:
        """Wait until the student has spoken and then been quiet for `silence` s (or `stop` is set)."""
        start = time.time()
        while time.time() - start < timeout and not (stop and stop.is_set()):
            now = time.time()
            if self.spoke_since_mark and now - self.last_voice >= silence:
                return
            await asyncio.sleep(0.05)


def _to48k(x16: np.ndarray) -> np.ndarray:
    t = np.arange(int(len(x16) * 3)) / 3
    return np.interp(t, np.arange(len(x16)), x16).astype(np.float32)


async def connect(a: argparse.Namespace, turns: TurnDetector, begin: asyncio.Event, end: asyncio.Event, log: dict):
    token = (api.AccessToken(a.key, a.secret).with_identity("patient").with_name("Patient")
             .with_grants(api.VideoGrants(room_join=True, room=a.room)).to_jwt())
    room = rtc.Room()

    @room.on("data_received")
    def _data(pkt: rtc.DataPacket) -> None:
        if pkt.topic != "trainr":
            return
        msg = pkt.data.decode()
        if msg == "begin":
            log["begin_received"] = time.time()
            begin.set()
        elif msg == "end":
            end.set()

    async def listen(track: rtc.Track) -> None:
        async for ev in rtc.AudioStream(track, sample_rate=16000, num_channels=1):
            f = ev.frame
            turns.push(np.frombuffer(f.data, dtype=np.int16).astype(np.float32) / 32768, time.time())

    @room.on("track_subscribed")
    def _track(track: rtc.Track, pub, participant) -> None:
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            asyncio.ensure_future(listen(track))

    await room.connect(a.url, token)
    source = rtc.AudioSource(SR, 1, queue_size_ms=100)
    track = rtc.LocalAudioTrack.create_audio_track("patient", source)
    await room.local_participant.publish_track(track, rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))

    async def send(obj: dict) -> None:
        await room.local_participant.publish_data(json.dumps(obj), topic="trainr")

    return room, source, send


async def play(source: rtc.AudioSource, turns: TurnDetector, x: np.ndarray, text: str) -> dict:
    """Play one utterance, stopping when talked over. Returns its log entry without id."""
    t_start, played, interrupted = time.time(), 0, False
    turns.spoke_since_mark = False
    for k in range(0, len(x), FRAME):
        chunk = x[k:k + FRAME]
        if len(chunk) < FRAME:
            chunk = np.pad(chunk, (0, FRAME - len(chunk)))
        if turns.talking_for(time.time()) >= 0.4 and k > SR // 2:  # talked over: stop like a voice agent would
            interrupted = True
            break
        pcm = (np.clip(chunk, -1, 1) * 32767).astype(np.int16)
        await source.capture_frame(rtc.AudioFrame(pcm.tobytes(), SR, 1, FRAME))
        played = k + FRAME
    await source.wait_for_playout()
    words = text.split()
    frac = min(1.0, played / len(x)) if len(x) else 1.0
    return {"text": text, "t_start": t_start, "t_end": time.time(), "interrupted": interrupted,
            "played_text": " ".join(words[:max(1, round(len(words) * frac))]) + ("—" if interrupted else "")}


async def finish(room, send, turns: TurnDetector, end: asyncio.Event, out: Path, log: dict) -> None:
    await send({"type": "finished"})
    (out / "patient_log.raw.json").write_text(json.dumps(log, indent=1))
    try:
        await asyncio.wait_for(end.wait(), timeout=30)
    except asyncio.TimeoutError:
        pass
    await room.disconnect()


async def run(a: argparse.Namespace) -> None:
    script = yaml.safe_load(Path(a.script).read_text())
    voice = script["voices"]["patient"]
    lines = script["lines"]
    audio = {i: _to48k(tts(ln["patient"], voice)) for i, ln in enumerate(lines) if "patient" in ln}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    turns = TurnDetector()
    begin, end = asyncio.Event(), asyncio.Event()
    log: dict = {"clock": "unix", "script": Path(a.script).name, "utterances": []}
    room, source, send = await connect(a, turns, begin, end, log)

    print(f"patient connected to room '{a.room}'; waiting for the student to press Start on the page", flush=True)
    await begin.wait()
    prev_who = None
    n = 0
    for i, ln in enumerate(lines):
        if "patient" not in ln:
            prev_who = "student"
            continue
        if prev_who == "student":
            await turns.wait_turn_end()
        else:
            await asyncio.sleep(float(ln.get("gap", 0.7)))
        n += 1
        uid = f"P{n:02d}"
        await send({"type": "speaking", "id": uid, "line": i})
        entry = await play(source, turns, audio[i], ln["patient"])
        log["utterances"].append({"id": uid, **entry, "cues": [ln["cue"]] if ln.get("cue") else []})
        await send({"type": "done", "id": uid, "line": i})
        prev_who = "patient"
    await turns.wait_turn_end(timeout=15)
    await finish(room, send, turns, end, out, log)


async def run_live(a: argparse.Namespace) -> None:
    from ground_truth.schema import load_case
    from trainr import voice_io
    from trainr.engine import ModelUnderstander, ModelWriter, PatientEngine, TemplateWriter

    case = load_case(Path(a.case))
    eng = PatientEngine(case, ModelUnderstander(), ModelWriter() if a.writer == "model" else TemplateWriter())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    turns = TurnDetector()
    begin, end = asyncio.Event(), asyncio.Event()
    log: dict = {"clock": "unix", "case": case.id, "voice": a.voice, "utterances": [], "student_turns": []}
    room, source, send = await connect(a, turns, begin, end, log)

    print(f"live patient ({case.id}) in room '{a.room}'; waiting for the student to press Start", flush=True)
    await begin.wait()
    n = 0
    while not end.is_set():
        turns.recording, turns.spoke_since_mark = [], False
        await turns.wait_turn_end(silence=a.silence, timeout=120, stop=end)
        rec, turns.recording = turns.recording, None
        if end.is_set() or not turns.spoke_since_mark:
            continue
        t_heard = time.time()
        text = await asyncio.to_thread(voice_io.transcribe, np.concatenate(rec))
        if not text:
            continue
        t = await asyncio.to_thread(eng.turn, text)
        x = _to48k(await asyncio.to_thread(voice_io.speak, t.reply, a.voice))
        log["student_turns"].append({"t_end": t_heard, "text": text, "stt_and_engine_s": round(time.time() - t_heard, 2)})
        n += 1
        uid = f"P{n:02d}"
        await send({"type": "speaking", "id": uid})
        entry = await play(source, turns, x, t.reply)
        log["utterances"].append({"id": uid, **entry, "cues": [t.cue] if t.cue else [], "facts": t.released,
                                  "withheld": t.withheld, "trust": round(t.trust_after, 2)})
        await send({"type": "done", "id": uid})
        print(f"{uid} [{', '.join(t.released) or '-'}] {t.reply}", flush=True)
    log["engine"] = eng.report()
    await finish(room, send, turns, end, out, log)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--room", required=True)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--script", help="scripted patient lines (YAML)")
    mode.add_argument("--case", help="live patient from a ground-truth case file (JSON)")
    ap.add_argument("--voice", default=os.environ.get("ELEVENLABS_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb"),
                    help="ElevenLabs voice id for the live patient")
    ap.add_argument("--writer", choices=["template", "model"], default="template",
                    help="live replies: the case's own wording (fast) or reworded by a model (about 1.5 s more)")
    ap.add_argument("--silence", type=float, default=0.9, help="seconds of silence that end a Student turn")
    ap.add_argument("--out", required=True)
    ap.add_argument("--url", default=os.environ.get("LIVEKIT_URL", "ws://localhost:7880"))
    ap.add_argument("--key", default=os.environ.get("LIVEKIT_API_KEY", "devkey"))
    ap.add_argument("--secret", default=os.environ.get("LIVEKIT_API_SECRET", "secret"))
    a = ap.parse_args()
    asyncio.run(run_live(a) if a.case else run(a))


if __name__ == "__main__":
    main()
