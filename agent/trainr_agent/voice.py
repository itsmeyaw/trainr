"""The findings-to-voice table for the live patient: which ElevenLabs voice tags a case's findings allow.

Findings first: how the patient sounds is computed from the case's mental-status findings, never tuned by hand per
case, so the voice cannot show what the case does not contain. The case lists them under `patient_agent.findings`
(AMDP item -> absent | mild | moderate | severe). A case without that key keeps today's voice: nothing is filtered.

Why tags and not voice settings: eleven_v4_turbo accepts `speed`, `stability` and `style` but did not change
duration, pitch range or level beyond take-to-take noise when we measured it (2026-11-28, two voices). The tags do:
for the case's voice "Contemplative Joe", `[slowly]` made a sentence 1.17x longer, `[quietly]` 5 dB quieter and
`[flatly]` narrowed the pitch range to 0.56x. Reshaping the audio afterwards with Praat sounded robotic at low mood.

How the table is read:

- A finding allows its row's tags; `ALWAYS` (a pause) is allowed for every patient, as hesitation is personality.
- At most one tag per reply. A tag the findings do not allow is dropped from the text before the TTS hears it.
- The most severe finding leads: its row's first tag opens every reply (severe), every second (moderate) or every
  third (mild), unless the reply already opens with an allowed tag of the model's own.

EVERY ROW IS A STARTING VALUE FOR A MENTOR TO CHECK (direction note 2.3). The tags were heard on one voice once.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import dataclass, field

SEVERITY = {"absent": 0, "mild": 1, "moderate": 2, "severe": 3}
EVERY = {1: 3, 2: 2, 3: 1}  # severity -> lead tag on every n-th reply
ALWAYS = ("[pause]",)

#: Finding -> the tags it allows, the first being its lead. Starting values for a mentor.
TABLE: dict[str, tuple[str, ...]] = {
    "psychomotor_retardation": ("[slowly]", "[sighs]"),
    "retarded_thinking": ("[hesitantly]", "[slowly]"),
    "blunted_affect": ("[flatly]", "[monotone]"),
    "depressed": ("[sad]", "[quietly]", "[sighs]"),
    "hopeless": ("[sighs]", "[quietly]"),
    "logorrhoea": ("[quickly]", "[rushed]"),
    "pressured_thinking": ("[rushed]", "[excited]"),
    "distrust": ("[cautiously]",),
}

TAG = re.compile(r"\[[a-z][a-z ]*\]")


@dataclass(frozen=True)
class Plan:
    allowed: frozenset[str]
    lead: tuple[str, int, str] | None  # (tag, every n-th reply, finding)
    sources: dict[str, str] = field(default_factory=dict)  # tag -> the finding that allows it


def plan(case: dict) -> Plan | None:
    """The voice plan of a case, or None when the case lists no findings (today's voice, unfiltered)."""
    findings = (case.get("patient_agent") or {}).get("findings")
    if findings is None:
        return None
    allowed, sources, lead, lead_sev = set(ALWAYS), {}, None, 0
    for item, severity in findings.items():
        if severity not in SEVERITY:
            raise ValueError(f"{item}: unknown severity {severity!r}")
        sev = SEVERITY[severity]
        if not sev or item not in TABLE:
            continue
        for tag in TABLE[item]:
            allowed.add(tag)
            if tag not in ALWAYS:
                sources.setdefault(tag, item)
        if sev > lead_sev or (sev == lead_sev and list(TABLE).index(item) < list(TABLE).index(lead[2])):
            lead, lead_sev = (TABLE[item][0], EVERY[sev], item), sev
    return Plan(frozenset(allowed), lead, sources)


async def shape_stream(text: AsyncIterable[str], plan: Plan | None, reply: int) -> AsyncIterator[str]:
    """The reply's text as the TTS should get it: allowed tags only, one at most, led by the findings' tag when due.

    `reply` counts the patient's replies from 0. Works on a stream, so a tag split across chunks is still seen.
    """
    if plan is None:
        async for chunk in text:
            yield chunk
        return
    buf, opened, used = "", False, False
    due = plan.lead is not None and reply % plan.lead[1] == 0

    def lead() -> str:
        nonlocal used
        if due:
            used = True
            return plan.lead[0] + " "
        return ""

    async for chunk in text:
        buf += chunk
        out = []
        while buf:
            if not opened:
                stripped = buf.lstrip()
                if not stripped:
                    break
                if stripped.startswith("["):
                    m = TAG.match(stripped)
                    if not m and "]" not in stripped and len(stripped) < 30:
                        break  # the opening tag is not complete yet
                    if m:
                        opened, rest = True, stripped[m.end():].lstrip()
                        if m.group() in plan.allowed:
                            used = True
                            out.append(m.group() + " ")
                        else:
                            out.append(lead())
                        buf = rest
                        continue
                opened = True
                out.append(lead())
                buf = stripped
                continue
            i = buf.find("[")
            if i < 0:
                out.append(buf)
                buf = ""
                break
            out.append(buf[:i])
            buf = buf[i:]
            m = TAG.match(buf)
            if m:
                buf = buf[m.end():]
                if m.group() in plan.allowed and not used:
                    used = True
                    out.append(m.group())
                else:
                    buf = buf.lstrip()  # a dropped tag takes its following space with it
                continue
            if "]" not in buf and len(buf) < 30:
                break  # may still become a tag
            out.append(buf[0])
            buf = buf[1:]
        if out:
            yield "".join(out)
    if buf:
        yield (lead() if not opened else "") + buf
