"""Local UI server: serves ui/ and passes /api/* to a trainr server, so the pages call it on the same origin as they
will behind Caddy.

    python3 ui/server.py                                 # then open http://localhost:8766/
    TRAINR_API=http://localhost:8200 python3 ui/server.py

Without ?session=<id> the pages run on example data and need no trainr server. With one, they read and write that
Session through the API (docker compose up, see the README).
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

UI = Path(__file__).resolve().parent
WEB = UI.parent / "web"
# The live call uses web/'s photo figure and sounds as they are, at the same paths as Caddyfile.ui serves them.
SHARED = {"/lib/avatar/": WEB / "src/lib/avatar", "/avatar/": WEB / "public/avatar", "/sounds/": WEB / "public/sounds"}
PORT = int(os.environ.get("PORT", 8766))
API = os.environ.get("TRAINR_API", "http://localhost:8000").rstrip("/")
PASS_HEADERS = ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges", "Cache-Control")


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(UI), **kw)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path.startswith("/api/"):
            return self._proxy("GET")
        if url.path.endswith(".mp4") and self.headers.get("Range"):
            return self._range(UI / url.path.lstrip("/"))
        return super().do_GET()

    def translate_path(self, path):
        clean = urlparse(path).path
        for prefix, root in SHARED.items():
            if clean.startswith(prefix):
                f = (root / clean[len(prefix):]).resolve()
                return str(f) if f.is_relative_to(root.resolve()) else str(root / "missing")
        return super().translate_path(path)

    def guess_type(self, path):
        return "text/javascript" if str(path).endswith((".js", ".mjs")) else super().guess_type(path)

    def do_POST(self):
        return self._proxy("POST")

    def do_PUT(self):
        return self._proxy("PUT")

    def _proxy(self, method: str):
        if not urlparse(self.path).path.startswith("/api/"):
            return self.send_error(404)
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else None
        headers = {k: v for k, v in self.headers.items() if k in ("Content-Type", "Range")}
        req = urllib.request.Request(API + self.path, data=body, method=method, headers=headers)
        try:
            res = urllib.request.urlopen(req, timeout=120)
        except urllib.error.HTTPError as e:
            res = e
        except OSError as e:
            return self._json(502, json.dumps({"detail": f"trainr server at {API} not reachable: {e}"}))
        data = res.read()
        self.send_response(res.status)
        for k in PASS_HEADERS:
            if k != "Content-Length" and res.headers.get(k):
                self.send_header(k, res.headers[k])
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _range(self, path: Path):
        """Byte ranges for the example recording, so the video can jump to a moment."""
        if not path.resolve().is_relative_to(UI) or not path.is_file():
            return self.send_error(404)
        size = path.stat().st_size
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers["Range"])
        if not m or not (m[1] or m[2]):
            return self.send_error(416)
        start, end = (int(m[1]), int(m[2] or size - 1)) if m[1] else (max(0, size - int(m[2])), size - 1)
        end = min(end, size - 1)
        if start > end:
            return self.send_error(416)
        self.send_response(206)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with path.open("rb") as f:
            f.seek(start)
            left = end - start + 1
            while left and (chunk := f.read(min(left, 1 << 20))):
                self.wfile.write(chunk)
                left -= len(chunk)

    def _json(self, status: int, raw: str):
        data = raw.encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as e:
        if e.errno not in (48, 98):  # address already in use (macOS / Linux)
            raise
        raise SystemExit(
            f"Port {PORT} is already in use, so trainr is probably running already: open http://localhost:{PORT}/\n"
            f"To restart it, stop the old one first:  kill $(lsof -ti tcp:{PORT})"
        )
    print(f"trainr UI on http://localhost:{PORT}/ (API: {API})")
    server.serve_forever()
