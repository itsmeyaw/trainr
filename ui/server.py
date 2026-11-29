"""Local UI server: serves ui/ and scores a submitted diagnosis form with ground_truth.form_check.

    uv run python ui/server.py            # then open http://localhost:8766/

POST /api/score?case=case_001  body = schema.DiagnosisForm JSON  ->  review JSON (score, parts, feedback).
GET  /api/communication?case=case_001  ->  the newest trainr report.json for the case from data/sessions/,
     or ui/communication_example.json (marked "example": true) while no session has been scored.
The conversation is not wired up yet, so revealed_facts is None (no "you guessed it" penalty).
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from pydantic import ValidationError

from ground_truth.form_check import CODE_LABELS, POINTS, check_form
from ground_truth.icd10_rules import rule_for_code
from ground_truth.schema import DiagnosisForm, load_case

UI = Path(__file__).resolve().parent
SESSIONS = UI.parent / "data" / "sessions"
CASES = UI.parent / "scenarios" / "ground_truth"
PORT = 8766
SAFE = re.compile(r"^case_\d{3}$")

PART_LABELS = {
    "diagnosis": "Diagnosis", "criteria": "Criteria", "differentials": "Differentials", "risk": "Risk",
    "psychopathology": "Mental status", "diagnostics": "Further diagnostics", "treatment": "Treatment",
}
# feedback line prefix -> part, so the review can group the lines
PREFIX_PART = [
    ("Diagnosis", "diagnosis"), ("Your ticked criteria", "criteria"), ("Missed criterion", "criteria"),
    ("Not present", "criteria"), ("Correct, but", "criteria"), ("You marked", "criteria"),
    ("Differential", "differentials"), ("You ruled out", "differentials"), ("Risk", "risk"),
    ("Psychopathology", "psychopathology"), ("Diagnostics", "diagnostics"),
    ("Treatment", "treatment"), ("Setting", "treatment"),
]


def part_of(line: str) -> str:
    return next((p for pre, p in PREFIX_PART if line.startswith(pre)), "other")


def review(case_id: str, form_json: dict) -> dict:
    case = load_case(CASES / f"{case_id}.json")
    form = DiagnosisForm.model_validate(form_json)
    r = check_form(case, form)
    rule = rule_for_code(case.diagnosis.icd10)
    label = lambda cid: rule.criterion(cid).label if rule else cid  # noqa: E731
    return {
        **asdict(r),
        "case_id": case_id,
        "truth": {"icd10": case.diagnosis.icd10, "label": case.diagnosis.label},
        "given": {"icd10": form.icd10, "label": CODE_LABELS.get(form.icd10, "")},
        "parts": [{"id": k, "label": PART_LABELS[k], "points": r.points[k], "max": r.max_points[k]}
                  for k in POINTS if k in r.points],
        "criteria_labels": {cid: label(cid) for cid in r.criteria_correct + r.criteria_missed + r.criteria_false},
        "feedback_by_part": [{"part": part_of(line), "text": line} for line in r.feedback],
    }


def communication(case_id: str) -> dict:
    """Communication half of the review: the trainr scorer's report (rubric levels 1-5, grade A-E)."""
    reports = sorted(SESSIONS.glob("*/report.json"), key=lambda p: p.stat().st_mtime, reverse=True) if SESSIONS.exists() else []
    for path in reports:
        rep = json.loads(path.read_text())
        if case_id in (rep.get("scenario"), rep.get("case_id")) or rep.get("session", "").startswith(case_id):
            return rep | {"example": False}
    return json.loads((UI / "communication_example.json").read_text())


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(UI), **kw)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path.endswith(".mp4") and self.headers.get("Range"):
            return self._range(UI / url.path.lstrip("/"))
        if url.path != "/api/communication":
            return super().do_GET()
        case_id = parse_qs(url.query).get("case", ["case_001"])[0]
        if not SAFE.match(case_id):
            return self._json(400, {"error": f"unknown case {case_id}"})
        return self._json(200, communication(case_id))

    def do_POST(self):
        url = urlparse(self.path)
        if url.path != "/api/score":
            return self.send_error(404)
        case_id = parse_qs(url.query).get("case", ["case_001"])[0]
        if not SAFE.match(case_id) or not (CASES / f"{case_id}.json").exists():
            return self._json(400, {"error": f"unknown case {case_id}"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            return self._json(200, review(case_id, body))
        except ValidationError as e:
            return self._json(422, {"error": "form does not match the schema", "details": e.errors(include_url=False)})
        except json.JSONDecodeError:
            return self._json(400, {"error": "body is not JSON"})

    def _range(self, path: Path):
        """Byte ranges for the review's recording, so the video can jump to a moment."""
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

    def _json(self, status: int, data: dict):
        raw = json.dumps(data, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as e:
        if e.errno != 48 and e.errno != 98:  # address already in use (macOS / Linux)
            raise
        raise SystemExit(
            f"Port {PORT} is already in use, so trainr is probably running already: open http://localhost:{PORT}/\n"
            f"To restart it, stop the old one first:  kill $(lsof -ti tcp:{PORT})"
        )
    print(f"trainr UI on http://localhost:{PORT}/")
    server.serve_forever()
