import asyncio
import itertools
import random
import time
import types
from array import array
from collections import Counter
from pathlib import Path

import pytest
import yaml

from trainr_agent import controller, fillers

CASES = Path(__file__).resolve().parents[2] / "scenarios" / "cases"
CASE = yaml.safe_load((CASES / "depression_risk.yaml").read_text())
ON = {"PATIENT_FILLERS": "1"}
HARD = "Have you had any thoughts of ending your life?"
PLAIN = "And how have you been sleeping?"
RISK = {"suicidal_thoughts", "suicide_plan_intent_means", "past_self_harm_attempts", "risk_vague"}


def clip(id, kind=None, says="", seconds=0.02):
    return fillers.Clip(id, kind or id, b"\x00\x10" * int(24000 * seconds), 24000, says)  # every sample is 4096


def kind(id, p=1.0, when=None, never_on=()):
    return fillers.Kind(id, f"when {id} fits", p, {} if when is None else when, frozenset(never_on))


REPEATS = fillers.Kind("word", "a word said all the time", 1.0, {}, may_repeat=True)  # like "um"/"hmm"


async def no_model(text):
    raise RuntimeError("the decision model is down")


class Source:
    def __init__(self):
        self.frames, self.cleared = [], 0

    async def capture_frame(self, frame):
        self.frames.append(frame)
        await asyncio.sleep(0.001)

    def clear_queue(self):
        self.cleared += 1

    async def wait_for_playout(self):
        pass


def made(*clips, kinds=None, seed=0, decide=no_model, usual=None):
    """Fillers with one always-fitting kind per clip kind, unless `kinds` says otherwise."""
    kinds = kinds or [kind(k) for k in dict.fromkeys(c.kind for c in clips)]
    f = fillers.Fillers(list(clips), kinds, never_on={"identity_check", "closing"}, ask="Which sound?", none="No sound.",
                        usual=usual, rng=random.Random(seed), decide=decide)
    f._source = Source()
    return f


def real(seed=0, decide=no_model):
    f = fillers.load("depression_risk", env=ON, rng=random.Random(seed), decide=decide)
    f._source = Source()
    return f


def moment(openness=1, after_disclosure=False, hit=(), asks=True):
    return fillers.Moment(openness, after_disclosure, frozenset(hit), asks)


async def turn(f, text=PLAIN, *, heard="", labels=None, last=None):
    """One student turn as the session reports it: speaking, heard, stopped, confirmed. Returns the clip played."""
    f.user_speaking()
    f.heard(heard)
    f.user_stopped()
    if task := f.turn_confirmed(CASE, controller.State(), last, labels, text):
        await task
    return f.last if f.played else None


async def tts_reads(f: fillers.Fillers, chunks: list[str]) -> str:
    async def gen():
        for c in chunks:
            yield c
    return "".join([c async for c in f.after_clip(gen())])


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
    assert len(ids) == len(set(ids)) >= 8
    assert all(0.3 < c.seconds and c.pcm.strip(b"\0") for c in f.clips)
    assert all(c.seconds <= fillers.LONGEST_S for c in f.clips if c.says)  # a word ends before the reply
    assert all(c.seconds <= 1.5 for c in f.clips)  # a sigh may run on: the reply waits for it
    used = set(f.never_on) | {x for k in f.kinds for x in k.never_on}
    used |= {x for k in f.kinds for r in k.rules for x in r.get("labels", [])}
    assert not used - set(controller.TOPICS | controller.MANNER) - set(fillers.GUESS)  # no label is misspelt


def test_the_depression_case_has_words_that_stay_away_from_risk_and_never_say_yes_or_no():
    f = fillers.load("depression_risk", env=ON)
    kinds = {k.id: k for k in f.kinds}
    spoken = [c for c in f.clips if c.says]
    assert len(spoken) >= 5 and len(spoken) < len(f.clips)
    for c in spoken:
        assert RISK <= kinds[c.kind].never_on, c.id
        assert not set(c.says.split()) & {"yes", "yeah", "yep", "no", "nope", "nah", "not"}, c.id


def test_a_manifest_with_a_mistake_is_refused():
    with pytest.raises(ValueError):
        made(clip("a"), kinds=[kind("a", when={"opennes": [0, 1]})])  # a misspelt rule key
    with pytest.raises(ValueError):
        made(clip("a"), kinds=[kind("a"), kind("b")])  # a kind without a clip
    with pytest.raises(ValueError):
        made(clip("a", "none"))  # "none" is the model's way to say no sound
    with pytest.raises(ValueError):
        made(clip("a"), usual="b")  # the usual kind is not one of the kinds
    with pytest.raises(ValueError):
        made(clip("well", says="well"), usual="well")  # a word cannot be the sound that comes on any turn


# ------------------------------------------------------------------ the decision model

def test_the_question_offers_no_sound_and_every_kind_in_the_sdks_shape():
    from typesafe_sdk._core.question_types import Choice

    f = fillers.load("depression_risk", env=ON)
    q = f.question()
    Choice.model_validate(q)  # the SDK's own check of a choice question
    assert list(q["criteria"]) == ["none", *(k.id for k in f.kinds)]
    assert len(q["instructions"]) > 40
    assert all(len(d) > 40 and "\n" not in d for d in q["criteria"].values())


async def test_the_models_answer_is_read_from_jevs_choice():
    from typesafe_sdk._core.response_types import SystemOneResponse

    def response(answers):
        return SystemOneResponse.model_validate({"answers": answers, "model": "jev-1.14.0",
                                               "usage": {"input_tokens": 1, "output_tokens": 1}})

    sent, answers = [], [
        response({"filler": {"type": "choice", "choice": "sigh", "confidence": 0.7,
                             "probabilities": {"sigh": 0.7, "none": 0.3}}}),
        response({}),
        response({"filler": {"type": "choice", "choice": "sigh", "confidence": 0.7, "probabilities": {}}})]

    class Jev:
        async def system_one(self, **kw):
            sent.append(kw)
            return answers.pop(0)

    f = made(clip("sigh"))
    f._client = Jev()
    f._patient_said = "Not great."
    assert await f._ask_jev("How have you been") == {"sigh": 0.7, "none": 0.3}
    assert sent[0]["model"] == "jev-1.14.0" and sent[0]["questions"] == {"filler": f.question()}
    assert 'last said: "Not great."' in sent[0]["state"] and 'now says: "How have you been"' in sent[0]["state"]
    assert await f._ask_jev("How have you been") is None  # no answer: the rules pick
    assert await f._ask_jev("How have you been") == {"sigh": 1.0}  # only the pick itself came back


def test_a_kinds_weight_multiplies_its_odds_whoever_picks():
    f = made(clip("a"), clip("a2", "a"), clip("b"), clip("b2", "b"),
             kinds=[kind("a"), fillers.Kind("b", "when b fits", 1.0, {}, frozenset(), 3.0)])
    assert all(f.pick(moment(), {"a": 0.6, "b": 0.4}).kind == "b" for _ in range(100))  # 0.4 x 3 beats 0.6
    by_rules = Counter(f.pick(moment()).kind for _ in range(4000))
    assert 2.5 < by_rules["b"] / by_rules["a"] < 3.5


def test_a_kind_waits_its_min_gap_and_the_next_most_likely_one_comes():
    f = made(clip("a"), clip("a2", "a"), clip("b"), clip("b2", "b"),
             kinds=[fillers.Kind("a", "", 1.0, {}, frozenset(), 1.0, 3), kind("b")])
    got = [f.pick(moment(), {"a": 0.9, "b": 0.1}).kind for _ in range(6)]
    assert got == ["a", "b", "b", "a", "b", "b"]


def test_the_rules_pick_when_nothing_the_model_named_may_play():
    f = made(clip("a"), clip("b"), kinds=[kind("a"), kind("b")])
    for _ in range(50):
        f.last = "a"  # a played on the previous turn, and a has no other clip
        assert f.pick(moment(), {"a": 0.95, "b": 0.05}).kind == "b"


def test_the_picks_reuse_the_client_they_are_given():
    jev = object()
    assert fillers.load("depression_risk", env=ON, client=jev)._client is jev


async def test_the_decision_model_is_asked_when_the_student_stops_and_again_on_the_whole_turn():
    asked = []

    async def decide(text):
        asked.append(text)
        return {"none": 0.05, "sigh": 0.9, "breath": 0.05}

    f = made(clip("in", "breath"), clip("sigh"), decide=decide)
    assert await turn(f, HARD, heard="Have you had any thoughts of ending") == "sigh"
    assert asked == ["Have you had any thoughts of ending", HARD]  # the last words came after it stopped
    asked.clear()
    await turn(f, HARD, heard=HARD)
    assert asked == [HARD]  # nothing new at confirmation: not asked twice


async def test_the_newest_pick_wins_the_words_that_come_in_after_the_stop_are_asked_about():
    """Live 2026-11-29: "How have you been" got a sigh; "How have you been sleeping?" gets hmm/um."""
    async def decide(text):
        await asyncio.sleep(0.01)
        return {"sigh": 0.9, "think": 0.1} if "sleeping" not in text else {"think": 0.9, "sigh": 0.1}

    f = made(clip("in", "breath"), clip("sigh"), clip("hmm", "think", says="hmm"), decide=decide)
    f._may_ask = True
    f.user_speaking()
    f.heard("And how have you been")
    f.user_stopped()
    f.heard(PLAIN)  # the final transcript, before the turn is confirmed
    await asyncio.sleep(0.03)
    assert [a for a, _ in f._asks] == ["And how have you been", PLAIN]
    await f.turn_confirmed(CASE, controller.State(), None, None, PLAIN)
    assert f.last == "hmm"


async def test_with_no_whole_turn_pick_in_time_an_earlier_one_is_taken(monkeypatch):
    monkeypatch.setattr(fillers, "REASK_S", 0.02)

    async def decide(text):
        if text == PLAIN:
            await asyncio.sleep(0.5)
        return {"sigh": 1.0}

    f = made(clip("in", "breath"), clip("sigh"), kinds=[kind("breath"), kind("sigh", when=[])], decide=decide)
    assert await turn(f, PLAIN, heard="And how have you been") == "sigh"  # the early pick, not the rules
    f._unanswered.cancel()


def test_a_first_only_kind_is_never_a_stand_in_for_the_model_s_choice():
    sigh = fillers.Kind("sigh", first_only=True)
    f = made(clip("well", says="well"), clip("sigh"), clip("hmm", "think", says="hmm"),
             kinds=[kind("well"), sigh, kind("think")])
    assert f.pick(moment(), {"well": 0.5, "sigh": 0.4, "think": 0.1}).kind == "well"
    # "well" just came, so it may not: the next most likely is the sigh, which only plays as the first choice
    assert f.pick(moment(), {"well": 0.5, "sigh": 0.4, "think": 0.1}).kind == "think"
    assert f.pick(moment(), {"sigh": 0.6, "well": 0.3, "think": 0.1}).kind == "sigh"  # its own pick: it plays
    f = made(clip("sigh"), clip("in", "breath"), kinds=[fillers.Kind("sigh", when={}, first_only=True), kind("breath")])
    assert f.pick(moment(), {"so": 0.9, "breath": 0.01}).kind == "breath"  # nothing named may play: no sigh by the rules
    assert {f.pick(moment()).kind for _ in range(50)} >= {"sigh"}  # the model did not answer: the rules may draw it


def test_a_kind_the_model_barely_considers_is_never_drawn():
    f = made(clip("a"), clip("a2", "a"), clip("b"))
    assert {f.pick(moment(), {"a": 0.92, "b": 0.08}).kind for _ in range(200)} == {"a"}


def test_the_model_can_say_no_sound_and_its_most_likely_kind_is_taken():
    f = made(clip("a"), clip("a2", "a"), clip("b"), clip("b2", "b"))
    assert f.pick(moment(), {"none": 1.0}) is None
    assert all(f.pick(moment(), {"none": 0.5, "a": 0.3, "b": 0.2}) is None for _ in range(100))
    assert all(f.pick(moment(), {"none": 0.2, "a": 0.3, "b": 0.5}).kind == "b" for _ in range(100))  # not drawn


def test_the_model_may_pick_a_sound_where_the_rules_stay_silent():
    f = made(clip("a"), kinds=[kind("a", when=[])])  # no rule: only the model picks this kind
    assert f.pick(moment()) is None
    assert f.pick(moment(asks=False), {"a": 1.0}).id == "a"  # "That sounds really hard." asks nothing, yet may get a sigh


async def test_the_rules_pick_when_the_model_is_slow_and_the_wait_is_short(monkeypatch):
    monkeypatch.setattr(fillers, "WAIT_S", 0.03)
    monkeypatch.setattr(fillers, "REASK_S", 0.03)

    async def slow(text):
        await asyncio.sleep(0.5)
        return {"sigh": 1.0}

    f = made(clip("in", "breath"), clip("sigh"), kinds=[kind("breath"), kind("sigh", when=[])], decide=slow)
    t0 = time.monotonic()
    assert await turn(f, PLAIN, heard="And how have you been") == "in"  # by the rules, which never pick this "sigh"
    assert 0.03 <= time.monotonic() - t0 < 0.3
    f._unanswered.cancel()


async def test_a_model_that_is_down_is_not_waited_for(monkeypatch):
    monkeypatch.setattr(fillers, "WAIT_S", 0.3)
    calls = []

    async def down(text):
        calls.append(text)
        await asyncio.sleep(0 if len(calls) == 1 else 0.1)
        raise RuntimeError("403")

    f = made(clip("a"), clip("b", "a"), decide=down)
    assert await turn(f, PLAIN, heard="And how") and f._model_ok is False  # the first failure is found out by waiting
    t0 = time.monotonic()
    assert await turn(f, PLAIN, heard="And how") and time.monotonic() - t0 < 0.05  # the second answer is still out
    await f._unanswered
    # the first turn was asked about twice (when it stopped, then whole); the second only when it stopped: it is still
    # asked, so it is used again once it is back, but not again at confirmation while it is down
    assert calls == ["And how", PLAIN, "And how"]


# ------------------------------------------------------------------ turns that get no sound

@pytest.mark.parametrize("text", ["Thank you.", "Oh, no.", "I-", "Okay.", "That sounds really hard."])
async def test_by_the_rules_a_turn_that_asks_nothing_stays_silent(text):
    f = made(clip("a"))
    assert await turn(f, text) is None
    assert await turn(f, PLAIN) == "a"


@pytest.mark.parametrize("text", ["Can you confirm your full name and date of birth?", "Okay, take care. Goodbye."])
async def test_an_identity_check_or_a_goodbye_gets_no_sound_whoever_picks(text):
    async def decide(text):
        return {"a": 1.0}

    f = made(clip("a"), decide=decide)
    assert await turn(f, text, heard=text) is None
    assert await turn(made(clip("a")), text) is None
    assert await turn(made(clip("a"), usual="a"), text) is None  # not the usual sound either


async def test_with_a_usual_kind_a_turn_left_without_a_sound_gets_that_one():
    f = made(clip("in", "breath"), clip("out", "breath"), clip("well", says="well"), usual="breath",
             kinds=[kind("breath", p=0.0), kind("well", p=0.0, never_on={"mood"})])  # p 0: no kind is ever voiced
    got = [f.pick(moment()) for _ in range(6)]
    assert [c.id for c in got] in (["in", "out"] * 3, ["out", "in"] * 3)
    assert f.pick(moment(asks=False)).kind == "breath"  # a remark is answered too, after 1.8 s like any turn
    assert f.pick(moment(), {"none": 1.0}).kind == "breath"  # the model's "none": no other sound
    assert await turn(f, "Thank you.") in ("in", "out")
    f.stop()
    lone = made(clip("in", "breath"), usual="breath")
    assert [bool(lone.pick(moment())) for _ in range(3)] == [True, False, True]  # still never twice in a row


async def test_a_turn_confirmed_late_gets_no_sound():
    f = made(clip("a"))
    f.user_speaking()
    f.user_stopped()
    f._stopped -= fillers.REPLY_S  # the end-of-turn model waited: the reply is ready, a clip would be cut at once
    assert f.turn_confirmed(CASE, controller.State(), None, None, PLAIN) is None and not f.played
    f.user_speaking()  # confirmed while the student is, as far as the VAD knows, still speaking
    assert f.turn_confirmed(CASE, controller.State(), None, None, PLAIN) is None and not f.played
    assert await turn(f, PLAIN) == "a"


async def test_a_turn_slow_to_be_confirmed_gets_a_breath_before_it_is(monkeypatch):
    monkeypatch.setattr(fillers, "EARLY_S", 0.02)
    f = made(clip("in", "breath", seconds=1.0), clip("well", says="well"), usual="breath")
    f.user_speaking()
    f.heard("And how have you been sleeping")
    f.user_stopped()
    await asyncio.sleep(0.04)  # the end-of-turn model is still unsure
    assert f.played and f.last == "in" and f.playing
    f._stopped -= fillers.REPLY_S  # confirmed at max_delay
    assert f.turn_confirmed(CASE, controller.State(), None, None, PLAIN) is None  # the breath was the turn's sound
    assert f.played and f.last == "in"  # so the reply still loses an opening [sighs]
    f.stop()


async def test_no_early_breath_when_the_turn_is_confirmed_in_time_or_the_student_goes_on(monkeypatch):
    monkeypatch.setattr(fillers, "EARLY_S", 0.05)
    f = made(clip("in", "breath"), clip("out", "breath"), usual="breath")
    assert await turn(f, PLAIN, heard="And how") in ("in", "out")  # confirmed at once: one sound
    first = f.last
    await asyncio.sleep(0.08)
    assert f.last == first  # no second one
    f.user_speaking()
    f.heard("And how")
    f.user_stopped()
    f.user_speaking()  # only a pause: the student goes on
    await asyncio.sleep(0.08)
    assert not f.played and not f.playing


async def test_no_early_breath_before_the_interview_or_for_a_name_check_or_noise(monkeypatch):
    monkeypatch.setattr(fillers, "EARLY_S", 0.02)
    for heard, ready in [("One two three four", False), ("Could you tell me your full name", True), ("", True)]:
        f = made(clip("in", "breath"), usual="breath")
        f.user_speaking()
        f.heard(heard)
        f.user_stopped(ask=ready)
        await asyncio.sleep(0.04)
        assert not f.played, heard
    f = made(clip("in", "breath"))  # a case without a usual kind: no early sound
    f.user_speaking()
    f.heard("And how")
    f.user_stopped()
    await asyncio.sleep(0.04)
    assert not f.played


async def test_a_word_plays_only_if_it_ends_before_the_reply():
    f = made(clip("well", "word", says="well", seconds=0.8), clip("hmm", "word", says="hmm", seconds=0.5),
             clip("breath", seconds=0.8), kinds=[REPEATS, kind("breath")])
    got = []
    for _ in range(30):
        f.user_speaking()
        f.user_stopped()
        f._stopped -= fillers.REPLY_S - 0.6  # confirmed late, as with a long endpointing delay: 0.6 s until the reply
        await f.turn_confirmed(CASE, controller.State(), None, None, PLAIN)
        got.append(f.last)
    f.stop()
    assert set(got) == {"hmm", "breath"}  # "well" would be cut off; a breath only fades
    assert {(await turn(f, PLAIN)) for _ in range(30)} == {"well", "hmm", "breath"}  # confirmed at once: all fit
    f.stop()


async def test_one_sound_per_stretch_of_silence():
    f = made(clip("a"), clip("b", "a"))
    assert await turn(f, PLAIN)
    assert f.turn_confirmed(CASE, controller.State(), None, None, PLAIN) is None  # confirmed again, no new speech
    assert f.played  # the reply still follows the first clip


@pytest.mark.parametrize("text", [HARD, "Are you safe at the moment?", "Have you ever tried to harm yourself?",
                                  "Do you have tablets at home?", "Do you ever feel that life isn't worth living?",
                                  "Have things ever got so bad that you thought about not being here anymore?"])
def test_words_never_come_before_an_answer_about_risk(text):
    f = real()
    m = f.moment(CASE, controller.State(), None, None, text)  # no Decisions labels: keywords only
    words = {"none": 0.1, "think": 0.3, "open": 0.3, "unsure": 0.15, "recall": 0.15}  # a model that wrongly wants words
    got = [f.pick(m) for _ in range(300)] + [f.pick(m, words) for _ in range(300)]
    assert {c.says for c in got if c} == {""}  # breaths and sighs, and only by the rules


# ------------------------------------------------------------------ the rules, variety

def test_a_kind_is_drawn_by_the_rules_only_on_the_turns_its_when_names():
    f = made(clip("sigh"), clip("well"), kinds=[
        kind("sigh", when=[{"labels": ["mood"]}, {"after_disclosure": True}]),
        kind("well", when={"labels": ["open_question"], "openness": [1, 3]})])

    def drawn(**known):
        f.last = None
        c = f.pick(moment(**known))
        return c and c.id

    assert drawn(hit={"mood"}) == "sigh"
    assert drawn(after_disclosure=True) == "sigh"  # one rule of a list is enough
    assert drawn(hit={"open_question"}) == "well"
    assert drawn(hit={"open_question"}, openness=0) is None  # every key of a rule must hold
    assert drawn(hit={"sleep"}) is None
    assert drawn(hit={"mood"}, asks=False) is None


def test_the_moment_reads_labels_already_there_keywords_and_the_last_reply():
    f = made(clip("a"))
    state = controller.State()
    assert "suicidal_thoughts" in f.moment(CASE, state, None, None, HARD).hit  # no labels yet: the controller's fallback
    m = f.moment(CASE, state, None, {"sleep": 0.9, "mood": 0.2}, PLAIN)
    assert {"sleep", "open_question"} <= m.hit and "mood" not in m.hit and m.asks
    assert {"recall", "open_question"} <= f.moment(CASE, state, None, None, "Okay. And how long has that been going on?").hit
    assert "reasons" in f.moment(CASE, state, None, None, "Why do you think that is?").hit
    assert "risk_vague" in f.moment(CASE, state, None, None, "Are you safe at the moment?").hit
    assert f.moment(CASE, state, None, None, "Tell me a bit more about that.").asks
    assert not f.moment(CASE, state, None, {"acknowledges_feelings": 0.9}, "That sounds really hard.").asks
    g = controller.step(CASE, controller.State(), {"suicidal_thoughts": 0.97}, HARD, interrupted=False)
    assert "F09" in g.revealed
    assert f.moment(CASE, state, (HARD, g, {}), None, PLAIN).after_disclosure
    plain = controller.step(CASE, controller.State(), {"sleep": 0.9}, PLAIN, interrupted=False)
    assert not f.moment(CASE, state, (PLAIN, plain, {}), None, PLAIN).after_disclosure


def test_never_the_same_clip_twice_in_a_row():
    f = made(clip("a"), clip("b", "a"))
    got = [f.pick(moment()).id for _ in range(6)]
    assert got in (["a", "b"] * 3, ["b", "a"] * 3)


def test_a_silent_turn_lets_the_same_clip_come_again():
    f = made(clip("breath"))
    assert f.pick(moment()).id == "breath"
    assert f.pick(moment()) is None  # not on two turns in a row
    assert f.pick(moment()).id == "breath"


def test_of_the_takes_of_a_word_the_longest_that_ends_in_time_plays():
    f = made(clip("um", "word", says="um", seconds=0.7), clip("um_short", "word", says="um", seconds=0.5),
             clip("hmm", "word", says="hmm", seconds=0.5), kinds=[REPEATS])
    assert [f.pick(moment()).id for _ in range(4)] in (["um", "hmm"] * 2, ["hmm", "um"] * 2)  # the short take is not needed
    f.last = None
    assert [f.pick(moment(), room=0.6).id for _ in range(4)] in (["um_short", "hmm"] * 2, ["hmm", "um_short"] * 2)
    f.last = "um"
    assert f.pick(moment(), room=0.6).id == "hmm"  # not "um" again in its other take


def test_a_word_does_not_come_again_within_three_turns_and_the_next_best_comes():
    f = made(clip("well", "well", says="well"), clip("so", "so", says="so"), clip("hmm", "word", says="hmm"),
             clip("um", "word", says="um"), kinds=[kind("well"), kind("so"), REPEATS])
    odds = {"well": 0.6, "so": 0.3, "word": 0.1}
    got = [f.pick(moment(), odds).kind for _ in range(8)]
    assert got == ["well", "so", "word", "word", "well", "so", "word", "word"]  # "well" again only after three turns


def test_hmm_and_um_may_come_again_soon():
    f = made(clip("hmm", "word", says="hmm"), clip("um", "word", says="um"), kinds=[REPEATS])
    assert [f.pick(moment()).says for _ in range(6)] in (["hmm", "um"] * 3, ["um", "hmm"] * 3)


def test_some_turns_get_no_sound():
    f = made(clip("a"), clip("a2", "a"), kinds=[kind("a", p=0.5)], seed=1)
    silent = sum(f.pick(moment()) is None for _ in range(400)) / 400
    assert 0.4 < silent < 0.6


def test_the_depression_case_varies_its_sounds_by_the_rules():
    f = real(seed=3)
    asks = [PLAIN, "Tell me a bit more about that.", "How long has this been going on?", "Why do you think that is?",
            "Do you drink alcohol?", "How has your mood been?", "What do you do for work?"]
    got = [f.pick(f.moment(CASE, controller.State(), None, None, asks[i % len(asks)])) for i in range(700)]
    played = Counter(c.sound for c in got if c)
    assert sum(played.values()) == len(got)  # no reply follows dead silence
    kinds = Counter(c.kind for c in got)
    breaths, words = kinds["breath"] / len(got), sum(n for k, n in kinds.items() if k not in ("breath", "sigh")) / len(got)
    assert 0.2 < breaths < 0.45 and words > 0.55  # mostly a word, a breath or a sigh before the others
    model_only = {"deep_sigh", "so", "you_know", "honestly", "i_mean"}  # only Jev, or after a disclosure
    assert set(played) == {c.sound for c in f.clips if c.kind not in model_only}  # the rest each get their turn
    assert not kinds["deep_sigh"] and kinds["sigh"] < 0.1 * len(got)  # a light sigh at work, never a deep one
    assert max(played.values()) < 0.2 * sum(played.values())  # and no recording is a habit
    assert all(a is None or b is None or a.sound != b.sound for a, b in itertools.pairwise(got))
    assert all(c.seconds == max(o.seconds for o in f.clips if o.sound == c.sound) for c in got if c)  # no short take


def test_the_depression_case_sighs_where_it_fits_a_deep_sigh_may_follow_a_light_one_but_not_the_other_way():
    light = ("Do you ever feel like you're a burden to people?", {"self_worth_guilt": 0.9}, "sigh")
    deep = ("How do you feel about the future?", {"hopelessness_future": 0.9}, "deep_sigh")

    def kinds(turns):
        f = real(seed=3)
        return [f.pick(f.moment(CASE, controller.State(), None, labels, text), {kind: 0.9, "breath": 0.1}).kind
                for text, labels, kind in turns]

    assert kinds([light] * 100) == ["sigh", "breath"] * 50  # the same sigh never on two turns in a row
    assert kinds([deep] * 6) == ["deep_sigh", "breath"] * 3
    assert kinds([light, deep]) == ["sigh", "deep_sigh"]  # the question got harder: a deeper sigh may follow
    assert kinds([deep, light, light]) == ["deep_sigh", "breath", "sigh"]  # a light one right after a deep one sounds off
    f = real(seed=3)
    got = [f.pick(f.moment(CASE, controller.State(), None, labels, text), {kind: 0.9, "breath": 0.1})
           for text, labels, kind in [light] * 100]
    assert {c.id for c in got if c.kind == "sigh"} == {"sigh_3", "sigh_light"}  # the two light ones take turns
    mood = [f.pick(f.moment(CASE, controller.State(), None, {"mood": 0.9}, "How has your mood been?")) for _ in range(200)]
    assert not any(c.kind in ("sigh", "deep_sigh") for c in mood)  # the rules give a plain mood question none


def test_the_depression_case_still_has_words_for_a_turn_confirmed_after_a_second():
    f = real(seed=3)
    room = fillers.REPLY_S - 0.75  # endpointing min_delay 1.0: confirmed 0.75 s after the student stopped (VAD)
    asks = [PLAIN, "Tell me a bit more about that.", "How long has this been going on?", "Why do you think that is?"]
    got = [f.pick(f.moment(CASE, controller.State(), None, None, asks[i % len(asks)]), room=room) for i in range(400)]
    assert {c.says for c in got if c} == {"", "hmm", "um", "well", "dunno"}  # "I dunno", "let's see" too long
    assert all(c.seconds <= room for c in got if c and c.says)  # and each ends before the reply


# ------------------------------------------------------------------ playing

async def test_a_confirmed_turn_plays_a_clip_and_the_replys_first_audio_cuts_it():
    f = made(clip("a", seconds=2.0))
    done = asyncio.get_running_loop().create_future()
    done.set_result({"labels": {"suicidal_thoughts": 1.0}})
    assert await turn(f, HARD, labels=done) == "a" and f.playing
    await asyncio.sleep(0.01)
    assert f._source.frames and f._source.frames[0].sample_rate == 24000
    f.stop()  # the reply's first audio
    await asyncio.sleep(0.01)
    assert f._source.cleared == 1 and not f.playing and len(f._source.frames) < 100


async def test_a_clip_fades_out_when_the_student_speaks():
    f = made(clip("a", seconds=2.0))
    assert await turn(f, PLAIN) == "a"
    await asyncio.sleep(0.01)
    f.user_speaking()
    sent = len(f._source.frames)
    await asyncio.sleep(0.05)
    tail = array("h", b"".join(bytes(fr.data) for fr in f._source.frames[sent:]))
    assert not f.playing and len(tail) == int(24000 * fillers.FADE_S)
    assert tail[0] == 4096 and tail[-1] < 100 and all(a >= b for a, b in itertools.pairwise(tail))
    assert f._source.cleared == 0  # nothing is dropped: what was sent plays out, then the fade


async def test_the_reply_waits_for_the_clip_to_end_and_a_short_gap():
    f = made(clip("a", seconds=0.2))
    assert await turn(f, PLAIN) == "a"
    t0 = time.monotonic()
    await f.reply_audio()  # the reply's first audio is ready while the breath still plays
    waited = time.monotonic() - t0
    assert not f.playing and len(f._source.frames) == 10  # every frame of the clip was sent: it was not cut short
    assert f._ended and time.monotonic() - f._ended >= fillers.GAP_S - 0.01 and waited >= fillers.GAP_S
    t0 = time.monotonic()
    await f.reply_audio()  # the clip ended more than GAP_S ago: no more waiting
    assert time.monotonic() - t0 < 0.02


async def test_no_clip_when_the_reply_is_already_sounding():
    f = made(clip("a"), clip("b", "a"))
    f.user_speaking()
    f.user_stopped()
    await f.reply_audio()  # a reply made in advance (pregen.py) sounded before the turn was confirmed
    assert f.turn_confirmed(CASE, controller.State(), None, None, PLAIN) is None and not f.played
    assert await turn(f, PLAIN)


async def test_no_clip_when_the_reply_sounds_while_the_model_is_awaited():
    async def slow(text):
        await asyncio.sleep(0.05)
        return {"a": 1.0}

    f = made(clip("a"), decide=slow)
    f.user_speaking()
    f.heard("And how have you")
    f.user_stopped()
    task = f.turn_confirmed(CASE, controller.State(), None, None, PLAIN)
    await f.reply_audio()
    await task
    assert not f.played and not f._source.frames


async def test_a_pending_labelling_call_is_not_waited_for():
    f = made(clip("sigh"), kinds=[kind("sigh", when={"labels": ["suicidal_thoughts"]})])
    pending = asyncio.get_running_loop().create_future()  # the Decisions labels are still out
    assert await turn(f, HARD, labels=pending) == "sigh"  # the keyword fallback says risk
    assert not pending.done()


# ------------------------------------------------------------------ no double sigh, no "well" twice

@pytest.mark.parametrize("chunks, heard", [
    (["[sighs] I", "'m up at four."], "I'm up at four."),
    (["[", "sigh", "s]", " ", "I'm up", " at four."], "I'm up at four."),
    ([" ", "[pause] ", "[quietly] No."], "[quietly] No."),  # how the reply is spoken is not a sound: it stays
    (["[quietly] [long pause] [takes a deep", " breath] It's", " hard."], "[quietly] It's hard."),
    (["[flatly] Fine."], "[flatly] Fine."),
    (["No. [pause] Never."], "No. [pause] Never."),  # only the opening tag goes
    (["[sighs]"], ""),
    (["Um, not", " really."], "Um, not really."),  # a breath is not a word: the reply keeps its "um"
])
async def test_after_a_clip_the_reply_does_not_open_with_a_sigh_or_a_pause(chunks, heard):
    f = made(clip("a"))
    f.played = True
    assert await tts_reads(f, chunks) == heard


@pytest.mark.parametrize("said, chunks, heard", [
    ("well", ["Well", ",", " I've", " been better."], "I've been better."),
    ("well", ["[sighs] Well... it", "'s been hard."], "it's been hard."),
    ("well", ["We", "ll", "being", " is low."], "Wellbeing is low."),
    ("well", ["No.", " Never."], "No. Never."),
    ("well", ["I", " was well", " before."], "I was well before."),
    ("um", ["Um", "...", " not really."], "not really."),
    ("um", ["[quietly] ", "[pause] Um... not", " really."], "[quietly] not really."),
    ("erm", ["Um, I", " don't know."], "I don't know."),  # after any spoken clip an opening hesitation goes
    ("hmm", ["Mm-hm. I do."], "Mm-hm. I do."),  # a yes, not a hesitation
    ("hmm", ["Mm."], "Mm."),  # a reply is never trimmed to nothing
    ("um", ["Um"], "Um"),
    ("i mean", ["I mean, it's fine."], "it's fine."),
    ("i mean", ["I", " mean", "...", " it's fine."], "it's fine."),
    ("i mean", ["I mean it."], "I mean it."),  # no pause after the words: they are the answer, not a filler
    ("i dunno", ["I don't know.", " I just feel lost."], "I just feel lost."),  # the same in other words
    ("i dunno", ["I don’t", " know... I", " just do."], "I just do."),
    ("dunno", ["Dunno, really", "."], "really."),
    ("i dunno", ["I don't know why", " it happened."], "I don't know why it happened."),  # the meaning stays
    ("i dunno", ["I don't know."], "I don't know."),  # a reply is never trimmed to nothing
    ("let's see", ["Let's see, about", " ten weeks."], "about ten weeks."),
    ("you know", ["I know."], "I know."),
])
async def test_after_a_spoken_clip_the_reply_does_not_repeat_it(said, chunks, heard):
    f = made(clip("a", says=said))
    assert await turn(f, PLAIN) == "a"
    assert await tts_reads(f, chunks) == heard


async def test_without_a_clip_the_reply_passes_untouched():
    f = made(clip("a", says="um"))
    chunks = [" ", "[sighs] Um, I", "'m up at four."]
    assert await tts_reads(f, chunks) == "".join(chunks)


async def test_an_unclosed_bracket_is_spoken_as_written():
    f = made(clip("a"))
    f.played = True
    text = "[" + "x" * 60
    assert await tts_reads(f, [text[:10], text[10:]]) == text


async def test_after_a_clip_the_patient_does_not_sigh_again_and_its_first_audio_fades_the_clip(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test")  # main.Patient builds the Jev client
    from livekit.agents import Agent

    from trainr_agent import main

    p = main.Patient(CASE, lambda *a, **k: None)
    p.sounds = made(clip("a", seconds=2.0))
    assert await turn(p.sounds, PLAIN) == "a"
    p.reply_tag = "[sighs]"  # the reply carries C1, whose emotion is sadness (voice.py): it would open with a sigh
    read = []

    async def tts(agent, text, settings):
        async for c in text:
            read.append(c)
        yield "frame"

    monkeypatch.setattr(Agent.default, "tts_node", tts)

    async def reply():
        yield "I've been"
        yield " low."

    assert [f async for f in p.tts_node(reply(), None)] == ["frame"]
    assert "".join(read) == "I've been low."
    await asyncio.sleep(0.05)
    assert not p.sounds.playing  # faded at the reply's first audio


# ------------------------------------------------------------------ in the session and the Patient

class Session:
    def __init__(self):
        self.handlers = {}

    def on(self, name, fn):
        self.handlers.setdefault(name, []).append(fn)

    def emit(self, name, **ev):
        for fn in self.handlers[name]:
            fn(types.SimpleNamespace(**ev))


async def test_starting_publishes_the_track_and_asks_the_model_once_ahead_of_the_interview():
    asked, published = [], []

    async def down(text):
        asked.append(text)
        raise RuntimeError("403")

    class Participant:
        async def publish_track(self, track, options):
            published.append(track.name)

    f = made(clip("a"), decide=down)
    await f.start(types.SimpleNamespace(local_participant=Participant()))
    await f._unanswered
    assert published == [fillers.TRACK] and asked == ["Hello."]
    assert f._model_ok is False  # so the first real turn does not wait for a model that is down


async def test_attached_to_a_session_it_asks_the_model_at_the_end_of_speech_once_the_interview_has_begun():
    asked, begun = [], [False]

    async def decide(text):
        asked.append((text, f._patient_said))
        return {"a": 1.0}

    f, s = made(clip("a", seconds=2.0), decide=decide), Session()
    f.attach(s, lambda: begun[0])

    def says(text):
        s.emit("user_state_changed", old_state="listening", new_state="speaking")
        s.emit("user_input_transcribed", transcript=text, is_final=False)
        s.emit("user_state_changed", old_state="speaking", new_state="listening")

    says("One two three four")  # calibration: the interview has not begun
    await asyncio.sleep(0.01)
    assert asked == []
    begun[0] = True
    s.emit("conversation_item_added", item=types.SimpleNamespace(role="user", text_content="Hello."))
    s.emit("conversation_item_added", item=types.SimpleNamespace(role="assistant", text_content="[sighs] Not great."))
    says("And how have you been")
    await f.turn_confirmed(CASE, controller.State(), None, None, PLAIN)
    assert asked == [("And how have you been", "Not great."), (PLAIN, "Not great.")] and f.playing
    s.emit("agent_state_changed", old_state="thinking", new_state="speaking")  # the reply's first audio
    await asyncio.sleep(0.01)
    assert not f.playing and f._source.cleared == 1


async def test_a_clip_is_not_a_patient_turn(monkeypatch):
    monkeypatch.setenv("TYPESAFE_API_KEY", "test")  # main.Patient builds the Jev client
    from livekit.agents import llm

    from trainr_agent import main

    posts = []
    p = main.Patient(CASE, lambda path, body, method="POST": posts.append((path, body)))
    p.sounds = made(clip("a"))

    async def decide(key, text):
        return {"labels": controller.fallback_labels(text), "decisions_ms": 0}

    monkeypatch.setattr(p, "_decide", decide)
    p.begun.set()
    p.sounds.user_speaking()
    p.sounds.user_stopped()
    await p.on_user_turn_completed(llm.ChatContext(), llm.ChatMessage(role="user", content=[HARD]))
    await asyncio.gather(p.sounds._turn, *p._tasks)
    assert p.sounds.played and p.sounds.last == "a"
    assert [b["speaker"] for path, b in posts if path == "turns"] == ["student"]
    assert not p.interrupted and p.state.interruptions == 0
