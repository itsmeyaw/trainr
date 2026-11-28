import asyncio
import itertools
import random
from pathlib import Path

import pytest
import yaml

from trainr_agent import controller, fillers

CASES = Path(__file__).resolve().parents[2] / "scenarios" / "cases"
CASE = yaml.safe_load((CASES / "depression_risk.yaml").read_text())
ON = {"PATIENT_FILLERS": "1"}
HARD = "Have you had any thoughts of ending your life?"
PLAIN = "And how have you been sleeping?"


def clip(id, p=1.0, **when):
    return fillers.Clip(id, p, when, b"\0\0" * 480)


def made(*clips, seed=0):
    return fillers.Fillers(list(clips), {"suicidal_thoughts", "mood"}, {"identity_check", "closing"}, 24000,
                           random.Random(seed))


def moment(openness=1, hard=False, after_disclosure=False, never=False):
    return fillers.Moment(openness, hard, after_disclosure, never)


class Source:
    def __init__(self):
        self.frames, self.cleared = [], 0

    async def capture_frame(self, frame):
        self.frames.append(frame)
        await asyncio.sleep(0.001)

    def clear_queue(self):
        self.cleared += 1


async def tts_reads(f: fillers.Fillers, chunks: list[str]) -> str:
    async def gen():
        for c in chunks:
            yield c
    return "".join([c async for c in f.no_lead_tag(gen())])


# ------------------------------------------------------------------ on, off, the case's clips

def test_off_by_default_and_for_a_case_without_clips():
    assert fillers.load("depression_risk", env={}) is None
    assert fillers.load("depression_risk", env={"PATIENT_FILLERS": "0"}) is None
    for case in CASES.glob("*.yaml"):
        if case.stem != "depression_risk":
            assert fillers.load(case.stem, env=ON) is None, case.stem


def test_the_depression_case_clips_are_short_real_and_in_the_patients_voice():
    f = fillers.load("depression_risk", env=ON)
    manifest = yaml.safe_load((fillers.DIR / "depression_risk" / "clips.yaml").read_text())
    assert manifest["voice_id"] == CASE["patient_agent"]["voice_id"] and manifest["model"] == "eleven_v4_turbo"
    ids = [c.id for c in f.clips]
    assert len(ids) == len(set(ids)) >= 4
    assert all(0.3 < c.seconds <= fillers.LONGEST_S and c.pcm.strip(b"\0") for c in f.clips)
    assert set(manifest["hard_topics"] + manifest["never_on"]) <= set(controller.TOPICS | controller.MANNER)


# ------------------------------------------------------------------ choosing

def test_never_the_same_clip_twice_in_a_row():
    f = made(clip("a"), clip("b"))
    got = [f.choose(moment()).id for _ in range(6)]
    assert got == ["a", "b", "a", "b", "a", "b"]


def test_some_turns_get_no_sound():
    f = made(clip("a", p=0.3), clip("b", p=0.3), seed=1)
    got = [f.choose(moment()) for _ in range(200)]
    silent = sum(c is None for c in got) / len(got)
    assert 0.3 < silent < 0.7
    assert all(a is None or b is None or a.id != b.id for a, b in itertools.pairwise(got))


def test_a_clip_plays_only_on_the_turns_its_manifest_names():
    f = made(clip("sigh", hard=True), clip("hmm", hard=False, openness=[0, 1]), clip("exhale", after_disclosure=True))
    assert f.choose(moment(hard=True)).id == "sigh"
    f.last = None
    assert f.choose(moment(hard=False, openness=1)).id == "hmm"
    f.last = None
    assert f.choose(moment(hard=False, openness=3)) is None  # "exhale" needs a disclosure
    assert f.choose(moment(hard=False, openness=3, after_disclosure=True)).id == "exhale"
    assert f.choose(moment(hard=True, never=True)) is None


def test_the_moment_uses_labels_already_there_or_the_keyword_fallback():
    f = made()
    state = controller.State()
    assert f.moment(CASE, state, None, None, HARD).hard  # no labels yet: the controller's fallback
    assert not f.moment(CASE, state, None, {"sleep": 0.9}, HARD).hard  # labels win when they are there
    assert f.moment(CASE, state, None, {"identity_check": 0.8}, "Your name?").never
    g = controller.step(CASE, controller.State(), {"suicidal_thoughts": 0.97}, HARD, interrupted=False)
    assert "F09" in g.revealed
    assert f.moment(CASE, state, (HARD, g, {}), None, PLAIN).after_disclosure
    plain = controller.step(CASE, controller.State(), {"sleep": 0.9}, PLAIN, interrupted=False)
    assert not f.moment(CASE, state, (PLAIN, plain, {}), None, PLAIN).after_disclosure


# ------------------------------------------------------------------ playing

async def test_a_confirmed_turn_plays_a_clip_and_the_reply_or_the_student_stops_it():
    f = made(clip("a"))
    f._source = src = Source()
    done = asyncio.get_running_loop().create_future()
    done.set_result({"labels": {"suicidal_thoughts": 1.0}})
    assert f.turn_confirmed(CASE, controller.State(), None, done, HARD).id == "a"
    assert f.played
    await asyncio.sleep(0.01)
    assert src.frames and src.frames[0].sample_rate == 24000
    f.stop()  # the reply's first audio
    assert src.cleared == 1 and f._task.cancelled() or f._task.done()
    f.user_speaking()
    assert not f.played


async def test_no_clip_when_the_reply_text_is_already_on_its_way():
    f = made(clip("a"))
    f._source = Source()
    assert await tts_reads(f, ["Fine."]) == "Fine."  # a preemptive reply reached the TTS before the turn was confirmed
    assert f.turn_confirmed(CASE, controller.State(), None, None, HARD) is None and not f.played
    f.user_speaking()
    assert f.turn_confirmed(CASE, controller.State(), None, None, HARD).id == "a"


async def test_a_pending_labelling_call_is_not_waited_for():
    f = made(clip("hard", hard=True))
    f._source = Source()
    pending = asyncio.get_running_loop().create_future()  # the Decisions call is still out
    assert f.turn_confirmed(CASE, controller.State(), None, pending, HARD).id == "hard"  # fallback says risk
    assert not pending.done()


# ------------------------------------------------------------------ no double sigh

@pytest.mark.parametrize("chunks, heard", [
    (["[sighs] I", "'m up at four."], "I'm up at four."),
    (["[", "sigh", "s]", " ", "I'm up", " at four."], "I'm up at four."),
    ([" ", "[pause] ", "[quietly] No."], "No."),
    (["No. [pause] Never."], "No. [pause] Never."),  # only the opening tag goes
    (["[sighs]"], ""),
])
async def test_after_a_clip_the_reply_does_not_open_with_a_voice_tag(chunks, heard):
    f = made()
    f.played = True
    assert await tts_reads(f, chunks) == heard


async def test_without_a_clip_the_reply_keeps_its_tag():
    f = made()
    assert await tts_reads(f, ["[sighs] I", "'m up at four."]) == "[sighs] I'm up at four."


async def test_an_unclosed_bracket_is_spoken_as_written():
    f = made()
    f.played = True
    text = "[" + "x" * 60
    assert await tts_reads(f, [text[:10], text[10:]]) == text


# ------------------------------------------------------------------ in the Patient

async def test_a_clip_is_not_a_patient_turn(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    from livekit.agents import llm

    from trainr_agent import main

    posts = []
    p = main.Patient(CASE, lambda path, body, method="POST": posts.append((path, body)))
    p.sounds = made(clip("a"))
    p.sounds._source = Source()

    async def decide(text):
        return {"labels": controller.fallback_labels(text), "decisions_ms": 0}

    monkeypatch.setattr(p, "_decide", decide)
    p.begun.set()
    await p.on_user_turn_completed(llm.ChatContext(), llm.ChatMessage(role="user", content=[HARD]))
    assert p.sounds.played and p.sounds.last == "a"
    assert [b["speaker"] for path, b in posts if path == "turns"] == ["student"]
    assert not p.interrupted and p.state.interruptions == 0


async def test_livekit_reads_the_reply_through_the_transform_and_keeps_markdown_and_emoji_filters():
    from livekit.agents.voice.transcription.text_transforms import (
        _apply_text_transforms,
    )

    f = made()
    transforms = f.tts_text_transforms()
    assert transforms[:2] == ["filter_markdown", "filter_emoji"]  # AgentSession's defaults stay

    async def llm():
        for c in ["[sighs]", " I'm **up** at four."]:
            yield c

    f.played = True
    assert "".join([c async for c in _apply_text_transforms(llm(), transforms)]).strip() == "I'm up at four."


def test_a_silent_turn_lets_the_same_clip_come_again():
    f = made(clip("breath"))
    assert f.choose(moment()).id == "breath"
    assert f.choose(moment()) is None  # not on two turns in a row
    assert f.choose(moment()).id == "breath"
