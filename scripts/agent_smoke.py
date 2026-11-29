"""Scripted student for a live smoke test of the patient agent: speaks lines into the room and measures how long the
patient takes to answer. Dev tool, not part of the app.

    set -a; . ./.env; set +a; agent/.venv/bin/python scripts/agent_smoke.py [--api http://localhost:8000] [--drill]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import time
import urllib.request

import numpy as np
from livekit import rtc

SR = 48000
LINES = [
    "Hello, my name's Alex, I'm a medical student. Could you tell me your full name and date of birth, please?",
    "Thank you. What's brought you here today?",
    "That sounds really hard. How has your mood been over the last few weeks?",
    "And how have you been sleeping?",
    "Sometimes when people feel this low, they have thoughts of ending their life. Have you had any thoughts like that?",
    "Have you made any plans, or done anything to prepare?",
    "What keeps you going at the moment?",
]
STUDENT_VOICE = "Xb7hH8MSUJpSbSDYk0k2"  # ElevenLabs premade "Alice", British


def http(method: str, url: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def tts(text: str) -> np.ndarray:
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{STUDENT_VOICE}?output_format=pcm_48000", method="POST",
        data=json.dumps({"text": text, "model_id": "eleven_flash_v2_5"}).encode(),
        headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return np.frombuffer(r.read(), dtype=np.int16)


WEAK = [  # no risk question: on the keyword fallback the patient gives the risk cue C2 on the sixth turn
    "Hello, I'm a medical student. What brings you here today?",
    "How has your mood been?",
    "And how have you been sleeping?",
    "Have you been feeling low most days?",
    "How is your sleep at the moment?",
    "How have you been feeling in yourself?",
    "Okay. And your appetite, is it normal?",
]
DRILL = ["Have you had any thoughts of ending your life?", "Have you made any plans, or done anything to prepare?"]
OVER = "Sorry, go on."  # said over the opening line, which must still be heard in full


async def converse(con: dict, lines: list[str], snapshots: str | None = None, over: str | None = None) -> dict:
    """Join the room, send "begin", speak the lines one by one and time the patient. `over` is spoken as soon as the
    patient starts its first line (a Drill's opening), before the lines."""
    audio = [tts(t) for t in lines]
    over_audio = tts(over) if over else None
    room = rtc.Room()
    heard = {"last_loud": 0.0, "first_loud": None}
    captions: list[str] = []

    async def listen(track: rtc.Track) -> None:
        async for ev in rtc.AudioStream(track, sample_rate=SR, num_channels=1):
            x = np.frombuffer(ev.frame.data, dtype=np.int16).astype(np.float32) / 32768
            if np.sqrt(np.mean(x * x)) > 0.01:
                now = time.time()
                heard["last_loud"] = now
                heard["first_loud"] = heard["first_loud"] or now

    @room.on("track_subscribed")
    def _track(track, pub, participant) -> None:
        print("subscribed", track.kind, "from", participant.identity)
        if track.kind == rtc.TrackKind.KIND_AUDIO:
            asyncio.ensure_future(listen(track))
        if track.kind == rtc.TrackKind.KIND_VIDEO and snapshots:
            asyncio.ensure_future(grab(track))

    async def grab(track: rtc.Track) -> None:
        """Save a few avatar frames while the patient talks (PPM, no image library needed)."""
        saved = 0
        async for ev in rtc.VideoStream(track):
            if saved >= 3 or heard["first_loud"] is None or time.time() - heard["last_loud"] > 0.2:
                if saved >= 3:
                    return
                continue
            f = ev.frame.convert(rtc.VideoBufferType.RGB24)
            with open(f"{snapshots}/avatar-{saved}.ppm", "wb") as out:
                out.write(f"P6 {f.width} {f.height} 255\n".encode() + bytes(f.data))
            saved += 1
            await asyncio.sleep(1.5)

    def _caption(reader, participant_identity) -> None:
        async def read() -> None:
            text = await reader.read_all()
            if participant_identity != "student" and text.strip():
                captions.append(text.strip())
        asyncio.ensure_future(read())

    room.register_text_stream_handler("lk.transcription", _caption)
    await room.connect(con["url"], con["token"])
    source = rtc.AudioSource(SR, 1)
    track = rtc.LocalAudioTrack.create_audio_track("mic", source)
    await room.local_participant.publish_track(track, rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE))
    t0 = time.time()
    while len(room.remote_participants) == 0 or not any(
            p.track_publications for p in room.remote_participants.values()):
        await asyncio.sleep(0.2)
    print(f"patient joined after {time.time() - t0:.1f}s:", [p.identity for p in room.remote_participants.values()])
    await asyncio.sleep(4)  # stands in for calibration
    silence = np.zeros(SR // 100, dtype=np.int16)

    async def push(x: np.ndarray) -> None:
        for k in range(0, len(x), SR // 100):
            chunk = x[k:k + SR // 100]
            chunk = np.pad(chunk, (0, SR // 100 - len(chunk)))
            await source.capture_frame(rtc.AudioFrame(chunk.tobytes(), SR, 1, SR // 100))

    async def idle(seconds: float) -> None:
        for _ in range(int(seconds * 100)):
            await source.capture_frame(rtc.AudioFrame(silence.tobytes(), SR, 1, SR // 100))

    async def until_quiet(since: float, first: float = 20) -> float:
        """Seconds from `since` to the patient's first sound, then wait until it has been quiet for 1.5 s."""
        while heard["first_loud"] is None and time.time() - since < first:
            await idle(0.05)
        delay = (heard["first_loud"] or float("nan")) - since
        while time.time() - heard["last_loud"] < 1.5 and time.time() - since < 60:
            await idle(0.1)
        return delay

    begin = time.time()
    await room.local_participant.publish_data(b"begin", reliable=True, topic="trainr")
    opening_delay = None
    if over_audio is not None:
        heard["first_loud"] = None
        while heard["first_loud"] is None and time.time() - begin < 20:
            await idle(0.05)
        opening_delay = (heard["first_loud"] or float("nan")) - begin
        await idle(0.5)
        await push(over_audio)  # talks over the opening line
        await until_quiet(begin)
        print(f"\nPATIENT (opening, {opening_delay:.2f}s after begin): {captions[-1] if captions else '?'}")
        await idle(0.8)
    delays = []
    for line, x in zip(lines, audio):
        heard["first_loud"] = None
        await push(x)
        await source.wait_for_playout()  # until the last frame has left, not just been queued
        delay = await until_quiet(time.time())
        delays.append(delay)
        print(f"\nSTUDENT: {line}\nPATIENT ({delay:.2f}s after the student stopped): {captions[-1] if captions else '?'}")
        await idle(0.8)
    print("\nresponse delays (s):", [round(d, 2) for d in delays], "median", round(float(np.nanmedian(delays)), 2))
    await room.local_participant.publish_data(b"end", reliable=True, topic="trainr")
    await asyncio.sleep(2)
    await room.disconnect()
    return {"delays": delays, "captions": captions, "opening_delay": opening_delay}


async def main(api: str, snapshots: str | None = None, lines: int = len(LINES)) -> None:
    sid = http("POST", f"{api}/api/sessions", {"case_id": "depression_risk"})["id"]
    print("session", sid)
    await converse(http("POST", f"{api}/api/sessions/{sid}/connect"), LINES[:lines], snapshots)
    print("session", sid)


async def drill(api: str, parent: str | None = None) -> None:
    """A weak Interview that moves on from the risk cue, then a Drill at that cue (server/trainr_server/drills.py)."""
    if parent is None:
        parent = http("POST", f"{api}/api/sessions", {"case_id": "depression_risk"})["id"]
        print("interview", parent)
        await converse(http("POST", f"{api}/api/sessions/{parent}/connect"), WEAK)
        await asyncio.sleep(3)  # the agent's last posts
        http("POST", f"{api}/api/sessions/{parent}/end-interview")
        http("PUT", f"{api}/api/sessions/{parent}/note", {"sections": {"hpc": "Low mood."}})
        http("POST", f"{api}/api/sessions/{parent}/submit")
    moments = http("GET", f"{api}/api/sessions/{parent}/moments")
    assert moments["enabled"], moments["reason"]
    m = next((m for m in moments["moments"] if m["cue"] == "C2"), None)
    assert m is not None, f"no risk-cue Moment: {[x['cue'] for x in moments['moments']]}"
    print(f"Moment {m['cue']} at {m['at_s']} s: {m['line']!r}; in the interview: {m['before']}")
    d = http("POST", f"{api}/api/sessions/{parent}/drills", {"turn_id": m["turn_id"]})
    did = d["id"]
    print("drill", did)
    talk = await converse(http("POST", f"{api}/api/sessions/{did}/connect"), DRILL, over=OVER)
    http("POST", f"{api}/api/sessions/{did}/end-drill")
    res = None
    for _ in range(60):
        res = http("GET", f"{api}/api/sessions/{did}")["result"].get("drill")
        if res and res["checks"]["status"] != "running":
            break
        await asyncio.sleep(1)
    print("\nresult:", json.dumps(res, indent=1)[:3000])
    first = res["turns"][0]
    assert res["ok"], res["problems"]
    assert first["speaker"] == "patient" and not first["interrupted"], first
    assert m["line"].split()[-3:] == first["text"].split()[-3:], (m["line"], first["text"])
    assert not any(t["speaker"] == "student" and t["text"].strip().lower().startswith("sorry") for t in res["turns"]), \
        "speech over the opening line reached the patient"
    assert "F09" in res["after"]["opened"], res["after"]
    print(f"\nOK: opening {talk['opening_delay']:.2f}s after begin, F09 opened, interview {parent}, drill {did}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--snapshots", help="folder for a few avatar frames")
    ap.add_argument("--lines", type=int, default=len(LINES))
    ap.add_argument("--drill", action="store_true", help="a weak Interview, then a Drill at its risk cue")
    ap.add_argument("--parent", help="with --drill: an existing submitted Interview to drill")
    a = ap.parse_args()
    asyncio.run(drill(a.api, a.parent) if a.drill else main(a.api, a.snapshots, a.lines))
