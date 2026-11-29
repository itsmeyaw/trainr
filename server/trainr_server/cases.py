"""Case knowledge graphs (scenarios/cases/*.yaml) and the part of them a student may see."""

from __future__ import annotations

import re

import yaml

from . import config


def path(case_id: str):
    """The case file: the repo's cases first, then published generated ones (DATA_DIR/cases)."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", case_id):
        return None
    return next((p for p in (config.CASES / f"{case_id}.yaml", config.GENERATED / f"{case_id}.yaml") if p.is_file()), None)


def load(case_id: str) -> dict:
    p = path(case_id)
    if p is None:
        raise KeyError(case_id)
    return yaml.safe_load(p.read_text())


def playable() -> list[dict]:
    """Cases with a knowledge graph, which the live patient can play."""
    out = []
    for p in sorted(config.CASES.glob("*.yaml")) + sorted(config.GENERATED.glob("*.yaml")):
        c = yaml.safe_load(p.read_text())
        if c.get("facts"):
            out.append(public(c))
    return out


def public(case: dict) -> dict:
    """Door note and chart header: no facts, cues or hidden concerns."""
    out = {k: case.get(k) for k in ("id", "identity", "referral", "door_note")}
    out["label"] = case.get("card_label")  # tells apart two Cases with the same patient; the manner, never a finding
    out["generated"] = bool(case.get("generated"))
    out["portrait"] = f"/api/cases/{case['id']}/portrait" if portrait(case) else None
    agent = case.get("patient_agent") or {}
    # The photo figure: frames served by the web app, and the signal values that move it (numbers, not findings).
    out["avatar"] = ({"frames": f"/avatar/{agent['avatar_frames']}/", "signals": agent.get("avatar_signals") or {},
                      "habits": agent.get("avatar_habits") or {}}
                     if agent.get("avatar_frames") else None)
    return out


def portrait(case: dict):
    """The patient's picture for a voice-only call, if the case has one inside scenarios/."""
    rel = (case.get("patient_agent") or {}).get("portrait")
    if not rel:
        return None
    root = config.CASES.parent.resolve()
    p = (root / rel).resolve()
    return p if p.is_relative_to(root) and p.is_file() else None
