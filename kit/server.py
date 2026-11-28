"""Local recording-kit server: serves the student page, issues LiveKit tokens and stores uploads.

    uv run --group kit python kit/server.py          # then open http://localhost:8765/?session=demo&script=depression_risk-strong

Uploads land in data/raw/<session>/. Convert them with: uv run trainr ingest data/raw/<session> data/sessions/<session> --case <case_id>
"""

from __future__ import annotations

import json
import os
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import yaml
from livekit import api

ROOT = Path(__file__).resolve().parents[1]
WEB = Path(__file__).with_name("web")
RAW = ROOT / "data" / "raw"
SAFE = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


def directions(line: dict) -> list[str]:
    """Stage directions for the student actor, from the script's planted behaviours."""
    d = []
    if line.get("interrupt"):
        d.append(f"start about {line['interrupt']} s before the patient finishes")
    if float(line.get("gap", 0)) >= 2:
        d.append(f"pause {line['gap']} s before answering")
    if float(line.get("rate", 1)) >= 1.25:
        d.append("speak fast")
    if float(line.get("gain_db", 0)) >= 6:
        d.append("raise your voice")
    for p in line.get("nv", []):
        what = {"gaze_down": "look down at your notes", "smile": "smile", "lean_in": "lean toward the camera"}[p["type"]]
        d.append(f"{what} for {p['dur']} s")
    return d


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(WEB), **kw)

    def _json(self, obj, code: int = 200) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/api/token":
            room, ident = q.get("room", ""), q.get("identity", "student")
            if not (SAFE.match(room) and SAFE.match(ident)):
                return self._json({"error": "bad room or identity"}, 400)
            tok = (api.AccessToken(os.environ.get("LIVEKIT_API_KEY", "devkey"), os.environ.get("LIVEKIT_API_SECRET", "secret"))
                   .with_identity(ident).with_name(ident)
                   .with_grants(api.VideoGrants(room_join=True, room=room, can_publish=True, can_subscribe=True, can_publish_data=True))
                   .to_jwt())
            return self._json({"url": os.environ.get("LIVEKIT_URL", "ws://localhost:7880"), "token": tok})
        if u.path == "/api/script":
            name = q.get("name", "")
            p = ROOT / "scenarios" / "scripts" / f"{name}.yaml"
            if not SAFE.match(name) or not p.exists():
                return self._json({"lines": []})
            s = yaml.safe_load(p.read_text())
            lines = [{"who": "student" if "student" in ln else "patient", "text": ln.get("student") or ln.get("patient"),
                      "directions": directions(ln)} for ln in s["lines"]]
            return self._json({"case": s["case"], "lines": lines})
        return super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path != "/api/upload" or not SAFE.match(q.get("session", "")) or not SAFE.match(q.get("name", "")):
            return self._json({"error": "bad upload"}, 400)
        d = RAW / q["session"]
        d.mkdir(parents=True, exist_ok=True)
        n = int(self.headers.get("Content-Length", 0))
        with open(d / q["name"], "wb") as f:
            while n > 0:
                chunk = self.rfile.read(min(n, 1 << 20))
                if not chunk:
                    break
                f.write(chunk)
                n -= len(chunk)
        self._json({"saved": str(d / q["name"])})


def main() -> None:
    port = int(os.environ.get("KIT_PORT", 8765))
    print(f"recording kit on http://localhost:{port}/  (LiveKit {os.environ.get('LIVEKIT_URL', 'ws://localhost:7880')})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
