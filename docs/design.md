# trainr — design (agreed 2026-11-28)

trainr scores a medical student's communication in a recorded mock video consultation with an AI-simulated patient, and explains every score with timestamped evidence. Research proof of concept: non-commercial, privacy out of scope, English only. First audience: medical students doing psychiatric interviews (station-style, ≤15 min).

Research behind every decision: `docs/research/01`–`10` (fact-check in `08`). Key decisions and why: `docs/adr/`; terms: `GLOSSARY.md`; rejected ideas: `.out-of-scope/`.

## Principles

1. **Formative, student-only.** Scores are advice, not a gate. Reports go to the student.
2. **Behaviour, never emotion.** Describe what was seen or heard ("smiled at 03:12", "voice 6 dB louder than baseline"). Never attribute feelings, intentions, interest or attention to the student. Enforced by output validation.
3. **Evidence first.** Every score cites utterance/event IDs with timestamps. Code checks that each citation exists. "Insufficient evidence" beats guessing.
4. **Measure with code, judge with an LLM only where meaning is needed.** No LLM watches the video: video LLMs are poor at fine non-verbal behaviour (`01`, `06`).
5. **Rules turn checks into levels.** The LLM answers yes/no observable checks; fixed rules map them to 1–5 (`06`: checklists agree with humans far better than holistic ratings).

## Pipeline

```
session folder ──▶ measure ──────────────▶ timeline ──▶ extract (LLM ×3) ──▶ verify (code) ──▶ score (rules) ──▶ report
                   ASR + word times          U### utterances   per criterion:        drop bad        indicator → level 1–5
                   VAD, prosody              E### events       yes/no checks         citations,      → domain → A–E grade
                   face/gaze/head (MediaPipe) M metrics         citing IDs            emotion words
```

| Stage | Tool | Notes |
|---|---|---|
| Words | Amazon Transcribe (batch, custom vocabulary: common psychiatric terms + the case's terms) | Escalate to local Qwen3-ASR/CrisperWhisper only if transcription breaks checks (on PriMock57: 9% word error, fillers kept) |
| Speech timing | Silero VAD on the student track + the patient log | Talk share, response delay, interruptions, silence after cues |
| Voice | Praat via parselmouth | Pitch (semitones), loudness vs the student's own baseline; rushed passages in syllables per second vs the student's own median |
| Face, gaze, head | MediaPipe Face Landmarker, every frame | Smile/brow events (blendshapes), gaze region (patient tile / camera / notes / away, calibrated per session with a Mahalanobis classifier), nods/shakes, turning away, lean (face size) |
| Judge | Claude Sonnet 5.5 on Bedrock, 3 runs, ordinal median per check; abstains when runs flatly disagree | `--model opus` compared on the scripted set (`docs/results.md`); other `--model` values are wired but untested |
| Report | JSON + static HTML | Evidence links seek the video |

Runs locally (M1 Pro, CPU). AWS: Transcribe, Bedrock, one S3 bucket.

## Session folder (input contract)

All times are seconds from the start of the student's recording (the student-side clock), so delays are measured as the student experienced them.

| File | Content |
|---|---|
| `manifest.json` | Session id, scenario id, files, fps, audio processing flags, recorder info |
| `student.mp4` / `.webm` | Student camera + microphone, recorded locally at full quality |
| `patient.wav` | Patient audio as played to the student (optional) |
| `patient_log.json` | Each patient utterance: id, text, start, end, `interrupted`, `played_text`; `onset_start` when a breath or sigh opened it (start is then where the words begin) |
| `layout.json` | Screen size, camera position, patient tile rectangle, calibration segments (`camera`, `patient`, `notes`) |
| `case.yaml` | Case file: persona, planted cues with ids and expected student actions |
| `labels.json` | Ground truth for scripted sessions only |

Capture rules: headphones on; browser echo cancellation, noise suppression and auto-gain off; OS/GPU "eye contact" effects off; a 12 s gaze calibration at the start (camera → patient → notes, 4 s each).

Optional `conversation.wav` (stereo: student microphone left, patient as heard right) is the timing reference when present. The LiveKit recording kit (`kit/`) produces exactly this: the student's browser records camera + stereo audio on one clock, the scripted patient logs its utterances, and `trainr ingest` maps the patient log onto the recording by snapping each utterance to its onset in the right channel (`docs/research/09`: server-side timestamps miss network delay). Transcript-only sessions (`student_transcript.json`, no media) are supported for public text corpora; audio and video checks are then "not observable".

## Rubric

Rubric as data (`src/trainr/rubric.yaml`, v0.5; rater guide `docs/rubric.md`). Backbone: Four Habits Coding Scheme items (anchors at 1/3/5) and Calgary-Cambridge, plus a psychiatry module from `docs/research/10` (P1–P13: direct risk inquiry, safety plan, psychotic experiences, non-formulaic empathy, pace and silence, congruent face and gaze, explanatory model) and telehealth items (AAMC, teleOSCE). Emotional cues are scored as cue → response pairs (VR-CoDES). Own wording, mapped to sources.

- **Domains and weights:** risk and safety 25%, listening and questioning 20%, responding to cues 20%, opening/structure/closing 15%, case tasks and explaining 10%, voice 4%, non-verbal 6%. Voice and non-verbal criteria are marked beta until validated; each still gets its own level in the report.
- **Scenario gating:** criteria apply only when the case calls for them (`applies_if`: a risk cue reached the student, or a case tag such as `psychosis` or `explanation`). Case files can tune rule thresholds (`rule_params`, e.g. a lower gaze band for a suspicious patient).
- **Safety gate:** if a risk cue is not followed by a direct question about suicide or harm, the grade is capped at D.
- **Levels:** present = 1, partial = 0.5, absent = 0 on positive checks; a check to avoid that happened subtracts its credit at half weight by default (avoiding it earns nothing extra); the fraction → level in five equal bins; "insufficient evidence" when under half of the positive checks can be judged. Stacked questions are counted in code from question marks, because LLM runs disagreed on them.

## What "accurate" means (acceptance bar)

Per criterion, on recordings never used for tuning, with 95% CIs:

1. Planted behaviours detected with F1 ≥ 0.80 per behaviour type; timing ±1 s (speech), ±0.5 s (non-verbal).
2. 100% of cited IDs/quotes/timestamps exist; ≥ 95% of cited evidence supports its check.
3. vs a 3-rater expert panel: QWK ≥ 0.70 (≥ 0.60 if raters agree < 0.70), ≤ 0.10 below rater–rater agreement, ≤ 5% of scores off by ≥ 2.
4. ≥ 90% identical criterion levels over 5 independent runs; no 2-point swing.
5. "Insufficient evidence" on ≤ 10% of criterion scores.
6. Zero emotion/intention/attention statements about the student.

Criteria that miss 3 are shown as "beta".

## Validation data

- **Scripted set:** psychiatry scenarios × strong/mixed/weak versions with planted behaviours and scripted patient lines (`scenarios/scripts/`), each to be performed by ≥ 2 people with the recording kit. Labels come from the script.
- **Pilot:** 50 recordings (≈35 real, ≈15 scripted), each rated by 3 trained psychiatry educators (`trainr rating-sheet`, `trainr agreement`).
- **Until those exist:** the same scripts rendered as synthetic sessions (Polly voices + edited Mixkit stock video of a real doctor), and public data: PriMock57 (real GP consultations, audio) and AnnoMI (expert-coded counselling transcripts). They test the pipeline and give supporting evidence; they are not the benchmark. Results: `docs/results.md`.
