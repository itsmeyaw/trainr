import numpy as np

from trainr import audio, judge, score, timeline, verify, video


def _track(n=300, fps=30.0, **over):
    t = np.arange(n) / fps
    base = dict(t=t, found=np.ones(n), yaw=np.zeros(n), pitch=np.full(n, 6.0), roll=np.zeros(n), eye_h=np.zeros(n),
                eye_v=np.zeros(n), smile=np.zeros(n), brow=np.zeros(n), scale=np.full(n, 0.07), fps=fps)
    base.update(over)
    return video.Track(**base)


def test_nod_detected_only_when_head_oscillates():
    n, fps = 300, 30.0
    t = np.arange(n) / fps
    pitch = 6 + 0.1 * np.random.default_rng(0).standard_normal(n)
    m = (t >= 4) & (t < 5.5)
    pitch[m] += 6 * np.sin(2 * np.pi * 2.0 * (t[m] - 4))  # three 2 Hz nods
    nods = [e for e in video.events(_track(pitch=pitch)) if e["type"] == "nod"]
    assert len(nods) == 1 and 3.8 <= nods[0]["t_start"] <= 4.5 and nods[0]["count"] >= 2
    flat = 6 + 0.1 * np.random.default_rng(1).standard_normal(n)
    assert not [e for e in video.events(_track(pitch=flat)) if e["type"] == "nod"]


def test_smile_event_needs_rise_above_baseline():
    s = np.zeros(300)
    s[90:150] = 0.8
    ev = [e for e in video.events(_track(smile=s)) if e["type"] == "smile"]
    assert len(ev) == 1 and abs(ev[0]["t_start"] - 3.0) < 0.2


def test_calibrated_gaze_separates_patient_from_notes():
    n = 600
    pitch = np.full(n, 6.0)
    pitch[150:300] = 19.0  # calibration: notes
    pitch[450:500] = 19.0  # later: looks at notes
    pitch += 0.5 * np.random.default_rng(2).standard_normal(n)
    tr = _track(n=n, pitch=pitch)
    cal = video.calibrate(tr, [{"target": "patient", "t_start": 0.5, "t_end": 4.5}, {"target": "notes", "t_start": 5.5, "t_end": 9.5}])
    reg = video.gaze_regions(tr, cal)
    assert (reg[320:440] == "patient").mean() > 0.95
    assert (reg[460:495] == "notes").mean() > 0.95


def test_quote_matching_tolerates_small_asr_differences():
    text = "Right. So we will probably start you on an SSRI for the anatomia and the early morning wakening."
    assert verify.quote_matches("start you on an SSRI", text)
    assert verify.quote_matches("start you on a SSRI for the anatomia", text)
    assert not verify.quote_matches("how are you feeling about that", text)


def test_emotion_wording_is_flagged_but_behaviour_is_not():
    assert verify.emotion_claims("The student seemed anxious when the patient cried.")
    assert verify.emotion_claims("She was distracted by her notes.")
    assert verify.emotion_claims("The student showed genuine interest.")
    assert not verify.emotion_claims("Looked down for 4 s while the patient spoke; said 'that sounds hard' at U012.")
    assert not verify.emotion_claims("Used an empathic statement after the patient's cue.")


def test_levels_from_checks():
    assert [score.level(f) for f in (0, 0.2, 0.5, 0.7, 1)] == [1, 2, 3, 4, 5]
    crit = {"id": "X", "name": "x", "domain": "d", "anchors": {1: "a", 3: "b", 5: "c"},
            "indicators": [{"id": "a"}, {"id": "b"}, {"id": "bad", "polarity": -1}]}
    res = lambda a, b, bad: [{"check": "a", "unit": "interview", "status": a}, {"check": "b", "unit": "interview", "status": b},
                             {"check": "bad", "unit": "interview", "status": bad}]
    assert score.score_criterion(crit, res("present", "present", "absent"))["level"] == 5
    assert score.score_criterion(crit, res("present", "absent", "absent"))["level"] == 3
    assert score.score_criterion(crit, res("present", "present", "present"))["level"] == 4  # an avoid-check weighs 0.5
    assert score.score_criterion(crit, res("absent", "absent", "present"))["level"] == 1
    assert score.score_criterion(crit, res("unverified", "not_observable", "absent"))["state"] == "insufficient_evidence"


def test_interruption_and_backchannel_are_told_apart():
    utts = [
        {"id": "U001", "speaker": "patient", "t_start": 0.0, "t_end": 8.0, "interrupted": True},
        {"id": "U002", "speaker": "student", "t_start": 3.0, "t_end": 3.5, "backchannel": True},
        {"id": "U003", "speaker": "student", "t_start": 6.0, "t_end": 9.0, "backchannel": False},
    ]
    ev = timeline._conversation_events(utts)
    kinds = [e["type"] for e in ev]
    assert kinds.count("interruption") == 1 and kinds.count("verbal_backchannel") == 1
    assert next(e for e in ev if e["type"] == "interruption")["utterance"] == "U003"


def test_consensus_is_the_ordinal_median_and_abstains_on_flat_disagreement():
    run = lambda st: {"results": [{"check": "c", "unit": "interview", "status": st, "evidence": [], "note": ""}], "problems": [], "usage": {}}
    agg = lambda *s: judge.majority({}, [run(x) for x in s])["results"][0]["status"]
    assert agg("present", "present", "absent") == "present"
    assert agg("present", "partial", "absent") == "partial"
    assert agg("present", "absent", "not_observable") == "unverified"
    assert agg("present", "not_observable", "not_observable") == "not_observable"


def test_scenario_gating_and_safety_gate():
    rubric = score.load_rubric()
    tl = {"utterances": [{"id": "U001", "speaker": "patient", "cues": ["C2"]}]}
    risk_case = {"tags": ["mood"], "cues": [{"id": "C2", "type": "risk"}]}
    p2 = next(c for c in rubric["criteria"] if c["id"] == "P2")
    p5 = next(c for c in rubric["criteria"] if c["id"] == "P5")
    assert score.applicable(p2, risk_case, tl) and not score.applicable(p5, risk_case, tl)
    assert not score.applicable(p2, {"cues": [{"id": "C2", "type": "emotional"}]}, tl)
    good = {cid: {"results": [{"check": i["id"], "unit": "interview", "status": "absent" if i.get("polarity", 1) < 0 else "present",
                               "evidence": [], "note": ""} for i in c["indicators"] if i.get("judge") == "llm"]}
            for c in rubric["criteria"] for cid in [c["id"]] if c.get("unit") != "cue"}
    assert score.score(rubric, good, {})["grade"] == "A"
    good["R1"] = {"results": [{"check": "R1.direct", "unit": "C2", "status": "absent", "evidence": [], "note": ""}]}
    capped = score.score(rubric, good, {})
    assert capped["grade"] == "D" and capped["gates"][0]["check"] == "R1.direct"


def test_patient_log_snaps_to_heard_onsets():
    from trainr import ingest

    utts = [{"id": "P01", "text": "a", "t_start": 1010.0, "t_end": 1013.0}, {"id": "P02", "text": "b", "t_start": 1020.0, "t_end": 1022.0}]
    segs = [(10.18, 12.9), (13.0, 13.1), (20.15, 22.2)]
    out = ingest.snap(utts, segs, offset=1000.0)
    assert [u["t_start"] for u in out] == [10.18, 20.15] and out[0]["t_end"] == 13.1 and out[1]["snap_ms"] == 150
    # a reply opened by a breath: Silero hears no speech in it, so the words are snapped and the breath kept aside
    out = ingest.snap([{"id": "P01", "text": "a", "t_start": 1010.0, "t_end": 1013.0, "onset_s": 0.8}], [(11.3, 13.4)], 1000.0)
    assert out[0]["t_start"] == 11.3 and out[0]["onset_start"] == 10.5


def test_a_student_carrying_on_after_the_patient_cut_in_is_not_interrupting():
    utts = [
        {"id": "U001", "speaker": "student", "t_start": 0.0, "t_end": 2.0, "backchannel": False},
        {"id": "U002", "speaker": "patient", "t_start": 2.4, "t_end": 6.0, "interrupted": True},
        {"id": "U003", "speaker": "student", "t_start": 3.0, "t_end": 5.0, "backchannel": False},  # went on, 0.6 s in
        {"id": "U004", "speaker": "patient", "t_start": 8.0, "t_end": 12.0, "interrupted": True},
        {"id": "U005", "speaker": "student", "t_start": 8.5, "t_end": 9.0, "backchannel": False},  # after a 3 s gap
    ]
    ev = [e for e in timeline._conversation_events(utts) if e["type"] == "interruption"]
    assert [e["utterance"] for e in ev] == ["U005"]


def test_agreement_statistics():
    from trainr import agreement

    a = [1, 2, 3, 4, 5, 3, 2]
    assert agreement.qwk(a, a) == 1.0
    assert agreement.qwk(a, [6 - x for x in a]) < 0
    y = np.array([[1, 1], [3, 3], [5, 5], [2, 2]], float)
    assert abs(agreement.icc21(y) - 1.0) < 1e-9
    assert agreement.icc21(np.array([[1, 2], [3, 4], [5, 4], [2, 3]], float)) < 1.0


def test_fast_speech_is_relative_to_own_syllable_rate():
    utts = [{"id": f"U{i:03d}", "speaker": "student", "t_start": i * 10.0, "t_end": i * 10.0 + 4, "backchannel": False,
             "syl_rate": r} for i, r in enumerate([4.5, 4.8, 4.6, 6.2, 4.7])]
    fast = [e for e in timeline._conversation_events(utts) if e["type"] == "fast_speech"]
    assert [e["utterance"] for e in fast] == ["U003"]
    assert timeline.syllables("therapeutic") >= 4 and timeline.syllables("the") == 1


def test_elevenlabs_transcript_becomes_timed_words_with_fillers_kept():
    result = {"words": [
        {"text": "Um", "type": "word", "start": 0.10, "end": 0.30, "logprob": 0.0},
        {"text": " ", "type": "spacing", "start": 0.30, "end": 0.35, "logprob": 0.0},
        {"text": "how", "type": "word", "start": 0.35, "end": 0.55, "logprob": -0.6931},
        {"text": " ", "type": "spacing", "start": 0.55, "end": 0.60, "logprob": 0.0},
        {"text": "(laughs)", "type": "audio_event", "start": 0.60, "end": 0.90, "logprob": 0.0},
        {"text": "are", "type": "word", "start": 0.90, "end": 1.00, "logprob": 0.0},
        {"text": " ", "type": "spacing", "start": 1.00, "end": 1.05, "logprob": 0.0},
        {"text": "you", "type": "word", "start": 1.05, "end": 1.30, "logprob": 0.0},
        {"text": "?", "type": "word", "start": 1.30, "end": 1.30, "logprob": 0.0},
    ]}
    words = audio.parse_elevenlabs(result)
    assert [w["w"] for w in words] == ["Um", "how", "are", "you?"]
    assert words[0]["start"] == 0.10 and words[3]["end"] == 1.30
    assert words[1]["conf"] == 0.5 and words[0]["conf"] == 1.0


def test_direct_question_that_draws_out_a_risk_disclosure_counts_for_the_cue():
    case = {"cues": [{"id": "C2", "type": "risk"}]}
    tl = {"utterances": [
        {"id": "U001", "speaker": "student", "t_start": 10.0, "t_end": 13.0, "text": "Any thoughts of ending your life?"},
        {"id": "U002", "speaker": "patient", "t_start": 15.5, "t_end": 20.0, "text": "Yes, sometimes.", "cues": ["C2"]}]}
    (unit,) = judge.units_for({"unit": "cue", "cue_types": ["risk"]}, case, tl)
    assert unit.reply_window == (10.0, 110.0)


def test_a_moment_is_scored_from_the_patients_line_not_the_slip_before_it():
    case = {"cues": [{"id": "M1", "type": "emotional", "when": {"student": ["interrupted"]}}]}
    tl = {"utterances": [
        {"id": "U001", "speaker": "student", "t_start": 10.0, "t_end": 13.0, "text": "Sorry, and your sleep?"},
        {"id": "U002", "speaker": "patient", "t_start": 14.0, "t_end": 17.0, "text": "Can you let me finish?", "cues": ["M1"]}]}
    (unit,) = judge.units_for({"unit": "cue", "cue_types": ["emotional"]}, case, tl)
    assert unit.reply_window == (14.0, 107.0)
