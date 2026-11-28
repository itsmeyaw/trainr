"""The findings-to-voice table: speech form from findings, and reshaping measured with voice_measures."""

import shutil
import subprocess
import wave

import numpy as np
import pytest

from ground_truth.amdp import ITEMS
from trainr.audio import SR, read_wav, voice_measures
from trainr.speech_form import NEUTRAL, TABLE, SpeechForm, reshape, speech_form

SLOWED = {"psychomotor_retardation": "moderate", "blunted_affect": "severe"}
PRESSURED = {"logorrhoea": "moderate", "pressured_thinking": "moderate"}
SENTENCE = "I have not been sleeping well, and most days I just stay in bed and wait for the evening to come."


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


def _check(sentence, tmp_path, name, findings):
    """Reshape, measure, print target against measured, and assert direction and amount."""
    form = speech_form(findings)
    out = reshape(sentence, SR, form)
    assert out.ndim == 1 and np.issubdtype(out.dtype, np.floating)

    before, after = _measure(sentence, tmp_path / "before.wav"), _measure(out, tmp_path / "after.wav")
    rows = [
        ("duration", "x", 1 / form.rate, after["duration_s"] / before["duration_s"], 1.0, "rate"),
        ("pitch range", "x", form.pitch_range, after["f0_range_st"] / before["f0_range_st"], 1.0, "pitch_range"),
        ("level", "dB", form.level_db, after["intensity_db"] - before["intensity_db"], 0.0, "level_db"),
    ]
    print(f"\n{name}: {findings}   delay {form.reply_delay_s} s, max words {form.max_words}")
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
    _check(sentence, tmp_path, name, findings)


@needs_say
@pytest.mark.parametrize("item", sorted(TABLE))
def test_every_row_of_the_table_is_measured_at_severe(sentence, tmp_path, item):
    _check(sentence, tmp_path, item, {item: "severe"})
