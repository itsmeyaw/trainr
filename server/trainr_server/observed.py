"""What the Patient's photo figure showed, read from the page's client log, as numbered lines.

Code, no model (ADR-0004, ADR-0005). Each line says what was on screen, never what it means (ADR-0002): "Eye contact
while listening: little (36 %)", not "avoidant". The words come from the fixed tables below. The figure writes the
events (web/src/components/patient-figure.tsx): avatar_ready, avatar_signals, avatar_behaviour, avatar_hidden,
avatar_shown and, at the end, avatar_summary, all on the session clock (ADR-0007).

EVERY THRESHOLD HERE IS A STARTING VALUE FOR A MENTOR TO CHECK.
"""

from __future__ import annotations

import math

# Share of the time with eye contact -> word. A share below the limit takes the word.
EYE_CONTACT = ((0.20, "almost none"), (0.45, "little"), (0.75, "some"), (math.inf, "steady"))
# Share of the gaze away from the Student that went down: at or above MOSTLY "mostly down", at or below 1 - MOSTLY
# "mostly to the side".
MOSTLY = 0.6
# Behaviour ids of BEHAVIOURS in web/src/lib/avatar/avatar.js -> what is seen, in the past tense.
BEHAVIOUR = {
    "look_down": "Looked down",
    "look_away": "Looked away to the side",
    "look_up_hold": "Looked up and held eye contact",
    "half_smile": "A brief half-smile",
    "held_smile": "Started to smile, then pressed the lips and cut it short",
    "nod": "Nodded slightly",
    "shoulders_drop": "Shoulders rose, then dropped",
    "tears_well": "Tears welled up",
    "brow_flash": "Brows dropped for a moment",
    "lean_in": "Leaned forward suddenly",
    "lean_back": "Leaned back",
    "blank_stare": "Stopped, gaze unfocused",
    "glance_aside_hold": "Gaze drawn to one spot, held still",
    "scan": "Looked around",
    "head_bow": "Lowered the head",
    "eyes_close": "Closed the eyes for a moment",
    "sigh": "Sighed",
    "lips_press": "Pressed the lips together",
    "holds_back_tears": "Lips pressed, looked down, eyes glistened",
    "eye_roll": "Rolled the eyes",
    "hard_stare": "Stared without blinking, brows lowered",
    "flare_then_drop": "Frowned and leaned in, pressed the lips, then looked down",
    "glare_then_down": "Glared, leaning in, then exhaled and looked down",
}
LIST_TIMES = 3  # a behaviour seen up to this often lists its times; more often, a count and the first time
MIN_HIDDEN = 5  # s: shorter times with the page not visible are not mentioned


def _num(x) -> float | None:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def clock(t: float) -> str:
    """Seconds on the session clock as mm:ss."""
    m, s = divmod(int(t), 60)
    return f"{m:02d}:{s:02d}"


def duration(t: float) -> str:
    m, s = divmod(round(t), 60)
    return f"{m} min {s} s" if m else f"{s} s"


def band(share: float) -> str:
    return next(word for limit, word in EYE_CONTACT if share < limit)


def _rate(x: float) -> str:
    return f"{x:.0f}" if x >= 10 else f"{x:.1f}".removesuffix(".0")


def _times(ts: list[float]) -> str:
    at = [clock(t) for t in ts]
    return at[0] if len(at) == 1 else f"{', '.join(at[:-1])} and {at[-1]}"


def _summary_lines(s: dict) -> list[str]:
    lines = []
    if (shown := _num(s.get("seconds"))) is not None:
        lines.append(f"Shown for {duration(shown)}.")
    for key, turn in (("eye_contact_listening", "listening"), ("eye_contact_speaking", "speaking")):
        if (share := _num(s.get(key))) is not None:
            lines.append(f"Eye contact while {turn}: {band(share)} ({round(100 * share)} %).")
    if (down := _num(s.get("gaze_down"))) is not None:
        if down >= MOSTLY:
            lines.append(f"When looking away, mostly down ({round(100 * down)} % of that time).")
        elif down <= 1 - MOSTLY:
            lines.append(f"When looking away, mostly to the side ({round(100 * (1 - down))} % of that time).")
        else:
            lines.append("When looking away, down and to the side about equally.")
    if (blinks := _num(s.get("blinks_per_min"))) is not None:
        lines.append(f"Blinked about {_rate(blinks)} times a minute.")
    if (shifts := _num(s.get("shifts_per_min"))) is not None:
        lines.append(f"Shifted posture about {_rate(shifts)} times a minute.")
    return lines


def observed(client_log: dict | None) -> list[str]:
    """Numbered lines of what the figure showed during the Interview. Empty with no log or no figure on screen."""
    events = client_log.get("events") if isinstance(client_log, dict) else None
    if not isinstance(events, list):
        return []
    events = [e for e in events if isinstance(e, dict) and isinstance(e.get("type"), str)]
    types = {e["type"] for e in events}
    if "avatar_ready" not in types or "avatar_failed" in types:
        return []
    start = _num(client_log.get("interview_start")) or 0.0
    end = next((t for e in events if e["type"] == "finish" and (t := _num(e.get("t"))) is not None), math.inf)

    lines = []
    summary = next((e for e in reversed(events) if e["type"] == "avatar_summary"), None)
    if summary:
        lines += _summary_lines(summary)

    seen: dict[str, list[float]] = {}
    hidden, since = 0.0, None
    for e in events:
        t = _num(e.get("t"))
        if t is None or not start <= t <= end:
            continue
        if e["type"] == "avatar_behaviour" and e.get("id") in BEHAVIOUR:
            seen.setdefault(e["id"], []).append(t)
        elif e["type"] == "avatar_hidden" and since is None:
            since = t
        elif e["type"] == "avatar_shown" and since is not None:
            hidden, since = hidden + t - since, None
    if since is not None and end < math.inf:
        hidden += end - since

    for bid, ts in sorted(seen.items(), key=lambda kv: kv[1][0]):
        if len(ts) <= LIST_TIMES:
            lines.append(f"{BEHAVIOUR[bid]} at {_times(ts)}.")
        else:
            lines.append(f"{BEHAVIOUR[bid]} {len(ts)} times, first at {clock(ts[0])}.")
    if hidden >= MIN_HIDDEN:
        lines.append(f"The page was not visible for {duration(hidden)}; nothing was seen then.")
    return [f"{i}. {line}" for i, line in enumerate(lines, 1)]
