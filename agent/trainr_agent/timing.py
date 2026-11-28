"""Turn timing for the live patient (docs/research/11-voice-latency.md).

`Preflight` lets the reply start when the student stops speaking instead of when the final transcript arrives, and
`first_sound` cuts a cached onset clip (a breath or a sigh in the patient's voice) out of a rendered one.
"""

from __future__ import annotations

import re

import numpy as np


def words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9']+", text.lower()))


class Preflight:
    """The student's words this turn, as LiveKit will commit them, and the moment to offer the latest interim as a
    preflight transcript: only once the student has stopped speaking, once per wording."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.finals: list[str] = []
        self.interim = self.sent = ""
        self.stopped = False

    def started(self) -> None:
        self.stopped = False

    def stop(self) -> str | None:
        self.stopped = True
        return self._offer()

    def on_interim(self, text: str) -> str | None:
        self.interim = text
        return self._offer()

    def on_final(self, text: str) -> str:
        """The final as LiveKit should see it. LiveKit compares final and preflight as exact strings and restarts the
        reply on any difference, so a final with the preflight's words keeps the preflight's spelling (but never loses
        a question mark: the controller counts them to spot stacked questions)."""
        out = self.sent if self.sent and words(self.sent) == words(text) and self.sent.count("?") == text.count("?") else text
        self.finals.append(out)
        self.interim = self.sent = ""
        return out

    def so_far(self) -> str:
        return " ".join([*self.finals, self.interim]).strip()

    def _offer(self) -> str | None:
        if self.stopped and self.interim and self.interim != self.sent:
            self.sent = self.interim
            return self.sent
        return None


def first_sound(x: np.ndarray, rate: int, floor_db: float = -45.0, gap_s: float = 0.15) -> np.ndarray:
    """The first audible run of int16 samples, with 20 ms before and 60 ms after: "[sighs] ..." renders the sigh,
    then a quieter breath that would only delay the reply."""
    hop = rate // 100
    n = len(x) // hop
    level = 20 * np.log10(np.sqrt(np.mean((x[: n * hop].reshape(n, hop) / 32768.0) ** 2, axis=1)) + 1e-9)
    loud = np.flatnonzero(level > floor_db)
    if not len(loud):
        return x[:0]
    end = loud[0]
    for k in loud[1:]:
        if k - end > gap_s * 100:
            break
        end = k
    return x[max(0, (loud[0] - 2) * hop): min(len(x), (end + 7) * hop)]
