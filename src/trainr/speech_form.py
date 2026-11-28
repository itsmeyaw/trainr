"""The findings-to-voice table: how the live Patient's mental-status findings sound.

Findings first (decision 14). The speech form is computed here from a Case's `amdp_findings`
(item -> absent|mild|moderate|severe). It is never tuned by hand for a Case, so the voice
cannot show what the Case does not contain. A finding without a row changes nothing.

- `speech_form(findings)` -> `SpeechForm`: the delay before replying, the rate, the pitch
  range, the level and a limit on words, each naming the finding behind it in `sources`.
- `reshape(audio, sr, form)`: resynthesises one rendered sentence to that form with Praat
  (pitch range around the median, duration, scaling). About 25 ms a sentence.
- `expressed(form, emotion)` -> `SpeechForm`: the form of the one line that carries a Cue,
  from the Cue's `emotion`. `tts_text(line, emotion)` is that line as an acting TTS gets it.
- `wait(form)` -> `Wait`: the Patient's own pause before a reply, and what covers a reply
  that takes the system longer than that.
- `voice_reference(audio, sr)`: a voice's own pitch range and level, measured once from
  neutral speech. `reshape(..., reference=...)` sets the form against it, not against the take.
- `elevenlabs_settings(form)` -> (`voice_settings`, rest): the form as ElevenLabs settings
  (speed, stability, style), and the rest of the form for `reshape` to finish. The live
  Patient's voice is ElevenLabs.

How the table is read:

- Each row gives the effect at `severe`. `moderate` and `mild` scale it by 2/3 and 1/3,
  towards the neutral value (on a log scale for the factors).
- Findings acting on the same value do not stack: the one with the largest effect wins,
  so two findings for one slowing do not slow the voice twice.
- The reply delay is acted and counted from the end of the Student's turn, so the system's
  own delay runs inside it and is not added to it. Neutral adds none.
- The personality may vary only what no finding governs (words per turn without a limit,
  hesitation before difficult topics, how the Patient takes an Interruption). It is not in
  this table.

How a Cue's emotion is read (`EXPRESSIONS`):

- It comes from the Case, as the findings do. Only a line that carries a Cue has one, and a
  Cue is spoken once, so a Session has a few at most (direction note 2.4).
- It is a change against the Patient's own form, so it does stack on the findings' values,
  for that line only.
- It is rendered once. A TTS that takes audio tags gets the tag and acts it; the form then
  keeps the findings' voice and adds only the pause (`tts_acts=True`). For any other TTS,
  `reshape` renders the row's rate, pitch range and level. It cannot make tears or a laugh.
- The tag is for the TTS alone. The page and the Patient log keep the line without it, so
  the Student hears the behaviour and does not read it.

How the wait before a reply is read (`wait`):

- All times count from the end of the Student's turn. The Patient's own pause is drawn from
  the form's reply delay. A reply that is ready sooner waits for it, and a later one starts
  when it is ready. (Direction note 2.9 added the acted delay to the system's.)
- For as long as the Patient's own pause, the wait is silent: there the silence is the
  behaviour, and a slowed Patient hides the system's delay completely.
- After it, a reply that is still not ready is covered by `FILL`: a breath, then a hum.
  Neither has words, so neither can reveal a fact. A breath carries little of the voice, so
  a recorded clip will do (direction note 2.4). A hum is the Patient's own TTS voice,
  reshaped like any line. A sound is played only if the reply is not ready at its time.

EVERY VALUE IN `TABLE`, `EXPRESSIONS`, `FILL` AND `BASE_WORDS` IS A STARTING VALUE FOR A MENTOR TO CHECK
(direction note 2.3). The withdrawn Jordan's delay and rate follow the research note;
the rest were set in a session and only shown to be measurable, not to be right. The tags
are from ElevenLabs' prompting guide for v3 and v4 and have not been heard yet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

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

#: A Cue's `emotion` -> how the line that carries it is spoken. `tag` goes before the line for a TTS
#: that takes audio tags (ElevenLabs v3 and v4). The other keys are the same change for a TTS that
#: cannot act: delay (lo, hi) in s and level_db are added to the Patient's own form, rate and
#: pitch_range multiply it. Starting values, to be set by ear and checked by a mentor.
EXPRESSIONS: dict[str, dict] = {
    "sadness": {"tag": "[sighs]", "rate": 0.95, "pitch_range": 0.8, "level_db": -3.0},
    "crying": {"tag": "[crying]", "delay": (1.0, 2.0), "rate": 0.9, "level_db": -3.0},
    "silence": {"tag": None, "delay": (1.5, 3.0)},
    "shame": {"tag": "[sheepishly]", "pitch_range": 0.85, "level_db": -3.0},
    "anger": {"tag": "[angry]", "rate": 1.1, "pitch_range": 1.2, "level_db": 4.0},
    "anxiety": {"tag": "[nervously]", "rate": 1.1, "pitch_range": 1.15},
    "irritability": {"tag": "[annoyed]", "rate": 1.1, "level_db": 2.0},
    "suspicion": {"tag": "[cautiously]", "delay": (0.5, 1.5), "level_db": -2.0},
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


def _expression(emotion: str) -> dict:
    if emotion not in EXPRESSIONS:
        raise ValueError(f"unknown emotion {emotion!r}")
    return EXPRESSIONS[emotion]


def tts_text(line: str, emotion: str | None) -> str:
    """The line as a TTS that takes audio tags gets it: the emotion's tag, then the words."""
    tag = _expression(emotion)["tag"] if emotion else None
    return f"{tag} {line}" if tag else line


def expressed(form: SpeechForm, emotion: str | None, tts_acts: bool = False) -> SpeechForm:
    """The form of the one line that carries a Cue with this emotion; `None` leaves the form as it is.

    `tts_acts` says the TTS was given `tts_text` and acts the emotion itself. The form then adds
    only the pause, so the emotion is not rendered twice.
    """
    if emotion is None:
        return form
    values, sources = {}, dict(form.sources)
    for key, change in _expression(emotion).items():
        if key == "tag" or (tts_acts and key != "delay"):
            continue
        name = _FIELD[key]
        own = getattr(form, name)
        if key == "delay":
            values[name] = (round(own[0] + change[0], 2), round(own[1] + change[1], 2))
        elif key == "level_db":
            values[name] = round(own + change, 2)
        else:
            values[name] = round(own * change, 3)
        sources[name] = " + ".join(s for s in (form.sources.get(name), f"cue:{emotion}") if s)
    return replace(form, **values, sources=sources)


#: What covers a reply that is not ready when the Patient's own pause is over: seconds after the
#: end of that pause, and the sound. Starting values.
FILL: tuple[tuple[float, str], ...] = ((0.6, "breath"), (1.6, "hum"))


@dataclass(frozen=True)
class Wait:
    speak_after_s: float
    fill: tuple[tuple[float, str], ...]

    def start_s(self, ready_s: float) -> float:
        """When the Patient starts to speak, for a reply that is ready at `ready_s`."""
        return max(self.speak_after_s, ready_s)


def wait(form: SpeechForm, u: float = 0.5) -> Wait:
    """The wait before a reply in this form. `u` in [0, 1] places the pause between the form's bounds.

    All times count from the end of the Student's turn. A sound in `fill` is played only if the
    reply is still not ready at its time.
    """
    if not 0.0 <= u <= 1.0:
        raise ValueError(f"u must be in [0, 1], got {u}")
    lo, hi = form.reply_delay_s
    pause = round(lo + u * (hi - lo), 2)
    return Wait(pause, tuple((round(pause + after, 2), sound) for after, sound in FILL))


#: ElevenLabs' own defaults, asked for by the neutral form, and the range it accepts for `speed`.
ELEVENLABS_DEFAULTS = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0, "speed": 1.0}
ELEVENLABS_SPEED = (0.7, 1.2)


def elevenlabs_settings(form: SpeechForm) -> tuple[dict, SpeechForm]:
    """ElevenLabs `voice_settings` for this form, and what is left for `reshape` after it.

    - `speed` is the form's rate, within ElevenLabs' range; a rate outside it is finished by reshape.
    - A narrow pitch range asks for a steadier voice (higher `stability`); a wide one for a
      livelier one (lower `stability`, some `style`). These only lean the voice the same way:
      the measured pitch range is still set by reshape, relative to the render.
    - The level is not an ElevenLabs setting, so reshape sets it.
    - The delay and the word limit are not for the TTS; they stay on the form as they are.

    The stability and style values are starting values, to be set by ear and checked by a mentor.
    """
    lo, hi = ELEVENLABS_SPEED
    speed = round(min(max(form.rate, lo), hi), 3)
    lean = math.log2(form.pitch_range)  # < 0 narrower, > 0 wider; log2(0.4) is about -1.3
    stability = round(min(max(0.5 - 0.35 * lean, 0.2), 0.9), 2)
    style = round(min(max(0.5 * lean, 0.0), 0.5), 2)
    settings = {**ELEVENLABS_DEFAULTS, "stability": stability, "style": style, "speed": speed}
    return settings, replace(form, rate=round(form.rate / speed, 3))


@dataclass(frozen=True)
class VoiceReference:
    """How a voice sounds when nothing changes it: pitch range (semitones) and level (dB), as `voice_measures` measures them."""

    pitch_range_st: float
    level_db: float


def _measures(audio: np.ndarray, sr: int) -> tuple[float, float]:
    import tempfile
    import wave
    from pathlib import Path

    from .audio import voice_measures

    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "line.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
            w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
        m = voice_measures(path, [(0.0, len(audio) / sr)])[0]
    if m["f0_range_st"] is None or m["intensity_db"] is None:
        raise ValueError("too little voiced speech to measure")
    return m["f0_range_st"], m["intensity_db"]


def voice_reference(audio: np.ndarray, sr: int) -> VoiceReference:
    """The reference of a voice, from its speech rendered with neutral settings. Measure it once per voice."""
    return VoiceReference(*_measures(audio, sr))


def reshape(audio: np.ndarray, sr: int, form: SpeechForm, reference: VoiceReference | None = None) -> np.ndarray:
    """Resynthesise float mono audio to the form's rate, pitch range and level (Praat PSOLA).

    Without `reference`, the pitch range and level change relative to this audio. With it, they are
    set relative to the voice's reference: a TTS such as ElevenLabs says each line differently, so a
    change relative to one take would carry that take's own range and level along with it.
    """
    if reference is not None:
        try:
            own_range, own_level = _measures(audio, sr)
        except ValueError:
            own_range, own_level = reference.pitch_range_st, reference.level_db
        form = replace(form, pitch_range=round(form.pitch_range * reference.pitch_range_st / own_range, 3),
                       level_db=round(reference.level_db + form.level_db - own_level, 2))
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
    return _limit(out).astype(np.float32)


def _limit(x: np.ndarray, knee: float = 0.8) -> np.ndarray:
    """Soft-limit samples above `knee` so a louder form cannot clip; quieter samples are left as they are."""
    over = np.abs(x) > knee
    if not over.any():
        return x
    y = x.copy()
    head = 1.0 - knee
    y[over] = np.sign(x[over]) * (knee + head * np.tanh((np.abs(x[over]) - knee) / head))
    return y
