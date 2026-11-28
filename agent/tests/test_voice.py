"""The findings-to-voice table for the live patient: which voice tags a case's findings allow, and when a reply leads with one."""

import pytest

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
