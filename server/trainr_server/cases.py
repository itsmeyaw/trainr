"""Case knowledge graphs (scenarios/cases/*.yaml) and the part of them a student may see."""

from __future__ import annotations

import re

import yaml

from . import config


def load(case_id: str) -> dict:
    p = config.CASES / f"{case_id}.yaml"
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", case_id) or not p.is_file():
        raise KeyError(case_id)
    return yaml.safe_load(p.read_text())


def playable() -> list[dict]:
    """Cases with a knowledge graph, which the live patient can play."""
    out = []
    for p in sorted(config.CASES.glob("*.yaml")):
        c = yaml.safe_load(p.read_text())
        if c.get("facts"):
            out.append(public(c))
    return out


def public(case: dict) -> dict:
    """Door note and chart header: no facts, cues or hidden concerns."""
    return {k: case.get(k) for k in ("id", "title", "identity", "referral", "encounter")}
