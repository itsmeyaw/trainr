"""The findings-to-voice table: speech form from findings, and reshaping measured with voice_measures."""

import os
import shutil
import subprocess
import wave
from dataclasses import replace
from pathlib import Path
from typing import get_args

import numpy as np
import pytest

from ground_truth.amdp import ITEMS
from ground_truth.schema import Emotion
from trainr.audio import SR, read_wav, voice_measures
from trainr.speech_form import (
    EXPRESSIONS,
    FILL,
    NEUTRAL,
    TABLE,
    SpeechForm,
    elevenlabs_settings,
    voice_reference,
    expressed,
    reshape,
    speech_form,
    tts_text,
    wait,
)

SLOWED = {"psychomotor_retardation": "moderate", "blunted_affect": "severe"}
PRESSURED = {"logorrhoea": "moderate", "pressured_thinking": "moderate"}
JORDAN = {"depressed": "moderate", "hopeless": "mild"}  # the findings of case 001 that have a row
SENTENCE = "I have not been sleeping well, and most days I just stay in bed and wait for the evening to come."
CUE_LINE = "I just feel like I'm letting everyone down."  # case 001, Cue C1, emotion sadness


# ---------------------------------------------------------------- the table


def test_every_row_names_a_known_finding():
    assert set(TABLE) <= set(ITEMS)


def test_no_finding_gives_the_neutral_form():
    assert speech_form({}) == NEUTRAL
    assert speech_form({"blunted_affect": "absent", "depressed": "absent"}) == NEUTRAL
    assert NEUTRAL == SpeechForm(reply_delay_s=(0.0, 0.0), rate=1.0, pitch_range=1.0, level_db=0.0, max_words=None, sources={})


def test_a_finding_without_a_row_changes_nothing():
    assert speech_form({"delusion_of_guilt": "severe"}) == NEUTRAL


def test_unknown_severity_is_refused():
    with pytest.raises(ValueError):
        speech_form({"blunted_affect": "very"})


def test_severity_scales_the_effect():
    mild, moderate, severe = (speech_form({"psychomotor_retardation": s}) for s in ("mild", "moderate", "severe"))
    assert 1.0 > mild.rate > moderate.rate > severe.rate
    assert 0.0 < mild.reply_delay_s[1] < moderate.reply_delay_s[1] < severe.reply_delay_s[1]
    assert mild.max_words > moderate.max_words > severe.max_words
    ranges = [speech_form({"blunted_affect": s}).pitch_range for s in ("mild", "moderate", "severe")]
    assert 1.0 > ranges[0] > ranges[1] > ranges[2]


def test_slowed_case_is_slower_narrower_and_delayed():
    f = speech_form(SLOWED)
    assert f.rate < 1.0 and f.pitch_range < 1.0 and f.reply_delay_s[0] > 0.5 and f.max_words is not None
    assert f.sources["rate"] == "psychomotor_retardation"
    assert f.sources["pitch_range"] == "blunted_affect"


def test_pressured_case_is_faster_louder_and_immediate():
    f = speech_form(PRESSURED)
    assert f.rate > 1.0 and f.level_db > 0 and f.pitch_range > 1.0
    assert f.reply_delay_s == (0.0, 0.0) and f.max_words is None
    assert f.sources["rate"] in PRESSURED and f.sources["level_db"] in PRESSURED


def test_findings_on_the_same_value_do_not_stack():
    one = speech_form({"psychomotor_retardation": "severe"})
    both = speech_form({"psychomotor_retardation": "severe", "retarded_thinking": "severe"})
    assert both.rate == min(one.rate, speech_form({"retarded_thinking": "severe"}).rate)


def test_every_changed_value_names_its_finding():
    f = speech_form({**SLOWED, "depressed": "mild", "distrust": "moderate"})
    changed = {k for k in ("reply_delay_s", "rate", "pitch_range", "level_db", "max_words") if getattr(f, k) != getattr(NEUTRAL, k)}
    assert set(f.sources) == changed
    assert all(v in {**SLOWED, "depressed": 1, "distrust": 1} for v in f.sources.values())


# ---------------------------------------------------------------- a Cue's emotion


def test_every_cue_emotion_has_a_row():
    assert set(EXPRESSIONS) == set(get_args(Emotion))


def test_no_emotion_changes_nothing():
    f = speech_form(JORDAN)
    assert expressed(f, None) is f
    assert tts_text(CUE_LINE, None) == CUE_LINE


def test_unknown_emotion_is_refused():
    with pytest.raises(ValueError):
        expressed(NEUTRAL, "joy")
    with pytest.raises(ValueError):
        tts_text(CUE_LINE, "joy")


def test_the_tag_goes_before_the_words_and_only_into_the_tts_text():
    assert tts_text(CUE_LINE, "sadness") == f"[sighs] {CUE_LINE}"
    assert tts_text(CUE_LINE, "silence") == CUE_LINE  # a pause needs no tag
    for emotion, row in EXPRESSIONS.items():
        tag = tts_text(CUE_LINE, emotion).removesuffix(CUE_LINE).strip()
        assert tag == (row["tag"] or "")
        assert not tag or (tag[0], tag[-1]) == ("[", "]")


def test_an_expression_stacks_on_the_patients_own_form():
    own = speech_form(JORDAN)
    f = expressed(own, "sadness")
    row = EXPRESSIONS["sadness"]
    assert f.level_db == pytest.approx(own.level_db + row["level_db"])
    assert f.pitch_range == pytest.approx(own.pitch_range * row["pitch_range"], abs=1e-3)
    assert f.rate == pytest.approx(own.rate * row["rate"], abs=1e-3)
    assert (f.reply_delay_s, f.max_words) == (own.reply_delay_s, own.max_words)
    assert f.sources == {"level_db": "depressed + cue:sadness", "pitch_range": "depressed + cue:sadness", "rate": "cue:sadness"}
    assert own == speech_form(JORDAN)  # the Patient's own form is left as it was


def test_a_pause_is_added_to_the_patients_own_delay():
    own = speech_form(SLOWED)
    lo, hi = EXPRESSIONS["silence"]["delay"]
    f = expressed(own, "silence")
    assert f.reply_delay_s == pytest.approx((own.reply_delay_s[0] + lo, own.reply_delay_s[1] + hi))
    assert (f.rate, f.pitch_range, f.level_db) == (own.rate, own.pitch_range, own.level_db)


def test_an_acting_tts_gets_the_pause_and_the_findings_voice():
    own = speech_form(JORDAN)
    f = expressed(own, "crying", tts_acts=True)
    assert (f.rate, f.pitch_range, f.level_db) == (own.rate, own.pitch_range, own.level_db)
    assert f.reply_delay_s == EXPRESSIONS["crying"]["delay"] and f.sources["reply_delay_s"] == "cue:crying"
    assert expressed(own, "sadness", tts_acts=True) == own  # no pause in the row, so nothing is added


# ---------------------------------------------------------------- the wait before a reply


def test_a_neutral_patient_adds_no_pause_and_a_late_reply_gets_a_breath_then_a_hum():
    w = wait(NEUTRAL)
    assert w.speak_after_s == 0.0 and w.fill == FILL
    assert [sound for _, sound in FILL] == ["breath", "hum"]
    assert 0 < FILL[0][0] < FILL[1][0]


def test_the_pause_falls_between_the_forms_bounds():
    f = speech_form(SLOWED)
    lo, hi = f.reply_delay_s
    assert wait(f, 0.0).speak_after_s == lo and wait(f, 1.0).speak_after_s == hi
    assert lo < wait(f).speak_after_s < hi
    with pytest.raises(ValueError):
        wait(f, 1.5)


def test_the_systems_delay_runs_inside_the_patients_own_pause():
    w = wait(speech_form(SLOWED))
    assert w.start_s(ready_s=0.8) == w.speak_after_s  # ready early: the Patient still pauses
    assert w.start_s(ready_s=w.speak_after_s + 1.0) == w.speak_after_s + 1.0  # ready late: nothing is added
    assert wait(NEUTRAL).start_s(ready_s=0.8) == 0.8


def test_the_wait_is_silent_for_as_long_as_the_patients_own_pause():
    for form in (speech_form(SLOWED), expressed(speech_form(JORDAN), "silence")):
        w = wait(form)
        assert w.speak_after_s > 0
        assert [round(t - w.speak_after_s, 2) for t, _ in w.fill] == [after for after, _ in FILL]


def test_a_cues_pause_adds_to_the_patients_own():
    own = speech_form(SLOWED)
    lo, hi = EXPRESSIONS["silence"]["delay"]
    assert wait(expressed(own, "silence")).speak_after_s == pytest.approx(wait(own).speak_after_s + (lo + hi) / 2)


# ---------------------------------------------------------------- reshaping, measured

needs_say = pytest.mark.skipif(shutil.which("say") is None, reason="macOS `say` renders the test voice")


@pytest.fixture(scope="module")
def sentence(tmp_path_factory) -> np.ndarray:
    wav = tmp_path_factory.mktemp("say") / "sentence.wav"
    subprocess.run(["say", f"--data-format=LEI16@{SR}", "-o", str(wav), SENTENCE], check=True)
    return read_wav(wav)


def _measure(audio: np.ndarray, path) -> dict:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    dur = len(audio) / SR
    return {"duration_s": dur, **voice_measures(path, [(0.0, dur)])[0]}


@needs_say
def test_reshape_keeps_neutral_audio_as_it_is(sentence):
    assert reshape(sentence, SR, NEUTRAL) is sentence


def _check(sentence, tmp_path, name, form, own=NEUTRAL):
    """Reshape to `form`, measure against the sentence in the Patient's `own` form, print target against measured, assert."""
    out = reshape(sentence, SR, form)
    assert out.ndim == 1 and np.issubdtype(out.dtype, np.floating)

    before, after = _measure(reshape(sentence, SR, own), tmp_path / "before.wav"), _measure(out, tmp_path / "after.wav")
    rows = [
        ("duration", "x", own.rate / form.rate, after["duration_s"] / before["duration_s"], 1.0, "rate"),
        ("pitch range", "x", form.pitch_range / own.pitch_range, after["f0_range_st"] / before["f0_range_st"], 1.0, "pitch_range"),
        ("level", "dB", form.level_db - own.level_db, after["intensity_db"] - before["intensity_db"], 0.0, "level_db"),
    ]
    print(f"\n{name}   delay {form.reply_delay_s} s, max words {form.max_words}")
    print(f"  {'measure':<12}{'target':>9}{'measured':>11}   source")
    for label, unit, target, measured, _, key in rows:
        print(f"  {label:<12}{target:>7.2f}{unit:<2}{measured:>9.2f}{unit:<2}   {form.sources.get(key, '-')}")

    (*_, dur_t, dur_m, _, _), (*_, pr_t, pr_m, _, _), (*_, lv_t, lv_m, _, _) = rows
    assert dur_m == pytest.approx(dur_t, rel=0.08)
    assert pr_m == pytest.approx(pr_t, rel=0.15)
    assert lv_m == pytest.approx(lv_t, abs=1.0)
    for _, _, target, measured, unchanged, _ in rows:
        if target != unchanged:
            assert np.sign(measured - unchanged) == np.sign(target - unchanged)


@needs_say
@pytest.mark.parametrize("name,findings", [("slowed", SLOWED), ("pressured", PRESSURED)])
def test_reshape_moves_the_measures_by_the_intended_amount(sentence, tmp_path, name, findings):
    _check(sentence, tmp_path, f"{name}: {findings}", speech_form(findings))


@needs_say
@pytest.mark.parametrize("item", sorted(TABLE))
def test_every_row_of_the_table_is_measured_at_severe(sentence, tmp_path, item):
    _check(sentence, tmp_path, f"{item}: severe", speech_form({item: "severe"}))


@needs_say
@pytest.mark.parametrize("emotion", sorted(EXPRESSIONS))
def test_every_expression_is_measured_against_the_patients_own_form(sentence, tmp_path, emotion):
    own = speech_form(JORDAN)
    _check(sentence, tmp_path, f"{emotion}, on {JORDAN}", expressed(own, emotion), own)


@needs_say
def test_a_reference_sets_a_take_back_to_the_voices_own_range_and_level(sentence, tmp_path):
    """A take that came out wider and louder than the voice is set by its reference, not by itself."""
    take = reshape(sentence, SR, replace(NEUTRAL, pitch_range=1.5, level_db=4.0))
    ref = voice_reference(sentence, SR)
    for form in (NEUTRAL, speech_form(SLOWED)):
        m = _measure(reshape(take, SR, form, reference=ref), tmp_path / "x.wav")
        assert m["f0_range_st"] == pytest.approx(ref.pitch_range_st * form.pitch_range, rel=0.15)
        assert m["intensity_db"] == pytest.approx(ref.level_db + form.level_db, abs=1.0)


def test_a_louder_form_cannot_clip():
    loud = np.sin(np.linspace(0, 400 * np.pi, SR)).astype(np.float32) * 0.95
    out = reshape(loud, SR, replace(NEUTRAL, level_db=6.0))
    assert np.abs(out).max() < 1.0
    quiet = loud * 0.1
    assert np.allclose(reshape(quiet, SR, replace(NEUTRAL, level_db=6.0)), quiet * 10 ** (6 / 20), atol=1e-4)


# ---------------------------------------------------------------- ElevenLabs voice settings


def test_neutral_form_asks_elevenlabs_for_its_defaults_and_leaves_nothing_to_reshape():
    settings, rest = elevenlabs_settings(NEUTRAL)
    assert settings == {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0, "speed": 1.0}
    assert reshape(np.zeros(10, dtype=np.float32), SR, rest).size == 10
    assert (rest.rate, rest.pitch_range, rest.level_db) == (1.0, 1.0, 0.0)


def test_slowed_form_is_slower_and_steadier():
    form = speech_form(SLOWED)
    settings, rest = elevenlabs_settings(form)
    assert settings["speed"] == pytest.approx(form.rate, abs=1e-3) and settings["speed"] < 1.0
    assert settings["stability"] > 0.5 and settings["style"] == 0.0
    assert rest.rate == 1.0  # the TTS speaks at the rate, reshape does not slow it again
    assert rest.pitch_range == form.pitch_range and rest.level_db == form.level_db
    assert (rest.reply_delay_s, rest.max_words) == (form.reply_delay_s, form.max_words)


def test_pressured_form_is_faster_and_more_expressive():
    form = speech_form(PRESSURED)
    settings, rest = elevenlabs_settings(form)
    assert settings["speed"] > 1.0 and settings["stability"] < 0.5 and settings["style"] > 0.0
    assert settings["speed"] * rest.rate == pytest.approx(form.rate, abs=1e-3) and rest.level_db == form.level_db


def test_a_rate_outside_elevenlabs_range_is_finished_by_reshape():
    form = SpeechForm(reply_delay_s=(0.0, 0.0), rate=0.5, pitch_range=1.0, level_db=0.0, max_words=None)
    settings, rest = elevenlabs_settings(form)
    assert settings["speed"] == 0.7
    assert settings["speed"] * rest.rate == pytest.approx(0.5, abs=1e-3)


def test_settings_stay_in_elevenlabs_ranges():
    for item in TABLE:
        for sev in ("mild", "moderate", "severe"):
            settings, _ = elevenlabs_settings(speech_form({item: sev}))
            assert 0.7 <= settings["speed"] <= 1.2
            assert 0.0 <= settings["stability"] <= 1.0 and 0.0 <= settings["style"] <= 1.0


# ---------------------------------------------------------------- real ElevenLabs speech (live)

live = pytest.mark.skipif(os.environ.get("TRAINR_LIVE_TESTS") != "1", reason="calls ElevenLabs; set TRAINR_LIVE_TESTS=1")
LISTEN = Path(__file__).resolve().parents[1] / "out" / "voice-table"  # gitignored, for listening
LOW_MOOD = {**SLOWED, "depressed": "moderate"}
VOICES = {"george": "JBFqnCBsd6RMkjVDRZzb", "sarah": "EXAVITQu4vr4xnSDxMaL"}  # premade, male and female
MODEL = "eleven_multilingual_v2"


def _elevenlabs_key() -> str:
    """ELEVENLABS_API_KEY from the environment, else from the main checkout's .env. Never printed."""
    if key := os.environ.get("ELEVENLABS_API_KEY"):
        return key
    for env in (Path(__file__).resolve().parents[1] / ".env", Path.home() / "Projects" / "trainr" / ".env"):
        if env.exists():
            for line in env.read_text().splitlines():
                if line.startswith("ELEVENLABS_API_KEY="):
                    return line.split("=", 1)[1].strip().strip("\"'")
    pytest.skip("no ELEVENLABS_API_KEY")


def _elevenlabs(text: str, voice_id: str, settings: dict) -> np.ndarray:
    """16 kHz float audio from ElevenLabs, cached by text, voice and settings."""
    import hashlib
    import json
    import urllib.request

    body = json.dumps({"text": text, "model_id": MODEL, "voice_settings": settings}, sort_keys=True)
    cache = LISTEN / "cache" / f"{hashlib.sha1(f'{voice_id}|{body}'.encode()).hexdigest()}.pcm"
    if not cache.exists():
        req = urllib.request.Request(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=pcm_{SR}",
            data=body.encode(), headers={"xi-api-key": _elevenlabs_key(), "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            pcm = r.read()
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(pcm)
    return np.frombuffer(cache.read_bytes(), dtype=np.int16).astype(np.float32) / 32768


@live
@pytest.mark.parametrize("voice", sorted(VOICES))
@pytest.mark.parametrize("name,findings", [("low_mood", LOW_MOOD), ("pressured", PRESSURED)])
def test_elevenlabs_speech_moves_by_the_intended_amount(tmp_path, voice, name, findings):
    """The whole path: ElevenLabs renders with the form's settings, reshape finishes the rest against the voice's reference.

    The measure is against the same line rendered with neutral settings. A TTS does not say a line
    the same way twice, so the amount is checked more loosely than for reshape alone.
    """
    form = speech_form(findings)
    settings, rest = elevenlabs_settings(form)
    neutral = _elevenlabs(SENTENCE, VOICES[voice], elevenlabs_settings(NEUTRAL)[0])
    out = reshape(_elevenlabs(SENTENCE, VOICES[voice], settings), SR, rest, reference=voice_reference(neutral, SR))

    LISTEN.mkdir(parents=True, exist_ok=True)
    before, after = _measure(neutral, LISTEN / f"{voice}_original.wav"), _measure(out, LISTEN / f"{voice}_{name}.wav")
    rows = [
        ("duration", "x", 1 / form.rate, after["duration_s"] / before["duration_s"], 1.0, 0.15),
        ("pitch range", "x", form.pitch_range, after["f0_range_st"] / before["f0_range_st"], 1.0, 0.30),
        ("level", "dB", form.level_db, after["intensity_db"] - before["intensity_db"], 0.0, 1.5),
    ]
    print(f"\nelevenlabs {voice}, {name}: {findings}\n  settings {settings}")
    print(f"  {'measure':<12}{'target':>9}{'measured':>11}")
    for label, unit, target, measured, _, _ in rows:
        print(f"  {label:<12}{target:>7.2f}{unit:<2}{measured:>9.2f}{unit:<2}")
    for label, unit, target, measured, unchanged, tol in rows:
        if unit == "dB":
            assert measured == pytest.approx(target, abs=tol), label
        else:
            assert measured == pytest.approx(target, rel=tol), label
        if target != unchanged:
            assert np.sign(measured - unchanged) == np.sign(target - unchanged), label
