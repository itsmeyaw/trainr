"""Hear the fillers in a conversation: replay a stretch of a live run with Jev picking each filler, as live.

Takes the student's and the patient's lines of a live run (live-runs/<run>/<style>/log.json), synthesises the student
with a British student voice and the patient with the case's voice (ElevenLabs, the live TTS model), and lays them
out with the agent's timing: Jev is asked when the student stops (the last two words not yet transcribed), the filler
starts FILLER_AT after the student stops, and the reply starts REPLY_S after the stop or GAP_S after the filler ends,
whichever is later. The reply's opening is trimmed after a clip as fillers.py does ([sighs], a repeated word). One
fillers.Fillers runs through the whole stretch, so `min_gap` and "not the same word twice" apply as live.

Writes out/filler-demo/<name>.mp3 and <name>.json (each turn: the filler, Jev's top odds, when each part starts).

Run from agent/ with ELEVENLABS_API_KEY and TYPESAFE_API_KEY set:
  uv run python ../scripts/filler_demo.py jordan-1129-jev/s05_closed 4-11,18-25 closed --title "Symptoms"
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
import wave
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from typesafe_sdk import AsyncTypeSafeClient  # noqa: E402

from trainr_agent import controller, fillers  # noqa: E402

SR = 24000
STUDENT_VOICE = "Xb7hH8MSUJpSbSDYk0k2"  # ElevenLabs premade "Alice", British, as scripts/agent_smoke.py
TTS_MODEL = "eleven_v4_turbo"  # the live patient's (agent/trainr_agent/main.py)
LIVE_OFFSET_DB = 2.7  # the live voice reaches the student this much louder than raw pcm (scripts/filler_clips.py)
FILLER_AT = 0.45  # s after the student stops: when live clips start (agent log `after_stop_ms`, 2026-11-29)
NEXT_S = 0.9  # s between the patient's reply and the student's next turn
CACHE = ROOT / "out" / "filler-demo" / "tts-cache"


def tts(voice: str, text: str) -> np.ndarray:
    key = hashlib.sha1(f"{voice}|{TTS_MODEL}|{text}".encode()).hexdigest()
    path = CACHE / f"{key}.pcm"
    if not path.exists():
        req = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=pcm_{SR}", method="POST",
            data=json.dumps({"text": text, "model_id": TTS_MODEL}).encode(),
            headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            CACHE.mkdir(parents=True, exist_ok=True)
            path.write_bytes(r.read())
    x = np.frombuffer(path.read_bytes(), dtype=np.int16).astype(np.float32) / 32768
    return trim(x) * 10 ** (LIVE_OFFSET_DB / 20)


def trim(x: np.ndarray, floor_db: float = -45) -> np.ndarray:
    """Drop the silence TTS leaves around speech, so the gaps are ours."""
    w = SR // 100
    rms = np.array([np.sqrt(np.mean(x[i:i + w] ** 2)) for i in range(0, max(len(x) - w, 1), w)])
    on = np.nonzero(rms > 10 ** (floor_db / 20))[0]
    return x[max(0, on[0] * w - w):(on[-1] + 2) * w] if len(on) else x[:0]


def rows_of(spec: str) -> list[int]:
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


async def one_chunk(text: str):
    yield text


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", help="live-runs/<run>/<style>, e.g. jordan-1129-jev/s05_closed")
    ap.add_argument("rows", help="row numbers of log.json, e.g. 1-5 or 4-11,18-25")
    ap.add_argument("name")
    ap.add_argument("--case", default="depression_risk")
    ap.add_argument("--title", default="")
    a = ap.parse_args()
    log = json.loads((ROOT / "live-runs" / a.run / "log.json").read_text())["rows"]
    case = yaml.safe_load((ROOT / "scenarios" / "cases" / f"{a.case}.yaml").read_text())
    voice = case["patient_agent"]["voice_id"]
    track, turns, t = [], [], 0.5
    async with AsyncTypeSafeClient() as client:
        f = fillers.load(a.case, env={"PATIENT_FILLERS": "1"}, client=client)
        state = controller.State()
        for i in rows_of(a.rows):
            row = log[i]
            before = log[i - 1].get("patient", "") if i else ""
            student, reply = row["student"], row.get("patient", "")
            heard = " ".join(student.split()[:-2])  # Jev is asked before the last words are transcribed
            d = await client.system_one(model=fillers.MODEL, questions={**controller.questions(), "filler": f.question()},
                                        state=f'Psychiatric consultation. The patient last said: "{fillers._TAGS.sub("", before).strip()}"'
                                              f'\nThe student now says: "{heard}"')
            answer = dict(d.choices["filler"].probabilities)
            labels = {k: x.noul for k, x in d.nouls.items()}
            m = f.moment(case, state, None, labels, student)
            room = fillers.REPLY_S - FILLER_AT
            clip = f.pick(m, answer, room)
            kind = clip.kind if clip else None
            f.played, f._said = bool(clip), clip.says if clip else ""
            said = "".join([c async for c in f.after_clip(one_chunk(reply))]).strip() if reply else ""

            s_audio = tts(STUDENT_VOICE, student)
            track.append((t, s_audio))
            stop = t + len(s_audio) / SR
            entry = {"row": i, "student": student, "student_at": round(t, 2), "reply": said, "reply_raw": reply,
                     "jev": dict(sorted(((k, round(v, 2)) for k, v in answer.items()), key=lambda x: -x[1])[:3]),
                     "played_kind": kind, "filler": None, "filler_kind": None, "filler_at": None}
            reply_at = stop + fillers.REPLY_S
            if clip:
                c = np.frombuffer(clip.pcm, dtype=np.int16).astype(np.float32) / 32768
                track.append((stop + FILLER_AT, c))
                reply_at = max(reply_at, stop + FILLER_AT + len(c) / SR + fillers.GAP_S)
                entry.update(filler=clip.id, filler_kind=clip.kind, filler_says=clip.says, filler_at=round(stop + FILLER_AT, 2))
            if said:
                p_audio = tts(voice, said)
                track.append((reply_at, p_audio))
                entry["reply_at"] = round(reply_at, 2)
                t = reply_at + len(p_audio) / SR + NEXT_S
            else:
                t = reply_at + NEXT_S
            turns.append(entry)
            print(f"{i:2d} {entry['filler'] or '-':12s} played {kind or '-':9s} {entry['jev']} | {student[:60]!r}", flush=True)
    mix = np.zeros(int((t + 0.5) * SR), dtype=np.float32)
    for at, x in track:
        a0 = int(at * SR)
        mix[a0:a0 + len(x)] += x[:len(mix) - a0]
    out = ROOT / "out" / "filler-demo"
    out.mkdir(parents=True, exist_ok=True)
    wav = out / f"{a.name}.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-b:a", "96k", str(out / f"{a.name}.mp3")],
                   check=True)
    wav.unlink()
    (out / f"{a.name}.json").write_text(json.dumps({"title": a.title or a.name, "run": a.run, "rows": a.rows,
                                                    "seconds": round(t, 1), "turns": turns}, indent=1))
    print(f"{out / a.name}.mp3  {t:.0f} s")


if __name__ == "__main__":
    asyncio.run(main())
