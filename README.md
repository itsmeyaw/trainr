# trainr

Scores a medical student's communication in a recorded mock video consultation with an AI-simulated patient, and explains every score with timestamped evidence. Research proof of concept, first aimed at psychiatric interviews.

The hackathon brief it answers (Avelios, HackaTUM 2026) is summarised in [`docs/challenge.md`](docs/challenge.md). The design is in [`docs/design.md`](docs/design.md), the key decisions and why in [`docs/adr/`](docs/adr/) (the web app: ADR-0009), the project's terms in [`GLOSSARY.md`](GLOSSARY.md) and rejected ideas in [`.out-of-scope/`](.out-of-scope/); the research it rests on is in [`docs/research/`](docs/research/) (01–11, with a fact-check in 08); the rater guide generated from the rubric is [`docs/rubric.md`](docs/rubric.md).

**Status** ([`docs/results.md`](docs/results.md)): on 13 scripted synthetic sessions every planted behaviour was found (F1 1.00, 7 types), 99% of labelled checks and 93% of levels matched the scripts, and five independent reruns agreed on 97% of levels (never a 2-level swing). On real speech (PriMock57) transcription error was 9% with fillers kept and reruns agreed on 93%. A blind audit found 96% of cited evidence supports its finding, and on expert-coded counselling transcripts (AnnoMI) the scores separate high- from low-quality sessions (AUC 0.93). **Not yet shown:** agreement with expert raters, which needs the rated pilot, and non-verbal accuracy on real student webcams.

## What it does

```
session folder ─▶ measure ─▶ timeline ─▶ LLM checks ×3 ─▶ verify in code ─▶ rules → levels ─▶ report.json + report.html
```

1. **Measure** (no LLM): words with timings (Amazon Transcribe), speech activity (Silero VAD), voice (Praat: pitch, rate, pauses, loudness vs the student's own baseline), face/gaze/head (MediaPipe on every frame: smiles, brow lowering, gaze region after per-session calibration, nods, turning away, leaning). Each becomes a numbered event (`E012`) or utterance (`U034`).
2. **Judge** (Claude Sonnet 5.5 on Bedrock): for each criterion, marks observable yes/no checks as present / partial / absent / not observable, citing ids. Three runs per check, combined by their median (absent < partial < present); a flat disagreement → "unverified".
3. **Verify** (code): drops citations that do not exist, misquote, fall outside the cue's time window, or attribute feelings, intentions or attention to the student. One retry.
4. **Score** (code): checks → 1–5 per criterion → weighted domains → A–E, with a safety gate (a missed risk inquiry caps the grade at D) and "insufficient evidence" instead of guessing.
5. **Report**: per-criterion level, the anchor met, each check with evidence buttons that jump to that moment in the video, and the three next steps worth practising.

It never infers emotions: it reports behaviour ("smiled at 00:43 while the patient described hopelessness"), as required for scientific validity and by EU AI Act Art. 5(1)(f)/Recital 18 (`docs/research/05`).

## Web app

A student holds a 15-minute video consultation with a live AI patient, writes a psychiatric assessment note, and gets two grades: the interview (the pipeline below, on their own recording) and the record (two-stage grader with a safety cap). Design: [`docs/adr/0009`](docs/adr/0009-live-patient-interviews-and-record-grading.md).

```
browser (web/, Next.js) ──LiveKit Cloud──▶ agent/ (patient: ElevenLabs STT → controller + Decisions API → Claude Haiku → ElevenLabs TTS, optional Simli avatar)
        │                                        │ posts every turn
        └──────────── api (server/, FastAPI) ◀───┘──▶ Postgres ◀── worker (trainr ingest + score, record grader)
```

```sh
cp .env.example .env          # OpenAI, ElevenLabs (the sk_ secret) and LiveKit Cloud keys, an INTERNAL_TOKEN and an AWS key
docker compose up --build     # http://localhost:3000
```

The AWS key in `.env` only needs Claude on Bedrock, through the US inference profiles in `us-east-1` (replace `<account>`):

```json
{"Version": "2012-10-17", "Statement": [{"Effect": "Allow",
  "Action": ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
  "Resource": ["arn:aws:bedrock:us-east-1:<account>:inference-profile/us.anthropic.claude-haiku-5-5",
               "arn:aws:bedrock:us-east-1:<account>:inference-profile/us.anthropic.claude-sonnet-5-5",
               "arn:aws:bedrock:*::foundation-model/anthropic.claude-haiku-5-5",
               "arn:aws:bedrock:*::foundation-model/anthropic.claude-sonnet-5-5"]}]}
```

Several people sharing one LiveKit project each set their own `AGENT_NAME` in `.env`, or LiveKit may send one person's Interview to another's patient. From Europe the patient answers about 0.1 s sooner through the EU profile: allow `arn:aws:bedrock:eu-central-1:<account>:inference-profile/eu.anthropic.claude-haiku-5-5` and set `PATIENT_MODEL=eu.anthropic.claude-haiku-5-5` and `BEDROCK_REGION=eu-central-1` (`docs/research/11-voice-latency.md`).

Wear wired headphones (the patient's voice must not reach the microphone) and use Chrome or Edge. Recordings and session folders land in `data/app/`, so `uv run trainr score data/app/sessions/<id>` works on them too. For a public demo on one EC2 instance (x86, 8 vCPU, ports 80 and 443): `SITE_ADDRESS=<ip-with-dashes>.sslip.io docker compose -f compose.yaml -f compose.ec2.yaml up --build -d` gives HTTPS through Caddy. `scripts/agent_smoke.py` talks to a running patient with a synthetic voice and prints its response delays. Tests: `uv run pytest` in the repo root, `server/` and `agent/`.

Cases are playable when their file has a knowledge graph (`facts`, `icd10`, `risk`, `record`, as in `scenarios/cases/depression_risk.yaml`); the record grader's ICD-10 checklist is written for depressive episodes, so a case with another diagnosis needs its criteria first. Captions in the call are off by default, as in a real consultation, and one click turns them on.

## Setup

```sh
uv sync                    # Python 3.12, MediaPipe, Silero VAD, parselmouth, boto3
uv sync --group kit        # + LiveKit SDKs and Playwright, for the recording kit
```

AWS credentials with access to Bedrock (Claude Sonnet 5.5 in `us-east-1`), Amazon Transcribe, S3 (a bucket `trainr-poc-<account>-us-east-1` is created on first use) and, for synthetic sessions, Polly.

## Score a recording

```sh
uv run trainr score data/sessions/<session>      # → data/sessions/<session>/out/report.html
```

A session folder holds `student.mp4|webm` (camera + microphone, or `conversation.wav` with the student left and the patient right), `patient_log.json` (what the patient said and when), `layout.json` (calibration segments), `case.yaml` (scenario, planted cues, expected actions) and optionally `labels.json`. Details: `docs/design.md` → "Session folder".

Cost: about $0.2–0.5 of Bedrock per 15-minute interview with three judge runs, plus $0.09 Transcribe. Run time: a few minutes on a laptop CPU.

## Record sessions with LiveKit

```sh
livekit-server --dev                                     # or your LiveKit Cloud URL/keys via LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET
uv run --group kit python kit/server.py                  # student page on http://localhost:8765
uv run --group kit python kit/patient.py --room demo --script scenarios/scripts/depression_risk-strong.yaml --out data/raw/demo
# open http://localhost:8765/?session=demo&script=depression_risk-strong, wear wired headphones, press Start
uv run trainr ingest data/raw/demo data/sessions/demo --case depression_risk
uv run trainr score data/sessions/demo
```

The page switches off echo cancellation, noise suppression and auto-gain, runs a 12-second gaze calibration (camera → patient → notes), records the camera with stereo audio (left: microphone, right: patient as heard) on one clock, and shows the script with stage directions for planted behaviours. The scripted patient (`kit/patient.py`) waits for the student to finish, stops when talked over, and logs what it played. `kit/selftest.py` runs the whole chain with fake media in headless Chrome.

To use your own patient agent, log each utterance (text, start, end, interrupted, cue ids) and keep the student-side stereo recording; `trainr ingest` aligns the two.

## Evaluate

```sh
uv run trainr synth scenarios/scripts/<script>.yaml data/sessions/<script>     # synthetic session from a script
uv run trainr eval data/sessions/<...> --reruns 2 --out data/eval.json         # accuracy vs labels, stability, cost
```

`eval` reports, per behaviour type, detection precision/recall/F1 of planted behaviours; check statuses and criterion levels against the script; abstention; stability over reruns; emotion-wording violations; cost. Public-data checks: `scripts/primock.py` (real GP consultations: transcription, timing, stability) and `scripts/annomi.py` (expert-coded counselling transcripts: known-groups validity of the verbal checks).

## Layout

```
src/trainr/   session, audio, video, timeline, judge, verify, rules, score, report, rubric.yaml, ingest, synth, evaluate, cli
server/       web app API (FastAPI), grading worker and record grader (record_rubric.yaml)
agent/        the live patient: LiveKit agent and its controller
web/          Next.js front end
kit/          LiveKit recording kit: student page, scripted patient, server, self-test
scenarios/    cases/ (case files) and scripts/ (scripted role-plays with planted behaviours and expected labels)
scripts/      public-data checks (PriMock57, AnnoMI)
docs/         design, results, research, adr (decision records)
tests/        unit tests (uv run pytest)
```

Stock video in synthetic sessions: Mixkit clips 4833/4834 (Mixkit free licence). PriMock57: CC BY 4.0. AnnoMI: public domain.
