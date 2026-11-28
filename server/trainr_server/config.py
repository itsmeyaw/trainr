"""Settings, read once from the environment (docker compose passes .env)."""

from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("DATA_DIR", REPO / "data" / "app"))  # raw/<id>/ uploads, sessions/<id>/ trainr session folders
CASES = Path(os.environ.get("CASES_DIR", REPO / "scenarios" / "cases"))
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg://trainr:trainr@localhost:5432/trainr")
WEB_ORIGINS = [o.strip() for o in os.environ.get("WEB_ORIGIN", "http://localhost:3000").split(",") if o.strip()]
INTERNAL_TOKEN = os.environ.get("INTERNAL_TOKEN", "")  # shared with the agent, which posts the turns it hears and speaks
LIVEKIT_URL = os.environ.get("LIVEKIT_URL", "")
LIVEKIT_API_KEY = os.environ.get("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET", "")
AGENT_NAME = os.environ.get("AGENT_NAME", "trainr-patient")
JUDGE_MODEL = os.environ.get("RECORD_JUDGE_MODEL", "us.anthropic.claude-sonnet-5-5")
