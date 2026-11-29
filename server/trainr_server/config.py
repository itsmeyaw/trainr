"""Settings, read once from the environment (docker compose passes .env)."""

from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("DATA_DIR", REPO / "data" / "app"))  # raw/<id>/ uploads, sessions/<id>/ trainr session folders
CASES = REPO / "scenarios" / "cases"
GENERATED = DATA / "cases"  # published generated cases (drafts/ holds those awaiting review); the agent reads it too
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg://trainr:trainr@localhost:5432/trainr")
WEB_ORIGIN = os.environ.get("WEB_ORIGIN", "http://localhost:3000")
INTERNAL_TOKEN = os.environ.get("INTERNAL_TOKEN", "")  # shared with the agent, which posts the turns it hears and speaks
LIVEKIT_URL = os.environ.get("LIVEKIT_URL", "")
LIVEKIT_API_KEY = os.environ.get("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET", "")
EARLY_INTERVIEW = os.environ.get("EARLY_INTERVIEW") == "1"  # grade the Interview while the Student writes the Record
AGENT_NAME = os.environ.get("AGENT_NAME", "trainr-patient")
DRILLS = os.environ.get("DRILLS", "") not in ("", "0")  # needs an agent that starts from a Drill's state (docs/adr/0010)
DRILL_SECONDS = int(os.environ.get("DRILL_SECONDS", "120"))
DRILL_LIMIT = int(os.environ.get("DRILL_LIMIT", "5"))  # Drills started per Interview
DRILL_CHECKS = os.environ.get("DRILL_CHECKS", "1") not in ("", "0")  # the cue checks on Bedrock, about 5 s
