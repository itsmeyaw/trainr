# Results — rubric v0.5, judge Claude Sonnet 5.5 (3 runs, ordinal median), 2026-11-28

What has been shown, on what data, and what has not. The acceptance bar is in `docs/design.md`. Raw outputs: `data/eval-*.json`, `data/annomi-report.json`, `data/audit-evidence.json` (gitignored; regenerate with the commands at the end).

## Summary

| Bar item | Data | Result | Target | Status |
|---|---|---|---|---|
| 1. Planted behaviours detected | 12 scripted synthetic sessions + 1 smoke session | F1 1.00 for all 7 behaviour types (55 planted events, 0 false alarms); onset error ≤ 0.08 s | F1 ≥ 0.80; onset ±1 s speech, ±0.5 s video | met (dev set) |
| 1. Checks vs script | same | 250 of 252 labelled checks right (0.99) | — | — |
| 1. Levels vs script | same | 93% exact, 100% within ±1 (128 levels) | — | — |
| 2. Cited evidence exists | every run | 100%: invalid ids, misquotes and out-of-window citations are dropped or retried in code; real consultations needed no retry | 100% | met |
| 2. Cited evidence supports the finding | blind audit by Claude Opus 5.5, 100 random findings (scripted + PriMock57) | 96% supported, 4% overstated ("done" where the evidence shows "partly"), 0% unsupported | ≥ 95% | met |
| 3. Agreement with expert raters | — | **not measured yet**: needs the rated pilot (50 recordings × 3 raters) | QWK ≥ 0.70 | **open** |
| 3. Known-groups validity (proxy) | AnnoMI: 46 expert-coded counselling transcripts | high vs low quality AUC 0.93 (mean of three verbal criteria); reflections κ 0.57 vs expert codes | — | supportive |
| 4. Stability over reruns | 5 independent full judge runs (scripted), 3 (PriMock57) | scripted 97% identical levels across all 5 runs, PriMock57 93% across 3; never a 2-level swing | ≥ 90% identical over 5 runs, no 2-level swing | met |
| 5. Abstention | scripted / PriMock57 | 0% of criteria "insufficient evidence" | ≤ 10% | met |
| 6. No emotion, intention or attention wording | all reports | 0 violations | 0 | met |
| Cost / turnaround | | judge $0.19–0.25 per 3–8 min session; with Transcribe ≈ $0.5 per 15 min. A fresh 5-min session took 2 min on an M1 Pro; 15 min ≈ 6–7 min | ≤ $5, ≤ 30 min | met |

In one sentence: on everything that can be checked without human raters, the bar is met; agreement with expert raters (item 3) is the open item and needs the pilot.

## 1. Scripted synthetic sessions

Four psychiatry cases (low mood with suicidal thoughts, alcohol ambivalence, persecutory beliefs, explaining panic disorder) × strong / mixed / weak, plus a short smoke session; 3–5 minutes each. Student and patient voices are Amazon Polly; the student video is a real doctor from two Mixkit stock clips, edited to plant smiles, looking down at notes and leaning in. Labels come from the scripts.

| Behaviour | Planted | Precision | Recall | F1 | Max onset error |
|---|---|---|---|---|---|
| fast speech | 9 | 1.0 | 1.0 | 1.0 | 0.03 s |
| gaze down (notes) | 9 | 1.0 | 1.0 | 1.0 | 0.06 s |
| interruption | 13 | 1.0 | 1.0 | 1.0 | 0.05 s |
| lean in | 4 | 1.0 | 1.0 | 1.0 | 0.08 s |
| louder voice | 5 | 1.0 | 1.0 | 1.0 | 0.05 s |
| pause before reply | 4 | 1.0 | 1.0 | 1.0 | 0.0 s |
| smile | 11 | 1.0 | 1.0 | 1.0 | 0.04 s |

| Session | Version | Grade (overall /5) | Checks right | Levels exact / ±1 | Identical over 3 runs |
|---|---|---|---|---|---|
| alcohol_ambivalence | strong | B (4.40) | 20/20 | 8/10 / 10/10 | 100% |
| alcohol_ambivalence | mixed | D (2.49) | 20/20 | 9/9 / 9/9 | 86% |
| alcohol_ambivalence | weak | E (1.30) | 19/20 | 9/10 / 10/10 | 100% |
| depression_risk | strong | A (4.72) | 20/20 | 9/10 / 10/10 | 100% |
| depression_risk | mixed | D (2.50) | 20/20 | 10/10 / 10/10 | 91% |
| depression_risk | weak | E (1.32) | 20/20 | 8/10 / 10/10 | 100% |
| panic_explanation | strong | B (4.49) | 21/21 | 10/10 / 10/10 | 95% |
| panic_explanation | mixed | D (2.39) | 20/20 | 10/10 / 10/10 | 100% |
| panic_explanation | weak | E (1.42) | 20/20 | 8/10 / 10/10 | 100% |
| psychosis_paranoia | strong | A (4.73) | 20/20 | 9/10 / 10/10 | 100% |
| psychosis_paranoia | mixed | D (2.37) | 20/20 | 10/10 / 10/10 | 100% |
| psychosis_paranoia | weak | E (1.25) | 19/20 | 10/10 / 10/10 | 100% |
| smoke (depression) | weak | E (1.42) | 11/11 | 9/9 / 9/9 | 100% |

The two wrong checks: in alcohol-weak, speech recognition split a stacked double question into two utterances, so it counted one stacked turn instead of two; in psychosis-weak, the judge gave "partly" for open, curious questioning where the student asked only closed screening questions about the beliefs.

Over 5 independent full runs, 97% of criterion levels were identical in all five (82–100% per session; the mixed versions, full of borderline behaviour, are the least stable) and no level ever moved by 2.

**Judge model.** Claude Opus 5.5 instead of Sonnet 5.5 on the same 13 sessions: checks 0.99, levels 92% exact / 100% within ±1, at $0.52 instead of $0.25 per session. No gain, so Sonnet stays the default.

Caveats:
- **This is the development set.** Rubric wording, the stacked-question rule, the rushed-speech threshold and the penalty weight were adjusted after looking at it (see "Iterations"). It is not a held-out test, and the labels were written by the same system's author.
- **Easier than reality.** TTS speech is clean (near-perfect transcription), the stock doctor is the same person in every session, and the planted non-verbal behaviours are clear-cut. Nods, head shakes and looking to the side could not be planted (no suitable stock footage); they are covered by unit tests only.

## 2. PriMock57: real GP mock consultations (audio)

6 consultations (7–8 min), doctor and patient on separate tracks, manual transcripts. The doctor plays the student; there is no video and no planted cue, so this checks transcription, timing, evidence, stability, abstention and wording on real speech, not score accuracy.

| Measure | Result |
|---|---|
| Transcription (Amazon Transcribe + psychiatric custom vocabulary) vs manual transcript | word error 9.0% (3.2–13.6% per consultation; 5,312 words, fillers excluded) |
| Filler words ("um", "uh") | 198 in the transcription vs 192 in the manual transcript: kept, not dropped |
| First-pass citation errors | 0 of 156 judged checks needed a retry |
| Identical levels over 3 independent runs | 93% (86–100% per consultation); no 2-level swing |
| Insufficient evidence / emotion wording | 0% / 0 |
| Judge cost | $0.19 per consultation |

The psychiatric rubric graded these general-practice consultations D–E, mostly because confidentiality, risk and cue criteria were not part of those consultations; they are not psychiatry students.

## 3. AnnoMI: expert-coded counselling transcripts (known groups)

All 23 low-quality motivational-interviewing demonstrations and 23 length-matched high-quality ones, transcript only, with every therapist utterance coded by experts as question (open/closed), reflection or input.

| Measure | Result |
|---|---|
| High vs low quality, AUC (0.5 = chance, 1 = perfect separation) | L1 question style 0.82, L3 patient's perspective 0.87, E2 empathic statements 0.92; mean of the three 0.93 |
| L2.reflect vs expert codes (≥ 2 reflections) | agreement 0.78, Cohen's κ 0.57; Spearman with the expert reflection share 0.74; AUC 0.89 |
| L1.open vs expert codes (≥ 2 open questions) | agreement 0.69, κ 0.41; Spearman with the open-question share 0.21; AUC 0.76 |
| Emotion wording | 0 |

L2 as a whole is "insufficient evidence" on transcripts by design: two of its three checks need audio. The open-question check tracks quality but not the *share* of open questions (ρ 0.21): it credits using open questions to explore, not their proportion.

## 4. Recording kit self-test (LiveKit)

LiveKit dev server, the student page in headless Chrome with fake camera and microphone, the scripted patient, then `ingest` and `score`: passed. Patient utterances logged on the agent's clock were 120–200 ms off what the student heard; `ingest` snapped them to the onsets in the student-side recording, confirming why the student-side clock is the reference (`docs/research/09`).

## Iterations

What changed while iterating, and what each change did (numbers on the development data above):

1. **Psychiatry module (rubric v0.2).** Added from `docs/research/10`: risk gate, safety plan, psychotic experiences, formulaic empathy, the patient's own words; criteria apply only to the scenarios that call for them.
2. **Gaze calibration.** Nearest-centroid on head angle plus eye blendshapes mislabelled 20–35% of facing-camera frames as "notes" in the smoke session (eye blendshapes are noisy). A per-session Mahalanobis classifier, which learns how much head and eye features separate the calibration targets, labelled the same frames 100% correctly and caught the planted look-down.
3. **Combining runs.** A majority vote turned three-way disagreements into "unverified", which silently dropped penalties (one 2-level swing). The ordinal median (present / partly / absent) fixed it.
4. **Atomic checks (v0.3–v0.5).** Checks that bundled two behaviours were split; the judge's "partly" on them had been defensible, so the labels were also corrected where the script itself was ambiguous. A judge rule now requires every named element before "done".
5. **Rushed speech.** Words per minute penalised long technical words; syllables per second relative to the student's own median raised F1 from 0.82 to 1.00. The 1.2× / 5.5 syllables per second threshold was set on this data.
6. **No absolute pace band.** Real PriMock57 doctors spoke at 180–240 words per minute measured per utterance, so a 110–175 band would have flagged them all; only relative measures remain.
7. **Stacked questions counted in code.** LLM runs disagreed on "two questions in one turn" (the only source of 2-level swings on scripted runs); counting question marks made it deterministic and raised the AnnoMI question-style AUC from 0.70 to 0.82–0.86.
8. **Scoring.** Checks to avoid subtract at half weight. Exact level agreement was 0.84 when avoided checks earned credit, 0.92 at full penalty and 0.93 at half penalty, which also removed the last 2-level swing on PriMock57.
9. **Evidence audit context.** The auditor first saw only the cited lines and judged 86% supported; with the patient's cue, the expected action and the line before each cited line it judged 94%, and after the v0.5 check changes 96%.
10. **Bugs found by the runs.** Case-file edits did not invalidate cached judgements (the cache key now covers exactly what the judge sees); a usage field broke cost sums; parallel runs raced to create the transcription vocabulary; an unquoted comma in the rubric YAML truncated a domain name.

## Not validated yet: what is needed

1. **Agreement with expert raters (bar item 3).** Record about 50 sessions with the kit (about 35 real mock interviews and 15 scripted ones, the scripts in `scenarios/scripts/` show stage directions on screen). Then have 3 psychiatry educators rate each one with `docs/rubric.md`, using `trainr rating-sheet` for a blank sheet, and run `trainr agreement ratings.csv data/sessions/...`. Criteria that miss the bar stay "beta".
2. **Non-verbal detectors on real student webcams.** Only stock footage and synthetic edits so far; nods and head shakes only in unit tests. The first kit recordings will give real numbers. Report any session where face visibility is below 80% or gaze is uncalibrated (the report flags both).
3. **Fairness.** Score differences by gender, accent, skin tone and glasses need the pilot's spread of students.
4. **Thresholds** (rushed speech, silence after disclosures, gaze bands, smile window, penalty weight, grade cut-offs) are starting values; recalibrate them on the rated pilot.
5. **Real AI patients.** The kit's patient is scripted. A live LLM patient must log each utterance (text, start, end, interrupted, cue ids) for `ingest`.

## Reproduce

```sh
for s in scenarios/scripts/*.yaml; do uv run trainr synth $s data/sessions/$(basename $s .yaml); done
uv run trainr eval data/sessions/*-strong data/sessions/*-mixed data/sessions/*-weak --reruns 4 --out data/eval-scripted.json
uv run python scripts/primock.py fetch 6 && uv run trainr eval data/sessions/primock-* --reruns 2 --out data/eval-primock.json && uv run python scripts/primock.py wer
uv run python scripts/annomi.py build && uv run trainr eval data/sessions/annomi-* --criteria L1,L2,L3,E2 --out data/eval-annomi.json && uv run python scripts/annomi.py report
uv run python scripts/audit_evidence.py data/sessions/*-strong data/sessions/*-mixed data/sessions/*-weak data/sessions/primock-* --n 100
uv run --group kit python kit/selftest.py
```
