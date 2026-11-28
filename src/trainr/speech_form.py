"""The findings-to-voice table: how the live Patient's mental-status findings sound.

Findings first (decision 14). The speech form is computed here from a Case's `amdp_findings`
(item -> absent|mild|moderate|severe). It is never tuned by hand for a Case, so the voice
cannot show what the Case does not contain. A finding without a row changes nothing.

- `speech_form(findings)` -> `SpeechForm`: the delay before replying, the rate, the pitch
  range, the level and a limit on words, each naming the finding behind it in `sources`.
- `reshape(audio, sr, form)`: resynthesises one rendered sentence to that form with Praat
  (pitch range around the median, duration, scaling). About 25 ms a sentence.

How the table is read:

- Each row gives the effect at `severe`. `moderate` and `mild` scale it by 2/3 and 1/3,
  towards the neutral value (on a log scale for the factors).
- Findings acting on the same value do not stack: the one with the largest effect wins,
  so two findings for one slowing do not slow the voice twice.
- The reply delay is acted and comes on top of the system's own delay; neutral adds none.
- The personality may vary only what no finding governs (words per turn without a limit,
  hesitation before difficult topics, how the Patient takes an Interruption). It is not in
  this table.

EVERY VALUE IN `TABLE` AND `BASE_WORDS` IS A STARTING VALUE FOR A MENTOR TO CHECK
(direction note 2.3). The withdrawn Jordan's delay and rate follow the research note;
the rest were set in a session and only shown to be measurable, not to be right.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

SEVERITY_WEIGHT = {"absent": 0.0, "mild": 1 / 3, "moderate": 2 / 3, "severe": 1.0}

#: Words per turn that a mild limit starts from; a severe limit is the row's `max_words`.
BASE_WORDS = 40

#: Finding -> effect at `severe`. Keys of an effect: delay (lo, hi) in s, rate, pitch_range
#: (factors, 1.0 = unchanged), level_db (change), max_words. Starting values for a mentor.
TABLE: dict[str, dict] = {
    "psychomotor_retardation": {"delay": (2.0, 3.5), "rate": 0.75, "max_words": 12},
    "retarded_thinking": {"delay": (1.5, 3.0), "rate": 0.85, "max_words": 15},
    "blunted_affect": {"pitch_range": 0.4},
    "depressed": {"level_db": -6.0, "pitch_range": 0.7},
    "hopeless": {"level_db": -4.0},
    "logorrhoea": {"rate": 1.3, "level_db": 4.0},
    "pressured_thinking": {"rate": 1.35, "level_db": 3.0, "pitch_range": 1.35},
    "distrust": {"max_words": 8},
}


@dataclass(frozen=True)
class SpeechForm:
    reply_delay_s: tuple[float, float]
    rate: float
    pitch_range: float
    level_db: float
    max_words: int | None
    sources: dict[str, str] = field(default_factory=dict)


NEUTRAL = SpeechForm(reply_delay_s=(0.0, 0.0), rate=1.0, pitch_range=1.0, level_db=0.0, max_words=None)


def _scaled(key: str, severe, w: float):
    """The effect of one row at weight w, and its size for choosing the strongest."""
    if key == "delay":
        lo, hi = severe
        return (round(lo * w, 2), round(hi * w, 2)), hi * w
    if key in ("rate", "pitch_range"):
        v = math.exp(w * math.log(severe))
        return round(v, 3), abs(math.log(v))
    if key == "level_db":
        return round(severe * w, 2), abs(severe * w)
    if key == "max_words":
        v = round(BASE_WORDS - w * (BASE_WORDS - severe))
        return v, BASE_WORDS - v
    raise KeyError(key)


_FIELD = {"delay": "reply_delay_s", "rate": "rate", "pitch_range": "pitch_range", "level_db": "level_db", "max_words": "max_words"}


def speech_form(amdp_findings: dict[str, str]) -> SpeechForm:
    """The speech form of a Case's findings. No finding with a row -> `NEUTRAL`."""
    best: dict[str, tuple[float, object, str]] = {}
    for item, severity in sorted(amdp_findings.items()):
        if severity not in SEVERITY_WEIGHT:
            raise ValueError(f"{item}: unknown severity {severity!r}")
        w = SEVERITY_WEIGHT[severity]
        if not w or item not in TABLE:
            continue
        for key, severe in TABLE[item].items():
            value, size = _scaled(key, severe, w)
            if size > best.get(key, (0.0,))[0]:
                best[key] = (size, value, item)
    values = {_FIELD[k]: v for k, (_, v, _) in best.items()}
    sources = {_FIELD[k]: item for k, (_, _, item) in best.items()}
    return SpeechForm(**{**NEUTRAL.__dict__, **values, "sources": sources})


def reshape(audio: np.ndarray, sr: int, form: SpeechForm) -> np.ndarray:
    """Resynthesise float mono audio to the form's rate, pitch range and level (Praat PSOLA)."""
    if form.rate == 1.0 and form.pitch_range == 1.0 and form.level_db == 0.0:
        return audio
    import parselmouth
    from parselmouth.praat import call

    snd = parselmouth.Sound(np.asarray(audio, dtype=np.float64), sampling_frequency=sr)
    if form.rate != 1.0 or form.pitch_range != 1.0:
        manip = call(snd, "To Manipulation", 0.01, 75, 500)
        if form.pitch_range != 1.0:
            f0 = snd.to_pitch(time_step=0.01, pitch_floor=75, pitch_ceiling=500).selected_array["frequency"]
            if (f0 > 0).sum() >= 10:
                median = float(np.median(f0[f0 > 0]))
                tier = call(manip, "Extract pitch tier")
                # Scale each point's distance from the median in semitones.
                call(tier, "Formula", f"{median} * (self / {median}) ^ {form.pitch_range}")
                call([tier, manip], "Replace pitch tier")
        if form.rate != 1.0:
            dur = call("Create DurationTier", "rate", snd.xmin, snd.xmax)
            call(dur, "Add point", snd.xmin, 1.0 / form.rate)
            call([manip, dur], "Replace duration tier")
        snd = call(manip, "Get resynthesis (overlap-add)")
    out = snd.values[0] * 10 ** (form.level_db / 20)
    return out.astype(np.float32)
