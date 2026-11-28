"""Stage B: fixed rules turn verified checks into a 1–5 level per criterion, domain scores and an A–E grade."""

from __future__ import annotations

from pathlib import Path

import yaml

CREDIT = {"present": 1.0, "partial": 0.5, "absent": 0.0}
RUBRIC = Path(__file__).with_name("rubric.yaml")


def load_rubric(path: Path = RUBRIC) -> dict:
    return yaml.safe_load(path.read_text())


def applicable(crit: dict, case: dict, tl: dict) -> bool:
    """Scenario gating: `applies_if: {tags: [...]}` and/or `{cue_types: [...]}` (a cue of that type reached the student)."""
    cond = crit.get("applies_if") or {}
    if "tags" in cond and not set(cond["tags"]) & set(case.get("tags", [])):
        return False
    if "cue_types" in cond:
        types = {c["id"]: c.get("type", "emotional") for c in case.get("cues", [])}
        reached = {c for u in tl["utterances"] for c in u.get("cues", [])}
        if not any(types.get(c) in cond["cue_types"] for c in reached):
            return False
    return True


def level(f: float) -> int:
    """Fraction of possible credit → 1–5 (equal-width bins centred on 0, .25, .5, .75, 1)."""
    return 1 + sum(f >= b for b in (0.125, 0.375, 0.625, 0.875))


def _fraction(results: list[dict], weights: dict[str, float], positive: dict[str, bool]) -> tuple[float | None, float, float]:
    """(fraction of credit, counted positive weight, total positive weight).

    Positive checks earn their credit; a check to avoid that happened subtracts its credit; avoiding it earns nothing
    extra (on the scripted set this matched the level anchors better than counting avoided checks as credit:
    exact 0.92 vs 0.84 at equal stability, docs/results.md).
    """
    pos_total = sum(weights[r["check"]] for r in results if positive[r["check"]])
    pos = [r for r in results if positive[r["check"]] and r["status"] in CREDIT]
    neg = [r for r in results if not positive[r["check"]] and r["status"] in CREDIT]
    counted = sum(weights[r["check"]] for r in pos)
    if counted == 0:
        return None, 0.0, pos_total
    gain = sum(weights[r["check"]] * CREDIT[r["status"]] for r in pos)
    loss = sum(weights[r["check"]] * CREDIT[r["status"]] for r in neg)
    return max(0.0, min(1.0, (gain - loss) / counted)), counted, pos_total


def score_criterion(crit: dict, results: list[dict]) -> dict:
    # Checks to avoid weigh half by default: one such check flipping between partial and present must not
    # outweigh all positive checks (it caused the only 2-level swings across reruns, docs/results.md).
    weights = {i["id"]: float(i.get("weight", 0.5 if i.get("polarity", 1) < 0 else 1.0)) for i in crit["indicators"]}
    positive = {i["id"]: i.get("polarity", 1) > 0 for i in crit["indicators"]}
    units = sorted({r["unit"] for r in results if r["unit"] != "interview"})
    shared = [r for r in results if r["unit"] == "interview"]
    groups = [[r for r in results if r["unit"] == u] + shared for u in units] if units else [results]
    fracs, short, unverified = [], 0, any(r["status"] == "unverified" for r in results)
    for g in groups:
        f, counted, total = _fraction(g, weights, positive)
        if f is None or counted < 0.5 * total:
            short += 1
        else:
            fracs.append(f)
    out = {"id": crit["id"], "name": crit["name"], "domain": crit["domain"], "beta": crit.get("status") == "beta",
           "safety_critical": bool(crit.get("safety_critical")), "results": results, "units": units}
    if not results:
        return {**out, "state": "not_applicable", "level": None, "reason": "No opportunity in this interview."}
    if not fracs or short * 2 > len(groups):
        state = "insufficient_evidence" if unverified or any(r["status"] != "not_observable" for r in results) else "not_applicable"
        return {**out, "state": state, "level": None}
    f = sum(fracs) / len(fracs)
    return {**out, "state": "scored", "fraction": round(f, 2), "level": level(f), "anchor": _anchor(crit, level(f))}


def _anchor(crit: dict, lvl: int) -> str:
    a = {int(k): v for k, v in crit["anchors"].items()}
    if lvl in a:
        return a[lvl]
    return f"Between level {lvl - 1} (“{a.get(lvl - 1, '')}”) and level {lvl + 1} (“{a.get(lvl + 1, '')}”)"


def score(rubric: dict, judged: dict, ruled: dict, case: dict | None = None, tl: dict | None = None) -> dict:
    crits = []
    for crit in rubric["criteria"]:
        if case is not None and tl is not None and not applicable(crit, case, tl):
            crits.append({"id": crit["id"], "name": crit["name"], "domain": crit["domain"], "beta": crit.get("status") == "beta",
                          "safety_critical": bool(crit.get("safety_critical")), "results": [], "units": [],
                          "state": "not_applicable", "level": None, "weight": float(crit.get("weight", 1.0)), "next_step": None})
            continue
        res = [dict(r) for r in judged.get(crit["id"], {}).get("results", [])]
        pos = {i["id"]: i.get("polarity", 1) > 0 for i in crit["indicators"]}
        for r in res:
            r["positive"] = pos.get(r["check"], True)
        res += ruled.get(crit["id"], [])
        c = score_criterion(crit, res)
        c["weight"] = float(crit.get("weight", 1.0))
        c["next_step"] = next_step(crit, res) if c["state"] == "scored" and c["level"] < 5 else None
        crits.append(c)
    domains = []
    for d in rubric["domains"]:
        cs = [c for c in crits if c["domain"] == d["id"] and c["state"] == "scored"]
        w = sum(c["weight"] for c in cs)
        domains.append({"id": d["id"], "name": d["name"], "weight": d["weight"],
                        "score": round(sum(c["level"] * c["weight"] for c in cs) / w, 2) if w else None,
                        "criteria": [c["id"] for c in crits if c["domain"] == d["id"]]})
    scored = [d for d in domains if d["score"] is not None]
    w = sum(d["weight"] for d in scored)
    overall = round(sum(d["score"] * d["weight"] for d in scored) / w, 2) if w else None
    applicable_c = [c for c in crits if c["state"] != "not_applicable"]
    g = grade(overall, rubric["grades"])
    gates = []
    for gate in rubric.get("gates", []):
        hits = [r for c in crits for r in c["results"] if r["check"] == gate["check"] and r["status"] == gate["status"]]
        if hits and g is not None and "ABCDE".index(g) < "ABCDE".index(gate["cap"]):
            gates.append({"check": gate["check"], "cap": gate["cap"], "reason": gate["reason"], "units": [r["unit"] for r in hits]})
            g = gate["cap"]
    return {"overall": overall, "grade": g, "gates": gates, "domains": domains, "criteria": crits,
            "abstained": round(sum(c["state"] == "insufficient_evidence" for c in applicable_c) / len(applicable_c), 2) if applicable_c else 0.0,
            "rubric_version": rubric["version"]}


def grade(x: float | None, cuts: dict) -> str | None:
    if x is None:
        return None
    for g, cut in sorted(cuts.items(), key=lambda kv: -kv[1]):
        if x >= cut:
            return g
    return "E"


def next_step(crit: dict, results: list[dict]) -> str | None:
    """The first positive check not (fully) met, or the first negative check that occurred."""
    text = {i["id"]: i["text"] for i in crit["indicators"]}
    for status in ("absent", "partial"):
        for r in results:
            if r.get("positive", True) and r["status"] == status:
                return text[r["check"]]
    for r in results:
        if not r.get("positive", True) and r["status"] in ("present", "partial"):
            return "Avoid: " + text[r["check"]][0].lower() + text[r["check"]][1:]
    return None
