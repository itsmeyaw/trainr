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


def public(case: dict, reveal: bool = False) -> dict:
    """Door note and chart header: no facts, cues or hidden concerns.

    The full title names what the Student should find, so before the note is submitted (reveal=False) it is the
    case's neutral public_title instead."""
    out = {k: case.get(k) for k in ("id", "title", "identity", "referral", "door_note")}
    if not reveal:
        out["title"] = case.get("public_title") or "New referral"
    out["portrait"] = f"/api/cases/{case['id']}/portrait" if portrait(case) else None
    return out


def portrait(case: dict):
    """The patient's picture for a voice-only call, if the case has one inside scenarios/."""
    rel = (case.get("patient_agent") or {}).get("portrait")
    if not rel:
        return None
    root = config.CASES.parent.resolve()
    p = (root / rel).resolve()
    return p if p.is_relative_to(root) and p.is_file() else None
