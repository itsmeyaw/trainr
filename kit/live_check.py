"""Live patient in a real LiveKit room, with a spoken fake Student. Measures how long the Patient takes to answer.

Starts `livekit-server --dev` and `kit/patient.py --case`, then joins as the Student: speaks the Student lines of a
transcript with ElevenLabs, waits for each reply, and reports the gap from the end of the question to the first
Patient audio. Needs ELEVENLABS_API_KEY and AWS credentials for Bedrock.

    uv run --group kit --env-file ../trainr/.env python kit/live_check.py --turns 6
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from livekit import api, rtc

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "kit"))
from patient import FRAME, SR, _to48k  # noqa: E402
from selftest import wait_port  # noqa: E402

from trainr import voice_io  # noqa: E402

STUDENT_VOICE = "EXAVITQu4vr4xnSDxMaL"


async def student(a: argparse.Namespace, lines: list[str]) -> list[dict]:
    token = (api.AccessToken("devkey", "secret").with_identity("student").with_name("Student")
             .with_grants(api.VideoGrants(room_join=True, room=a.room)).to_jwt())
    room = rtc.Room()
    events: asyncio.Queue = asyncio.Queue()
    first_audio: dict = {}

    @room.on("data_received")
    def _data(pkt: rtc.DataPacket) -> None:
        if pkt.topic == "trainr":
            events.put_nowait((time.time(), json.loads(pkt.data.decode())))

    async def listen(track: rtc.Track) -> None:  # time of the first loud Patient frame after each question
        async for ev in rtc.AudioStream(track, sample_rate=16000, num_channels=1):
            x = np.frombuffer(ev.frame.data, dtype=np.int16).astype(np.float32) / 32768
            if "armed" in first_audio and np.sqrt(np.mean(x * x)) > 0.01:
                first_audio["t"] = time.time()
                del first_audio["armed"]

    @room.on("track_subscribed")
    def _track(track, pub, participant) -> None:
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            asyncio.ensure_future(listen(track))

    await room.connect("ws://localhost:7880", token)
    source = rtc.AudioSource(SR, 1, queue_size_ms=100)
    await room.local_participant.publish_track(rtc.LocalAudioTrack.create_audio_track("mic", source),
                                               rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))
    audio = [_to48k(voice_io.speak(q, STUDENT_VOICE)) for q in lines]
    await asyncio.sleep(2)
    await room.local_participant.publish_data("begin", topic="trainr")
    out = []
    for q, x in zip(lines, audio):
        for k in range(0, len(x), FRAME):
            chunk = np.pad(x[k:k + FRAME], (0, max(0, FRAME - len(x[k:k + FRAME]))))
            await source.capture_frame(rtc.AudioFrame((np.clip(chunk, -1, 1) * 32767).astype(np.int16).tobytes(),
                                                      SR, 1, FRAME))
        await source.wait_for_playout()
        t_end = time.time()
        first_audio.clear()
        first_audio["armed"] = True
        while True:
            t, ev = await asyncio.wait_for(events.get(), timeout=60)
            if ev.get("type") == "done":
                break
        out.append({"student": q, "gap_s": round(first_audio.get("t", t) - t_end, 2)})
        print(f"{out[-1]['gap_s']:5.2f} s  {q}", flush=True)
        await asyncio.sleep(0.8)
    await room.local_participant.publish_data("end", topic="trainr")
    await asyncio.sleep(1)
    await room.disconnect()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--case", default="scenarios/ground_truth/case_001.json")
    ap.add_argument("--transcript", default="tests/transcripts/case_001_good.json")
    ap.add_argument("--turns", type=int, default=6)
    ap.add_argument("--room", default="live-check")
    ap.add_argument("--out", default="data/live-check")
    a = ap.parse_args()
    t = json.loads((ROOT / a.transcript).read_text())
    lines = [x["text"] for x in t.get("turns") or t["transcript"] if x["speaker"] == "student"][:a.turns]
    procs = [subprocess.Popen(["livekit-server", "--dev"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)]
    try:
        wait_port(7880)
        procs.append(subprocess.Popen([sys.executable, str(ROOT / "kit" / "patient.py"), "--room", a.room,
                                       "--case", str(ROOT / a.case), "--out", str(ROOT / a.out)]))
        time.sleep(3)
        res = asyncio.run(student(a, lines))
        procs[1].wait(timeout=60)
        gaps = [r["gap_s"] for r in res]
        print(f"gap to first Patient audio: median {np.median(gaps):.2f} s, max {max(gaps):.2f} s; "
              f"log in {a.out}/patient_log.raw.json")
        return 0
    finally:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
