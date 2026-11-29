import asyncio
from pathlib import Path

import yaml

from trainr_agent import avatar, controller

CASE = yaml.safe_load((Path(__file__).parents[2] / "scenarios/cases/depression_risk.yaml").read_text())
AGENT = CASE["patient_agent"]


def test_start_is_the_case_figure():
    m = avatar.message(CASE, avatar.START, 1)
    assert m["type"] == "avatar" and m["glide"] > 0 and m["turn"] == 1
    for k, v in m["signals"].items():
        assert v == AGENT["avatar_signals"][k]
    assert m["habits"] == AGENT["avatar_habits"]


def test_top_is_avatar_open():
    m = avatar.message(CASE, 3, 9)
    assert m["signals"] == AGENT["avatar_open"]["signals"]
    assert m["habits"] == AGENT["avatar_habits"]  # habits avatar_open does not name stay


def test_habits_hold_nothing_that_means_something():
    # a sigh, a nod, a smile or tears by chance reads as a fault: those come only as moments
    assert not set(AGENT["avatar_habits"]) & {"sigh", "nod", "held_smile", "holds_back_tears", "tears_well"}


def test_opening_up_raises_eye_contact_and_expression_step_by_step():
    seen = [avatar.message(CASE, o, 0)["signals"] for o in range(4)]
    for key in ("gaze_contact", "face_range"):
        values = [s[key] for s in seen]
        assert values == sorted(values) and len(set(values)) == 4, (key, values)
    assert seen[3]["gaze_contact"] < 0.7  # toward the default eye contact (SIGNALS in avatar.js), not to it


def test_guarded_never_makes_a_habit_negative():
    m = avatar.message(CASE, 0, 0)
    assert all(v >= 0 for v in m["habits"].values())


def test_a_start_more_or_less_open_than_normal_is_sent_at_once():
    assert avatar.at_start(CASE, controller.State(openness=avatar.START)) is None
    m = avatar.at_start(CASE, controller.State(openness=avatar.START + 1))
    assert m["glide"] == 0 and m["signals"]["gaze_contact"] > AGENT["avatar_signals"]["gaze_contact"]


def test_sent_only_when_openness_changes():
    st = controller.State(turn=4, openness=2)
    assert avatar.on_step(CASE, 2, st) is None
    assert avatar.on_step(CASE, 1, st)["signals"]["gaze_contact"] > AGENT["avatar_signals"]["gaze_contact"]


def test_case_without_avatar_open_sends_nothing():
    case = {"patient_agent": {"avatar_frames": "x", "avatar_signals": {"gaze_contact": 0.3}}}
    assert avatar.message(case, 3, 1) is None
    assert avatar.on_step(case, 1, controller.State(openness=2)) is None


def test_moves_with_controller_openness():
    st = controller.State(openness=avatar.START)
    warm = {"acknowledges_feelings": 0.95, "open_question": 0.9, "asks_patient": 0.95, "mood": 0.9}
    before = st.openness
    controller.step(CASE, st, warm, "That sounds really hard. How has your mood been?", False)
    m = avatar.on_step(CASE, before, st)
    assert st.openness == before + 1 and m["signals"]["face_range"] > AGENT["avatar_signals"]["face_range"]


# --- moments

PROBS = {"none": 0.05, "nod": 0.9, "look_down": 0.05}


def test_reaction_is_jevs_pick_when_sure():
    assert avatar.reaction(PROBS, {"asks_patient": 0.95}, 1) == "nod"
    assert avatar.reaction({"nod": 0.6, "none": 0.4}, {"asks_patient": 0.95}, 1) is None  # unsure
    assert avatar.reaction({"none": 0.95, "nod": 0.05}, {"asks_patient": 0.95}, 1) is None


def test_no_reaction_on_the_fallback():
    assert avatar.reaction(None, {"suicidal_thoughts": 1.0}, 1) is None  # keyword fallback: no manner


def test_reassurance_shows_although_it_asks_nothing():
    assert avatar.reaction({"look_away": 0.97, "none": 0.03}, {"asks_patient": 0.05}, 1) == "look_away"


def test_held_smile_only_once_he_has_opened_up():
    smile = {"held_smile": 0.9, "none": 0.1}
    assert avatar.reaction(smile, {"asks_patient": 0.9}, avatar.SMILE_FROM - 1) is None
    assert avatar.reaction(smile, {"asks_patient": 0.9}, avatar.SMILE_FROM) == "held_smile"


def test_reaction_question_offers_only_known_behaviours():
    js = (Path(__file__).parents[2] / "web/src/lib/avatar/avatar.js").read_text()
    names = set(avatar.REACTION["criteria"]) | set(avatar.SOUNDS.values()) | {avatar.AFTER_LINE, *avatar.AFTER_EMOTION.values()}
    for name in names - {"none"}:
        assert f"  {name}: {{" in js, name


def test_sounds_by_clip_name_and_tag():
    assert avatar.for_sound("sigh_deep") == avatar.for_sound("sigh_2") == avatar.for_sound("exhale_3") == "sigh"
    assert avatar.for_sound("dunno") == "look_down" and avatar.for_sound("lets_see") == "look_away"
    assert avatar.for_sound("[sighs]") == "sigh" and avatar.for_sound("[crying]") == "tears_well"
    assert avatar.for_sound("uh") is None and avatar.for_sound("[inhales]") is None
    assert avatar.for_sound("[annoyed]") is None  # an irritated line has its Cue's own moment


def test_after_a_hard_line_he_looks_down():
    assert avatar.after_line(CASE, "C1") == "holds_back_tears"  # his saddest line: the interview's only tears
    assert avatar.after_line(CASE, "C2") == avatar.after_line(CASE, "C3") == "look_down"
    assert avatar.after_line(CASE, "M1") is None  # irritability: its own moment
    assert avatar.after_line(CASE, None) is None


def moments():
    t, sent = [0.0], []
    return avatar.Moments(sent.append, lambda: t[0]), t, sent


def test_one_reaction_per_turn_and_spaced_out():
    m, t, sent = moments()
    assert m("nod", 3, "reaction") and not m("lips_press", 3, "reaction")
    t[0] = avatar.COOLDOWN_S - 1
    assert not m("nod", 4, "reaction")  # too soon: dropped, not queued
    t[0] = avatar.COOLDOWN_S + 1
    assert m("nod", 5, "reaction")
    assert [x["name"] for x in sent] == ["nod", "nod"]
    assert sent[0] == {"type": "avatar_moment", "name": "nod", "turn": 3, "reason": "reaction", "at": "now"}


def test_sound_moments_always_go_but_one_sigh_at_a_time():
    m, _, _ = moments()
    m("nod", 1, "reaction")
    assert m("sigh", 1, "[sighs]", "voice_start", gated=False)  # right after a reaction: the sound plays anyway
    assert not m("sigh", 1, "[sighs]", "voice_start", gated=False)
    assert not m(None, 1, "uh", gated=False)
    assert not m("nod", 2, "reaction")  # the sigh just went


def test_moments_are_recorded_once_per_turn():
    m, _, _ = moments()
    m("nod", 1, "reaction")
    m("look_down", 2, "after C1", "voice_end", gated=False)
    assert [x["name"] for x in m.take(1)] == ["nod"] and m.take(1) == []
    assert [x["at"] for x in m.take(2)] == ["voice_end"]


# --- in the Patient (main.py)

def patient(monkeypatch, posts=None):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test")  # main.Patient builds the Jev client
    from trainr_agent import main

    p = main.Patient(CASE, lambda path, body, method="POST": (posts if posts is not None else []).append((path, body)))
    sent = []
    p.send, p.moments = sent.append, avatar.Moments(sent.append, lambda: 0.0)
    return p, sent


def speak(monkeypatch, p, chunks):
    from livekit.agents import Agent

    async def tts(agent, text, settings):
        async for _ in text:
            pass
        yield "frame"

    monkeypatch.setattr(Agent.default, "tts_node", tts)

    async def reply():
        for c in chunks:
            yield c

    async def run():
        return [f async for f in p.tts_node(reply(), None)]

    return run()


async def test_a_reply_opening_with_a_sigh_sighs_on_the_face_and_a_hard_line_ends_looking_down(monkeypatch):
    p, sent = patient(monkeypatch)
    assert p.faces
    p.reply_tag, p.reply_cue = "[sighs]", "C1"  # the reply carries C1, sadness
    assert await speak(monkeypatch, p, ["I've been", " low."]) == ["frame"]
    assert [(m["name"], m["at"]) for m in sent] == [("holds_back_tears", "voice_end"), ("sigh", "voice_start")]


async def test_a_plain_reply_shows_nothing(monkeypatch):
    p, sent = patient(monkeypatch)
    await speak(monkeypatch, p, ["Fine, ", "I suppose."])
    assert sent == []


async def test_the_reaction_goes_before_the_reply_and_into_the_turn_record(monkeypatch):
    from livekit.agents import llm

    posts = []
    p, sent = patient(monkeypatch, posts)

    async def decide(key, text):
        return {"labels": {"asks_patient": 0.95, "acknowledges_feelings": 0.95}, "decisions_ms": 0,
                "reaction": {"nod": 0.92, "none": 0.08}}

    monkeypatch.setattr(p, "_decide", decide)
    p.begun.set()
    await p.on_user_turn_completed(llm.ChatContext(), llm.ChatMessage(role="user", content=["That sounds hard."]))
    await asyncio.gather(*p._tasks)
    assert [m["name"] for m in sent if m["type"] == "avatar_moment"] == ["nod"]
    student = next(b for path, b in posts if path == "turns")
    assert [m["name"] for m in student["metrics"]["avatar"]] == ["nod"]


async def test_no_reaction_on_the_fallback_labels(monkeypatch):
    from livekit.agents import llm

    p, sent = patient(monkeypatch)

    async def decide(key, text):
        return {"labels": controller.fallback_labels(text), "decisions_ms": 0, "reaction": None}

    monkeypatch.setattr(p, "_decide", decide)
    p.begun.set()
    await p.on_user_turn_completed(llm.ChatContext(), llm.ChatMessage(role="user", content=["Do you want to die?"]))
    await asyncio.gather(*p._tasks)
    assert not [m for m in sent if m["type"] == "avatar_moment"]
