"""Replay a stored Interview into a test stack: a new Session that looks as if its Interview has just ended, with the
same recording, client log, turns and note. Lets the worker's grading be tried without a human. Dev tool.

The source is read only: the raw capture under --from-data and the rows in the source database container (psql in a
read-only transaction). The copy goes to --to-data and the database in DATABASE_URL, never the source's.

    DATABASE_URL=postgresql+psycopg://trainr:trainr@localhost:<test db port>/trainr DATA_DIR=<test data dir> \\
        server/.venv/bin/python scripts/replay_session.py d7b783b65e5cd63eabdf5a1a [--loop 3] [--submit]

--loop N repeats the recording N times (one slice), for timing a longer Interview; the turns cover the first copy only.
Prints the new Session id.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from trainr_server import db as store  # noqa: E402  (reads DATABASE_URL and DATA_DIR)
from trainr_server.db import Session, Turn, now  # noqa: E402


def source_rows(container: str, sid: str) -> tuple[dict, list[dict]]:
    def q(sql: str):
        out = subprocess.run(["docker", "exec", container, "psql", "-U", "trainr", "-d", "trainr", "-At", "-c",
                              f"set default_transaction_read_only=on; {sql}"], check=True, capture_output=True, text=True)
        return json.loads("".join(out.stdout.strip().splitlines()[1:]) or "null")  # line 1 is psql's "SET"
    s = q(f"select row_to_json(s) from sessions s where id = '{sid}'")
    if s is None:
        sys.exit(f"no session {sid} in {container}")
    turns = q(f"select coalesce(json_agg(t order by t.id), '[]') from turns t where session_id = '{sid}'")
    return s, turns


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("sid")
    p.add_argument("--from-container", default="trainr-db-1")
    p.add_argument("--from-data", type=Path, default=Path("data/app"))  # compose.yaml mounts ./data/app
    p.add_argument("--loop", type=int, default=1)
    p.add_argument("--submit", action="store_true", help="also submit the Record, as the old worker needs")
    a = p.parse_args()

    src, turns = source_rows(a.from_container, a.sid)
    new = secrets.token_hex(12)
    raw_from, raw_to = a.from_data / "raw" / a.sid, Path(os.environ["DATA_DIR"]) / "raw" / new
    raw_to.mkdir(parents=True)
    shutil.copy(raw_from / "client_log.json", raw_to / "client_log.json")
    if a.loop > 1:
        (raw_to / "parts").mkdir()
        joined = raw_to / "src.webm"
        with open(joined, "wb") as f:
            for part in sorted((raw_from / "parts").glob("*.webm")):
                f.write(part.read_bytes())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", str(a.loop - 1), "-i", str(joined), "-c", "copy",
                        str(raw_to / "parts" / "00000.webm")], check=True)
        joined.unlink()
        parts = 1
    else:
        shutil.copytree(raw_from / "parts", raw_to / "parts")
        parts = src["recording_parts"]

    store.init()
    t = now()
    with store.SessionLocal() as db, db.begin():
        db.add(Session(id=new, case_id=src["case_id"], status="submitted" if a.submit else "note", created_at=t,
                       interview_started_at=datetime.fromisoformat(src["interview_started_at"]), interview_ended_at=t,
                       submitted_at=t if a.submit else None, recording_parts=parts, begin_received=src["begin_received"],
                       state=src["state"] or {}, note=src["note"] or {}, result={}))
        db.flush()
        for x in turns:
            db.add(Turn(session_id=new, **{k: x[k] for k in ("speaker", "text", "played_text", "t_start", "t_end",
                                                               "interrupted", "cues", "labels", "revealed", "metrics")}))
    print(new)


if __name__ == "__main__":
    main()
