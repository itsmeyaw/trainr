"""How long each step of grading a Session took, read from the times its files were written. Dev tool.

    DATA_DIR=data/app python3 scripts/time_grading.py <session id> [--graded-at ISO]

Times are seconds after the recording slices were joined (raw/<id>/student.webm). --graded-at (the Session's
graded_at) adds the Record grade, which writes no file; the old worker grades the Record after the Interview.
"""

from __future__ import annotations

import argparse
import os
from datetime import datetime
from pathlib import Path

STEPS = [  # (file, the step that ends when it is written)
    ("raw/{id}/patient_log.raw.json", "patient log written"),
    ("sessions/{id}/student.mp4", "ingest: video transcoded"),
    ("sessions/{id}/out/patient_channel.wav", "ingest: audio split"),
    ("sessions/{id}/manifest.json", "ingest: patient turns aligned"),
    ("sessions/{id}/out/student.wav", "score: student audio"),
    ("sessions/{id}/out/transcribe.json", "score: speech recognition"),
    ("sessions/{id}/out/track.npz", "score: face and gaze tracking"),
    ("sessions/{id}/out/timeline.json", "score: timeline"),
    ("sessions/{id}/out/judge-sonnet.json", "score: Judge"),
    ("sessions/{id}/out/report.html", "score: Report"),
]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("sid")
    p.add_argument("--graded-at", help="the Session's graded_at, ISO 8601")
    a = p.parse_args()
    data = Path(os.environ.get("DATA_DIR", "data/app"))
    t0 = (data / "raw" / a.sid / "student.webm").stat().st_mtime
    prev = t0
    rows = []
    for f, what in STEPS:
        path = data / f.format(id=a.sid)
        if path.exists():
            t = path.stat().st_mtime
            rows.append((what, t - prev, t - t0))
            prev = t
    if a.graded_at:
        t = datetime.fromisoformat(a.graded_at).timestamp()
        rows.append(("Record grade (after the Interview)", t - prev, t - t0))
    print(f"{'step':40} {'took':>7} {'total':>7}")
    for what, took, total in rows:
        print(f"{what:40} {took:7.1f} {total:7.1f}")


if __name__ == "__main__":
    main()
