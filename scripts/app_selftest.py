"""End-to-end check of the web app with fake media: headless Chrome joins as the Student (camera and microphone fed
from files), talks to the live Patient, writes a short Record, submits it and waits for both grades.

    docker compose up -d
    .venv/bin/python scripts/app_selftest.py --audio student.wav --video data/selftest/fake.mjpeg

The microphone file should hold a few student lines with long gaps; Chrome loops it. Needs Google Chrome and
Playwright (uv sync --group kit). Costs a few cents of API calls; screenshots go to --out.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

NOTE = {
    "History of presenting complaint": "Eight weeks of low mood most of the day since being made redundant ten weeks "
                                       "ago. Stopped football. Wakes at 4 am. Feels a burden to his sister.",
    "Alcohol and substance use": "Three or four cans of lager most nights for a month, about 20 units a week.",
    "Thoughts of suicide or self-harm": "Passive thoughts that it would be easier not to wake up, twice a week, no plan.",
    "Protective factors": "Sister Emma nearby, his dog Biscuit.",
    "Formulation: predisposing, precipitating, perpetuating and protective factors":
        "Moderate depressive episode precipitated by redundancy, kept going by isolation and drinking; sister and dog protect.",
    "Diagnosis (ICD-10)": "F32.1 Moderate depressive episode",
    "Management plan, including a safety plan and follow-up": "Safety plan: call sister or 111. Talking therapies. Review in 2 weeks.",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", default="http://localhost:3000")
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--audio", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--seconds", type=int, default=90, help="how long the Interview runs after calibration")
    ap.add_argument("--out", default="data/app-selftest")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True, args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
            f"--use-file-for-fake-video-capture={Path(a.video).resolve()}",
            f"--use-file-for-fake-audio-capture={Path(a.audio).resolve()}", "--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda m: m.type == "error" and print("[page]", m.text))
        page.goto(a.web)
        page.get_by_role("button", name="Start the Interview").first.click()
        page.get_by_role("button", name="Continue to camera check").click()
        page.get_by_text("I am wearing wired headphones").click()
        page.get_by_role("button", name="Join the Interview").click()
        page.get_by_text("Interview in progress").wait_for(timeout=90_000)
        sid = page.url.rstrip("/").split("/")[-1]
        print("session", sid)
        page.wait_for_timeout(8_000)
        page.screenshot(path=out / "1-interview.png")
        page.wait_for_timeout(a.seconds * 1000)
        page.screenshot(path=out / "2-interview-later.png")
        page.get_by_role("button", name="End the Interview").click()
        page.get_by_role("heading", name="Assessment note").wait_for(timeout=300_000)
        nav = page.get_by_role("navigation", name="Note sections")
        nav.get_by_role("button").first.wait_for()  # the sections appear once the note form has loaded
        for section in nav.get_by_role("button").all():
            section.click()  # the note shows one section at a time
            for label, text in NOTE.items():
                field = page.get_by_label(label, exact=True)
                if field.count():
                    field.fill(text)
            code = page.get_by_label("ICD-10 code")
            if code.count():
                code.fill("F32.1")
        page.wait_for_timeout(2_000)  # autosave
        page.screenshot(path=out / "3-note.png", full_page=True)
        page.get_by_role("button", name="Submit note").first.click()
        page.get_by_role("alertdialog").get_by_role("button", name=re.compile("^Submit")).click()
        t = time.time()
        page.get_by_role("heading", name="Report").wait_for(timeout=1_800_000)
        print(f"graded in {time.time() - t:.0f} s")
        page.screenshot(path=out / "4-report.png", full_page=True)
        page.get_by_role("tab", name="Assessment note").click()
        page.wait_for_timeout(1_000)
        page.screenshot(path=out / "5-report-record.png", full_page=True)
        browser.close()
    with urllib.request.urlopen(f"{a.api}/api/sessions/{sid}") as r:
        s = json.loads(r.read())
    iv, rc = s["result"].get("interview", {}), s["result"].get("record", {})
    print("status", s["status"], "| interview", iv.get("grade"), iv.get("overall"), iv.get("error", "")[:300],
          "| record", rc.get("grade"), rc.get("overall"), rc.get("error", "")[:300])


if __name__ == "__main__":
    main()
