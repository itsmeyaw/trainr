"""End-to-end check of the recording kit with fake media: LiveKit dev server + kit server + scripted patient + headless
Chrome (camera and microphone fed from a synthetic session), then `trainr ingest` and `trainr score`.

    uv run --group kit python kit/selftest.py [--from data/sessions/smoke-depression-weak] [--script smoke-depression-weak]

Needs `livekit-server` (brew install livekit) and Google Chrome. This checks the plumbing (capture, logs, clock mapping,
ingest, scoring); the fake student does not react to the patient, so conversational timing is not realistic.
"""

from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def wait_port(port: int, timeout: float = 20) -> None:
    t = time.time()
    while time.time() - t < timeout:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.2)
    raise TimeoutError(f"port {port} did not open")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", default="data/sessions/smoke-depression-weak")
    ap.add_argument("--script", default="smoke-depression-weak")
    ap.add_argument("--session", default="selftest")
    a = ap.parse_args()
    src = ROOT / a.src
    work = ROOT / "data" / "selftest"
    work.mkdir(parents=True, exist_ok=True)
    fake_v, fake_a = work / "fake.mjpeg", work / "fake.wav"
    ff = ["ffmpeg", "-v", "error", "-y", "-i", str(src / "student.mp4")]
    subprocess.run(ff + ["-vf", "scale=1280:720,fps=30", "-q:v", "6", str(fake_v)], check=True)
    subprocess.run(ff + ["-vn", "-ac", "1", "-ar", "48000", str(fake_a)], check=True)
    raw = ROOT / "data" / "raw" / a.session
    if raw.exists():
        for f in raw.iterdir():
            f.unlink()

    procs = []
    try:
        procs.append(subprocess.Popen(["livekit-server", "--dev", "--bind", "127.0.0.1"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        wait_port(7880)
        procs.append(subprocess.Popen([sys.executable, str(ROOT / "kit" / "server.py")], stdout=subprocess.DEVNULL))
        wait_port(8765)
        procs.append(subprocess.Popen([sys.executable, str(ROOT / "kit" / "patient.py"), "--room", a.session,
                                       "--script", str(ROOT / "scenarios" / "scripts" / f"{a.script}.yaml"), "--out", str(raw)]))
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True, args=[
                "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                f"--use-file-for-fake-video-capture={fake_v}", f"--use-file-for-fake-audio-capture={fake_a}%noloop",
                "--autoplay-policy=no-user-gesture-required"])
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on("console", lambda m: m.type in ("error", "warning") and print("[page]", m.text))
            page.goto(f"http://localhost:8765/?session={a.session}&script={a.script}&auto=1")
            page.wait_for_function("document.title === 'trainr — uploaded'", timeout=300_000)
            browser.close()
        procs[2].wait(timeout=60)
    finally:
        for pr in procs:
            if pr.poll() is None:
                pr.terminate()
    out = ROOT / "data" / "sessions" / f"kit-{a.session}"
    subprocess.run([sys.executable, "-m", "trainr.cli", "ingest", str(raw), str(out), "--case",
                    json.loads((raw / "client_log.json").read_text()).get("case", "depression_risk")], check=True)
    log = json.loads((out / "patient_log.json").read_text())
    print("patient utterances:", len(log["utterances"]), "snap offsets ms:", [u["snap_ms"] for u in log["utterances"]])
    subprocess.run([sys.executable, "-m", "trainr.cli", "score", str(out)], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
