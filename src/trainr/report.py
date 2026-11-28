"""Report: JSON for machines, a static HTML page for the student (evidence buttons seek the video)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from .timeline import fmt_t

ICON = {"present": "✔", "partial": "◐", "absent": "✘", "not_observable": "–", "unverified": "?"}


def build(result: dict, rubric: dict, session, tl: dict, meta: dict) -> dict:
    text = {i["id"]: i for c in rubric["criteria"] for i in c["indicators"]}
    order = {i["id"]: n for n, i in enumerate(i for c in rubric["criteria"] for i in c["indicators"])}
    crits = []
    for c in result["criteria"]:
        checks = []
        for r in sorted(c["results"], key=lambda r: (r["unit"] != "interview", r["unit"], order.get(r["check"], 0))):
            ind = text[r["check"]]
            checks.append({"id": r["check"], "unit": r["unit"], "text": ind["text"], "negative": ind.get("polarity", 1) < 0,
                           "judge": ind.get("judge"), "status": r["status"], "votes": r.get("votes"),
                           "evidence": r["evidence"], "note": r.get("note", "")})
        crits.append({k: c.get(k) for k in ("id", "name", "domain", "state", "level", "anchor", "beta", "safety_critical", "next_step", "units")}
                     | {"checks": checks})
    return {"session": session.id, "scenario": session.case.get("title", session.case.get("id")),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **meta,
            "overall": result["overall"], "grade": result["grade"], "gates": result.get("gates", []), "abstained": result["abstained"],
            "rubric_version": result["rubric_version"], "domains": result["domains"], "criteria": crits,
            "priorities": priorities(crits), "measures": tl["measures"], "quality": tl["quality"]}


def priorities(crits: list[dict], n: int = 3) -> list[dict]:
    """The few next steps most worth practising: safety first, then the lowest validated levels."""
    scored = [c for c in crits if c["state"] == "scored" and c.get("next_step") and c["level"] <= 3]
    scored.sort(key=lambda c: (not c["safety_critical"], c["beta"], c["level"]))
    return [{"criterion": c["id"], "name": c["name"], "level": c["level"], "next_step": c["next_step"]} for c in scored[:n]]


def write(rep: dict, out: Path, media: Path | None) -> tuple[Path, Path]:
    j = out / "report.json"
    j.write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    h = out / "report.html"
    h.write_text(html(rep, Path("..") / media.name if media else Path("")))
    return j, h


def _ev_button(e: dict) -> str:
    who = {"student": "You", "patient": "Patient"}.get(e.get("speaker"), "Measured")
    q = escape(e.get("quote", ""))
    return f'<button onclick="seek({e["t"]:.2f})" title="{escape(e["id"])}">▶ {fmt_t(e["t"])}</button> <span class="who">{who}</span> <q>{q}</q>'


def html(rep: dict, video_src: Path) -> str:
    dom = {d["id"]: d for d in rep["domains"]}
    by_dom: dict[str, list[dict]] = {}
    for c in rep["criteria"]:
        by_dom.setdefault(c["domain"], []).append(c)
    parts = [f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>trainr report – {escape(rep['session'])}</title>
<style>
body{{font:15px/1.45 system-ui,sans-serif;margin:0;color:#1d1d1f;background:#f6f6f7}}
header{{position:sticky;top:0;background:#fff;border-bottom:1px solid #ddd;padding:10px 20px;display:flex;gap:20px;align-items:center;z-index:2}}
video{{width:360px;border-radius:8px;background:#000}}
main{{max-width:980px;margin:20px auto;padding:0 20px}}
.grade{{font-size:40px;font-weight:700}}
section{{background:#fff;border:1px solid #e3e3e6;border-radius:10px;margin:16px 0;padding:14px 18px}}
h2{{margin:0 0 8px;font-size:18px}} h3{{margin:14px 0 4px;font-size:16px}}
.lvl{{display:inline-block;min-width:26px;text-align:center;border-radius:6px;padding:1px 6px;color:#fff;font-weight:600}}
.l1{{background:#c0392b}}.l2{{background:#e67e22}}.l3{{background:#b7950b}}.l4{{background:#58a55c}}.l5{{background:#1e8449}}.lna{{background:#888}}
.tag{{font-size:12px;border:1px solid #bbb;border-radius:4px;padding:0 4px;margin-left:6px;color:#555}}
ul{{margin:4px 0 4px 0;padding-left:20px}} li{{margin:3px 0}}
button{{font:12px monospace;border:1px solid #bbb;background:#f2f2f4;border-radius:4px;cursor:pointer;padding:1px 5px}}
q{{color:#333}} .who{{font-size:12px;color:#777}} .note{{color:#555;font-size:13px}} .next{{background:#eef6ff;border-radius:6px;padding:6px 10px;margin-top:6px}}
.flags{{color:#a04000;font-size:13px}} footer{{color:#666;font-size:13px;margin:30px 0}}
</style>
<header><video id="v" src="{escape(str(video_src))}" controls preload="metadata"></video>
<div><div class="grade">{escape(rep['grade'] or '–')} <span style="font-size:18px;font-weight:400">{rep['overall'] if rep['overall'] is not None else ''} / 5</span></div>
<div>{escape(str(rep['scenario']))} · session {escape(rep['session'])}</div>
<div class="flags">{escape(', '.join(rep['quality']).replace('_', ' '))}</div></div></header><main>
<section><h2>Overview</h2>"""]
    for gt in rep.get("gates", []):
        parts.append(f"<p class='flags'><b>Grade capped at {escape(gt['cap'])}:</b> {escape(gt['reason'])} ({escape(', '.join(gt['units']))})</p>")
    parts.append("<ul>")
    for d in rep["domains"]:
        s = d["score"]
        parts.append(f"<li><b>{escape(d['name'])}</b>: {s if s is not None else 'not scored'}{' / 5' if s is not None else ''}</li>")
    parts.append("</ul>")
    if rep.get("priorities"):
        parts.append("<h3>Next time, focus on</h3><ol>" + "".join(
            f"<li><b>{escape(p['name'])}</b> (level {p['level']}): {escape(p['next_step'])}</li>" for p in rep["priorities"]) + "</ol>")
    parts.append("</section>")
    for did, crits in by_dom.items():
        parts.append(f"<section><h2>{escape(dom[did]['name'])}</h2>")
        for c in crits:
            lv = c["level"]
            badge = f'<span class="lvl l{lv}">{lv}</span>' if lv else f'<span class="lvl lna">{"N/A" if c["state"] == "not_applicable" else "?"}</span>'
            tags = ("<span class='tag'>beta</span>" if c["beta"] else "") + ("<span class='tag'>safety</span>" if c["safety_critical"] else "")
            parts.append(f"<h3>{badge} {escape(c['name'])}{tags}</h3>")
            if c["state"] == "scored":
                parts.append(f"<div>{escape(c['anchor'] or '')}</div>")
            elif c["state"] == "insufficient_evidence":
                parts.append("<div>Insufficient evidence to score this reliably.</div>")
            else:
                parts.append("<div>Not applicable in this interview.</div>")
            parts.append("<ul>")
            for k in c["checks"]:
                unit = f" <span class='tag'>{escape(k['unit'])}</span>" if k["unit"] != "interview" else ""
                neg = " <span class='tag'>to avoid</span>" if k["negative"] else ""
                icon = {"present": "✘", "partial": "◐", "absent": "✔"}.get(k["status"]) if k["negative"] else None
                parts.append(f"<li>{icon or ICON.get(k['status'], '?')} {escape(k['text'])}{unit}{neg}")
                if k["note"]:
                    parts.append(f"<div class='note'>{escape(k['note'])}</div>")
                if k["evidence"]:
                    parts.append("<ul>" + "".join(f"<li>{_ev_button(e)}</li>" for e in k["evidence"][:4]) + "</ul>")
                parts.append("</li>")
            parts.append("</ul>")
            if c.get("next_step"):
                parts.append(f"<div class='next'><b>Next step:</b> {escape(c['next_step'])}</div>")
        parts.append("</section>")
    parts.append("""<footer>Formative feedback on observable behaviour (what was said and done, and when). It does not describe or
infer feelings. "beta" criteria are measured automatically and not yet validated against expert raters. ✔ done (or, for things
to avoid, avoided) · ◐ partly · ✘ not done (or, for things to avoid, it happened) · – not observable · ? judges disagreed</footer></main>
<script>const v=document.getElementById('v');function seek(t){v.currentTime=Math.max(0,t-1);v.play();}</script></html>""")
    return "\n".join(parts)
