import re
from pathlib import Path

from trainr_server.observed import BEHAVIOUR, band, observed

SUMMARY = {"seconds": 605.4, "eye_contact_listening": 0.36, "eye_contact_speaking": 0.12, "gaze_down": 0.82,
           "blinks_per_min": 14.2, "shifts_per_min": 0.8, "seed": 123}


def log(*events, interview_start=10.0):
    return {"interview_start": interview_start,
            "events": [{"t": None, "type": "avatar_ready", "frames": "/avatar/jordan_hayes/", "seed": 123}, *events]}


def test_no_log_or_no_figure_gives_nothing():
    assert observed(None) == []
    assert observed({}) == []
    assert observed({"events": "nope"}) == []
    assert observed({"events": [{"t": 1.0, "type": "begin_sent"}]}) == []  # the figure was never ready
    failed = log({"t": 2.0, "type": "avatar_failed"}, {"t": 700.0, "type": "avatar_summary", **SUMMARY})
    assert observed(failed) == []


def test_summary_and_behaviours_become_numbered_lines():
    lines = observed(log(
        {"t": 4.0, "type": "avatar_behaviour", "id": "sigh"},  # during calibration: before the Interview
        *[{"t": t, "type": "avatar_behaviour", "id": "sigh"} for t in (60.0, 120.0, 180.0, 240.0, 300.0)],
        {"t": 192.5, "type": "avatar_behaviour", "id": "holds_back_tears"},
        {"t": 400.0, "type": "avatar_behaviour", "id": "head_bow"},
        {"t": 410.0, "type": "avatar_behaviour", "id": "head_bow"},
        {"t": 420.0, "type": "avatar_behaviour", "id": "not_a_behaviour"},
        {"t": 615.0, "type": "finish"},
        {"t": 616.0, "type": "avatar_behaviour", "id": "eye_roll"},  # after the end
        {"t": 615.0, "type": "avatar_summary", **SUMMARY},
    ))
    assert lines == [
        "1. Shown for 10 min 5 s.",
        "2. Eye contact while listening: little (36 %).",
        "3. Eye contact while speaking: almost none (12 %).",
        "4. When looking away, mostly down (82 % of that time).",
        "5. Blinked about 14 times a minute.",
        "6. Shifted posture about 0.8 times a minute.",
        "7. Sighed 5 times, first at 01:00.",
        "8. Lips pressed, looked down, eyes glistened at 03:12.",
        "9. Lowered the head at 06:40 and 06:50.",
    ]


def test_gaze_to_the_side_and_hidden_page():
    lines = observed(log(
        {"t": 100.0, "type": "avatar_hidden"},
        {"t": 130.0, "type": "avatar_shown"},
        {"t": 200.0, "type": "avatar_hidden"},  # still hidden at the end
        {"t": 210.0, "type": "finish"},
        {"t": 210.0, "type": "avatar_summary", "seconds": 160, "gaze_down": 0.25},
    ))
    assert lines == ["1. Shown for 2 min 40 s.", "2. When looking away, mostly to the side (75 % of that time).",
                     "3. The page was not visible for 40 s; nothing was seen then."]
    assert observed(log({"t": 5.0, "type": "avatar_summary", "gaze_down": 0.5})) == [
        "1. When looking away, down and to the side about equally."]


def test_eye_contact_bands():
    assert [band(x) for x in (0.0, 0.19, 0.2, 0.44, 0.45, 0.74, 0.75, 1.0)] == [
        "almost none", "almost none", "little", "little", "some", "some", "steady", "steady"]


def test_malformed_values_are_skipped():
    lines = observed(log({"t": "x", "type": "avatar_behaviour", "id": "sigh"}, "junk",
                         {"t": 20.0, "type": "avatar_summary", "seconds": "long", "eye_contact_listening": True}))
    assert lines == []


def test_every_behaviour_of_the_figure_has_a_phrase():
    js = (Path(__file__).parents[2] / "web" / "src" / "lib" / "avatar" / "avatar.js").read_text()
    block = js.split("export const BEHAVIOURS = {", 1)[1].split("\n};", 1)[0]
    assert set(re.findall(r"^  (\w+): \{", block, re.M)) == set(BEHAVIOUR)
