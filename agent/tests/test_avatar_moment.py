"""The figure is told when a reply that carries an angry or irritated Cue starts, so the face can flare with the line."""
from pathlib import Path

import yaml

CASE = yaml.safe_load((Path(__file__).resolve().parents[2] / "scenarios" / "cases" / "depression_risk.yaml").read_text())


def patient(monkeypatch, sent):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test")  # main.Patient builds the Jev client
    from trainr_agent import avatar, main

    p = main.Patient(CASE, lambda *a, **k: None)
    p.send = sent.append
    p.moments = avatar.Moments(sent.append, lambda: 0.0)
    return p


def test_a_reply_carrying_a_moment_tells_the_figure_once(monkeypatch):
    sent = []
    p = patient(monkeypatch, sent)
    p.state.turn = 4
    p.reply_cue, p.reply_tag = "M1", p.cue_tags["M1"]  # M1: irritability, said when the Student interrupted
    assert p._take_reply_tag() == "[annoyed]"
    assert sent == [{"type": "avatar_moment", "name": "flare_then_drop", "turn": 4, "reason": "cue M1",
                     "at": "voice_start"}]
    assert p._take_reply_tag() is None and len(sent) == 1  # the next reply carries nothing


def test_a_sad_cue_is_no_flare_and_plain_replies_tell_the_figure_nothing(monkeypatch):
    sent = []
    p = patient(monkeypatch, sent)
    sad = next(c["id"] for c in CASE["cues"] if c.get("emotion") == "sadness")
    p.reply_cue, p.reply_tag = sad, p.cue_tags[sad]
    p._take_reply_tag()
    p._take_reply_tag()
    assert [m["at"] for m in sent] == ["voice_end"]  # avatar.after_line, after the words: no flare


def test_cue_moments_match_the_page(monkeypatch):
    from trainr_agent import avatar

    js = (Path(__file__).resolve().parents[2] / "web/src/lib/avatar/avatar.js").read_text()
    table = ", ".join(f"{k}: '{v}'" for k, v in avatar.CUE_MOMENTS.items())
    assert f"MOMENTS = {{ {table} }}" in js


def test_without_a_room_the_reply_still_gets_its_tag(monkeypatch):
    from trainr_agent import main

    monkeypatch.setenv("TYPESAFE_API_KEY", "test")
    p = main.Patient(CASE, lambda *a, **k: None)  # no `send`: a test or a run without the figure
    p.reply_cue, p.reply_tag = "M2", p.cue_tags["M2"]
    assert p._take_reply_tag() == "[annoyed]"
