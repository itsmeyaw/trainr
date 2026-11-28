"""The findings-to-voice table: speech form from findings, and reshaping measured with voice_measures."""

import os
import shutil
import subprocess
import wave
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


# ---------------------------------------------------------------- reshaping real Polly speech (live)

live = pytest.mark.skipif(os.environ.get("TRAINR_LIVE_TESTS") != "1", reason="calls AWS Polly; set TRAINR_LIVE_TESTS=1")
LISTEN = Path(__file__).resolve().parents[1] / "out" / "voice-table"  # gitignored, for listening
LOW_MOOD = {**SLOWED, "depressed": "moderate"}


@live
@pytest.mark.parametrize("voice", ["Stephen", "Danielle"])
@pytest.mark.parametrize("name,findings", [("low_mood", LOW_MOOD), ("pressured", PRESSURED)])
def test_reshape_moves_polly_speech_by_the_intended_amount(tmp_path, voice, name, findings):
    from trainr.synth import tts

    audio = tts(SENTENCE, voice)
    form = speech_form(findings)
    _check(audio, tmp_path, f"polly {voice}, {name}: {findings}", form)
    LISTEN.mkdir(parents=True, exist_ok=True)
    _measure(audio, LISTEN / f"{voice.lower()}_original.wav")
    _measure(reshape(audio, SR, form), LISTEN / f"{voice.lower()}_{name}.wav")
