"""The findings-to-voice table for the live patient: which voice tags a case's findings allow, and when a reply leads with one."""

from pathlib import Path

import pytest
import yaml

from trainr_agent import voice

SLOWED = {"psychomotor_retardation": "moderate", "blunted_affect": "severe"}
PRESSURED = {"logorrhoea": "moderate", "pressured_thinking": "severe"}


def case(findings=None) -> dict:
    pa = {"voice_id": "v"}
    if findings is not None:
        pa["findings"] = findings
    return {"patient_agent": pa}


async def chunks(*parts):
    for p in parts:
        yield p


async def spoken(plan, reply, *parts) -> str:
    return "".join([c async for c in voice.shape_stream(chunks(*parts), plan, reply)])


# ---------------------------------------------------------------- the plan


def test_a_case_without_findings_keeps_todays_voice():
    assert voice.plan(case()) is None
    assert voice.plan({"patient_agent": {}}) is None


async def test_no_plan_passes_the_text_through():
    assert await spoken(None, 0, "[sighs] Not ", "great, [quietly] no.") == "[sighs] Not great, [quietly] no."


def test_no_finding_allows_only_a_pause():
    p = voice.plan(case({}))
    assert p.allowed == frozenset(voice.ALWAYS) and p.lead is None
    assert voice.plan(case({"depressed": "absent"})) == p


def test_unknown_severity_is_refused():
    with pytest.raises(ValueError):
        voice.plan(case({"depressed": "very"}))


def test_a_finding_without_a_row_changes_nothing():
    assert voice.plan(case({"delusion_of_guilt": "severe"})) == voice.plan(case({}))


def test_findings_allow_their_own_tags_and_no_others():
    p = voice.plan(case(SLOWED))
    assert {"[slowly]", "[flatly]", "[pause]"} <= p.allowed
    assert not {"[rushed]", "[excited]", "[quickly]"} & p.allowed
    q = voice.plan(case(PRESSURED))
    assert {"[rushed]", "[quickly]"} <= q.allowed and "[slowly]" not in q.allowed


def test_every_row_has_tags_and_a_lead_among_them():
    for item, row in voice.TABLE.items():
        assert row and all(t.startswith("[") and t.endswith("]") for t in row), item


def test_the_most_severe_finding_leads_and_severity_sets_how_often():
    p = voice.plan(case(SLOWED))
    assert p.lead == ("[flatly]", 1, "blunted_affect")  # severe: every reply
    q = voice.plan(case({"psychomotor_retardation": "moderate"}))
    assert q.lead == ("[slowly]", 2, "psychomotor_retardation")
    r = voice.plan(case({"psychomotor_retardation": "mild"}))
    assert r.lead[1] == 3


def test_every_tag_names_the_finding_behind_it():
    p = voice.plan(case({**SLOWED, "depressed": "mild"}))
    assert set(p.sources) == p.allowed - set(voice.ALWAYS)
    assert p.sources["[slowly]"] == "psychomotor_retardation" and p.sources["[sad]"] == "depressed"


# ---------------------------------------------------------------- the text the TTS gets


async def test_a_tag_the_findings_do_not_allow_is_dropped():
    p = voice.plan(case(PRESSURED))
    assert await spoken(p, 1, "[sighs] I just ", "keep going.") == "[rushed] I just keep going."


async def test_at_most_one_tag_per_reply():
    p = voice.plan(case({"depressed": "severe", "hopeless": "severe"}))
    out = await spoken(p, 0, "[quietly] Not much. ", "[sighs] What's the ", "point.")
    assert out == "[quietly] Not much. What's the point."


async def test_a_tag_split_across_chunks_is_still_seen():
    p = voice.plan(case(PRESSURED))
    assert await spoken(p, 0, "Fine [sig", "hs] fine.") == "[rushed] Fine fine."


async def test_a_due_reply_leads_with_the_findings_tag():
    p = voice.plan(case({"psychomotor_retardation": "moderate"}))  # every second reply
    assert await spoken(p, 0, "I don't know.") == "[slowly] I don't know."
    assert await spoken(p, 1, "I don't know.") == "I don't know."
    assert await spoken(p, 2, "I don't know.") == "[slowly] I don't know."


async def test_the_models_own_allowed_tag_counts_as_the_one_tag():
    p = voice.plan(case({"psychomotor_retardation": "severe"}))
    assert await spoken(p, 0, "[pause] I suppose so.") == "[pause] I suppose so."


async def test_square_brackets_that_are_not_tags_stay():
    p = voice.plan(case({}))
    assert await spoken(p, 0, "Room [4B] is fine.") == "Room [4B] is fine."


# ---------------------------------------------------------------- a Cue's emotion

LINE = "I just feel like I'm letting everyone down."


async def cued(plan, tag, *parts) -> str:
    return "".join([c async for c in voice.shape_stream(chunks(*parts), plan, 1, cue=lambda: tag)])


def test_the_cue_emotions_are_the_ground_truth_vocabulary():
    assert set(voice.CUE_TAGS) == {"sadness", "crying", "silence", "shame", "anger", "anxiety", "irritability", "suspicion"}
    assert all(voice.TAG.fullmatch(t) for t in voice.CUE_TAGS.values())


def test_only_cues_that_name_an_emotion_get_a_tag():
    c = {"cues": [{"id": "C1", "emotion": "sadness"}, {"id": "C2", "type": "risk"}, {"id": "C3", "emotion": None}]}
    assert voice.cue_tags(c) == {"C1": "[sighs]"}
    assert voice.cue_tags({}) == {}


def test_unknown_emotion_is_refused():
    with pytest.raises(ValueError):
        voice.cue_tags({"cues": [{"id": "C1", "emotion": "glee"}]})


async def test_a_reply_carrying_a_cue_opens_with_its_tag():
    assert await cued(None, "[sighs]", "Yeah. ", LINE) == f"[sighs] Yeah. {LINE}"


async def test_the_cue_tag_is_the_replys_one_tag():
    out = await cued(None, "[sighs]", "[quietly] Yeah. ", "[pause] ", LINE)
    assert out == f"[sighs] Yeah. {LINE}"
    assert await cued(None, "[sighs]", "[sighs] ", LINE) == f"[sighs] {LINE}"  # the model's own, kept once


async def test_the_cue_tag_comes_before_the_findings_lead():
    p = voice.plan(case({"psychomotor_retardation": "severe"}))  # [slowly] on every reply
    assert await cued(p, "[annoyed]", "[slowly] Fine. ", "[sighs] Whatever.") == "[annoyed] Fine. Whatever."


async def test_without_a_cue_tag_the_findings_decide():
    p = voice.plan(case({"psychomotor_retardation": "severe"}))
    assert await cued(p, None, "Fine.") == "[slowly] Fine."
    assert await cued(None, None, "[sighs] Fine.") == "[sighs] Fine."


async def test_the_cue_is_asked_once_the_reply_has_begun():
    picked = {"tag": None}

    async def reply():
        picked["tag"] = "[sighs]"  # llm_node picks the reply's Cue before its first chunk
        yield LINE

    out = "".join([c async for c in voice.shape_stream(reply(), None, 0, cue=lambda: picked["tag"])])
    assert out == f"[sighs] {LINE}"


async def test_an_empty_reply_stays_empty():
    assert await cued(None, "[sighs]") == ""


def test_every_case_names_known_emotions():
    cases = Path(__file__).resolve().parents[2] / "scenarios" / "cases"
    tags = {p.stem: voice.cue_tags(yaml.safe_load(p.read_text())) for p in cases.glob("*.yaml")}
    assert tags["depression_risk"] == {"C1": "[sighs]", "C3": "[sheepishly]", **dict.fromkeys(["M1", "M2", "M3"], "[annoyed]")}
    assert tags["depression_risk_irritable"] == {"C1": "[annoyed]", "C3": "[sheepishly]"}
    assert tags["depression_plan_means"] == {"C1": "[pause]", "C2": "[sighs]", "C3": "[nervously]"}
