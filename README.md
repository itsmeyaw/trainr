<div align="center">

<img src="web/public/vippy.svg" alt="Vippy, the trainr mascot" height="96" />

# trainr

**Scores a medical student's communication in a mock video interview with an AI-simulated patient, and explains every score with timestamped evidence.**

[![Status: research proof of concept](https://img.shields.io/badge/status-research_proof_of_concept-f59e0b?style=flat-square)](docs/results.md)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776ab?style=flat-square&logo=python&logoColor=white)](https://www.python.org)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![LiveKit](https://img.shields.io/badge/LiveKit-realtime_video-1f1f1f?style=flat-square)](https://livekit.io)
[![Claude on Amazon Bedrock](https://img.shields.io/badge/Claude-Amazon_Bedrock-d97757?style=flat-square)](https://aws.amazon.com/bedrock/)

[Features](#features) • [How it works](#how-it-works) • [Results](#results) • [Web app](#web-app) • [Command line](#command-line) • [Documentation](#documentation)

</div>

trainr gives medical students feedback on how they communicate. A student interviews an AI-simulated patient on video, and trainr scores the recording with evidence for every score, linked to the exact moment. It is a research proof of concept, first aimed at psychiatric interviews, and answers the [Avelios challenge at HackaTUM 2026](docs/challenge.md).

## Features

- **Voice-first realism.** Speech in and out over LiveKit and ElevenLabs. The microphone stays open, a short "mm-hm" does not interrupt the patient, and being talked over makes it clam up. Optional filler sounds (a breath, "hmm") fill the pauses.
- **Patient engine.** Each case is a knowledge graph. A locked fact never reaches the reply model until the student asks for it the right way. The patient opens up when listened to, goes quiet when talked over, and plays at three difficulty levels.
- **Feedback coach.** Shows what the student covered, what they missed and how they communicated.
  - **Evidence for every score.** Each level cites numbered utterances and events, and each citation links to that moment in the recording.
  - **Behaviour, never emotion.** It reports what was said and done ("smiled at 00:43 while the patient described hopelessness"), never what the student felt, in line with EU AI Act Art. 5(1)(f)/Recital 18.
  - **Two grades.** The interview and the written record each get an A–E grade, each with a safety cap.
  - **No guessing.** Too little evidence gives "insufficient evidence".
  - **Practice.** A Debrief shows the patient's side, and optional Drills let the student retry one moment.
- **Embodiment.** The patient is a photo figure: more eye contact and expression as it opens up, and a nod or a look away in reaction to what the student says. Replies carry voice tags such as `[sighs]`.
- **Case creator.** A teacher describes a patient (severity, sex, age, risk, what brought it on, how they talk) in the "Generate a patient" tab, and trainr builds a new case. Each clinical statement is backed by a quote from a vetted source (StatPearls, MedlinePlus, Europe PMC), and a reviewer publishes the result.

## How it works

```mermaid
flowchart LR
    S["Session<br/>folder"] --> M["Measure<br/>no LLM"] --> T["Timeline<br/>U034, E012"] --> J["Judge<br/>LLM × 3"] --> V["Verify<br/>in code"] --> R["Score<br/>in code"] --> O["Report<br/>JSON + HTML"]
    classDef llm fill:#fff3e0,stroke:#d97757,color:#222
    class J llm
```

1. **Measure** (no LLM). Detectors turn the recording into numbered utterances (`U034`) and events (`E012`): words with timings (Amazon Transcribe, or ElevenLabs Scribe in the web app), speech activity (Silero VAD), voice against the student's own baseline (Praat), and face, gaze and head movement (MediaPipe).
2. **Judge** (Claude Sonnet 5.5 on Bedrock). For each criterion, it answers observable yes/no checks as present, partial, absent or not observable, citing ids. Three runs are combined by their median, and a flat disagreement becomes "unverified".
3. **Verify** (code). Drops citations that do not exist, misquote, fall outside the cue's time window, or attribute feelings, intentions or attention to the student. One retry.
4. **Score** (code). Checks → 1–5 per criterion → weighted domains → A–E grade, with a safety gate (a missed risk inquiry caps the grade at D) and "insufficient evidence" instead of guessing.
5. **Report.** Each criterion's level, the anchor it met and its checks, with evidence buttons that jump to that moment in the recording. It ends with the three next steps most worth practising.

## Results

Measured on synthetic and public data. Details, caveats and the commands to reproduce them are in [`docs/results.md`](docs/results.md).

| What was checked | Data | Result |
|---|---|---|
| Planted behaviours found | 13 scripted synthetic sessions, 7 behaviour types | F1 1.00, no false alarms |
| Checks and levels vs the scripts | the same sessions | 99% of checks, 93% of levels exact (100% within one level) |
| Stability over reruns | 5 independent reruns (scripted), 3 (real speech) | 97% and 93% identical levels, never a 2-level swing |
| Transcription of real speech | PriMock57, 6 GP consultations | 9% word error, fillers kept |
| Cited evidence supports its finding | blind audit of 100 findings | 96% |
| High- vs low-quality counselling | AnnoMI, 46 expert-coded transcripts | AUC 0.93 on the verbal criteria |

## Web app

A student picks a case and a difficulty, reads the door note, and interviews a live AI patient on video for up to 15 minutes. They then write a psychiatric assessment note and get two grades: the interview (the pipeline above, on their own recording) and the record (graded in two stages, with a safety cap). The Report also shows what the record missed and a Debrief of the patient's side, and optional Drills let the student retry one moment, never graded.

```mermaid
flowchart TB
    subgraph live["Live interview"]
        direction LR
        browser["Browser<br/>web/ (Next.js)"] <-->|"video + audio"| lk(("LiveKit<br/>Cloud")) <-->|"audio"| agent["agent/<br/>live patient"]
    end
    subgraph back["Records and grading"]
        direction LR
        api["server/<br/>FastAPI"] <--> db[("Postgres")] <--> worker["worker<br/>ingest + score,<br/>record grader"]
    end
    live -->|"the browser calls the API,<br/>agent/ posts every turn"| back
```

The live patient (`agent/`) chains ElevenLabs speech-to-text, a controller that decides what the patient may say (TypeSafe Jev labels each student turn), Claude Haiku 5.5 on Bedrock for the reply and ElevenLabs for the voice.

### Run it

You need Docker with Compose, and accounts for LiveKit Cloud, ElevenLabs, TypeSafe and AWS (Claude on Bedrock).

```sh
cp .env.example .env          # fill in the keys below
docker compose up --build     # http://localhost:3000
```

| Variable | Purpose |
|---|---|
| `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | The LiveKit Cloud project that carries the interview (`wss://<project>.livekit.cloud`) |
| `ELEVENLABS_API_KEY` | The patient's voice and speech-to-text. Use the `sk_` secret, not the key ID |
| `TYPESAFE_API_KEY` | TypeSafe Jev, which labels each student turn |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Claude on Bedrock (policy below). Add `AWS_SESSION_TOKEN` for temporary credentials |
| `INTERNAL_TOKEN` | Any long random string (`openssl rand -hex 24`). The `agent` service uses it to post turns to the API |

Recordings and session folders land in `data/app/`, so `uv run trainr score data/app/sessions/<id>` works on them too. `scripts/agent_smoke.py` talks to a running patient with a synthetic voice and prints its response delays.

### Configuration

Optional settings for `.env`:

| Variable | Effect |
|---|---|
| `PATIENT_MODEL` | Reply model. Defaults to `us.anthropic.claude-haiku-5-5`, and `us.anthropic.claude-sonnet-5-5` also works |
| `BEDROCK_REGION` | Region of the reply model. Defaults to `us-east-1` |
| `AGENT_NAME` | Name the `agent` service registers under in LiveKit (default `trainr-patient`). Each person sharing a LiveKit project needs their own, or LiveKit may send one person's interview to another's patient |
| `PATIENT_FILLERS=1` | Plays a breath, "hmm" or "well..." while the reply is prepared, for cases with clips in `scenarios/cases/fillers/<case>/` |
| `DRILLS=1` | Adds "Try a moment again" to the Report |

<details>
<summary>AWS policy for the Bedrock key</summary>

The key only needs Claude on Bedrock, through the US inference profiles in `us-east-1` (replace `<account>`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream"
      ],
      "Resource": [
        "arn:aws:bedrock:us-east-1:<account>:inference-profile/us.anthropic.claude-haiku-5-5",
        "arn:aws:bedrock:us-east-1:<account>:inference-profile/us.anthropic.claude-sonnet-5-5",
        "arn:aws:bedrock:*::foundation-model/anthropic.claude-haiku-5-5",
        "arn:aws:bedrock:*::foundation-model/anthropic.claude-sonnet-5-5"
      ]
    }
  ]
}
```

</details>

<details>
<summary>Lower latency from Europe</summary>

From Europe the patient answers about 0.1 s sooner through the EU profile. Allow `arn:aws:bedrock:eu-central-1:<account>:inference-profile/eu.anthropic.claude-haiku-5-5`, then set `PATIENT_MODEL=eu.anthropic.claude-haiku-5-5` and `BEDROCK_REGION=eu-central-1`. Background: [`docs/research/11-voice-latency.md`](docs/research/11-voice-latency.md).

</details>

<details>
<summary>Public demo on one EC2 instance</summary>

Browsers only allow camera and microphone on HTTPS or localhost, so the demo runs behind Caddy. Use an x86 instance with 8 vCPUs and ports 80 and 443 open. LiveKit Cloud carries the interview, so no UDP ports are needed.

```sh
SITE_ADDRESS=<ip-with-dashes>.sslip.io docker compose -f compose.yaml -f compose.ec2.yaml up --build -d
```

The app has no login: a session's unguessable link is its access, and the API never lists sessions.

</details>

### Cases and difficulty

A case is playable when its file has a knowledge graph (`facts`, `icd10`, `risk`, `record`), as in [`scenarios/cases/depression_risk.yaml`](scenarios/cases/depression_risk.yaml). The record grader's ICD-10 checklist is written for depressive episodes, so a case with another diagnosis needs its criteria first. Cases are copied into the Docker images, not mounted: after editing one, run `docker compose up -d --build`.

Difficulty (easy, normal or hard) sets how cooperative the patient is: on easy it offers leads nobody asked for, and on hard it hedges and, asked coldly, denies sensitive facts ([listen](docs/evidence/difficulty/)). Captions in the interview are off by default, as in a real consultation, and one click turns them on.

## Command line

The `trainr` CLI scores recordings and runs the evaluation, with no web app involved.

| Command | What it does |
|---|---|
| `trainr score <session>` | Scores one session folder (`--runs`, `--model`, `--no-video`, `--rejudge`) |
| `trainr ingest <raw> <session> --case <id>` | Turns what the recording kit saved into a session folder |
| `trainr synth <script> <session>` | Builds a synthetic session from a script (Polly voices, stock video) |
| `trainr eval <sessions…>` | Scores labelled sessions: accuracy against the labels, stability, cost |
| `trainr rating-sheet <sessions…>` | Writes a blank rating sheet for human raters |
| `trainr agreement <ratings.csv> <sessions…>` | Measures agreement with human raters (QWK, ICC, exact and within one level) |
| `trainr rubric-doc` | Prints the rubric as a rater guide in Markdown (`docs/rubric.md` is its output) |

### Setup

```sh
uv sync                    # Python 3.12, MediaPipe, Silero VAD, parselmouth, boto3
uv sync --group kit        # + LiveKit SDKs and Playwright, for the recording kit and scripts/app_selftest.py
```

You need [uv](https://docs.astral.sh/uv/), `ffmpeg` and `ffprobe` on your `PATH`, plus AWS credentials with access to Bedrock (Claude Sonnet 5.5 in `us-east-1`), Amazon Transcribe, S3 and, for synthetic sessions, Polly. The S3 bucket `trainr-poc-<account>-us-east-1` is created on first use, and the MediaPipe face model downloads on first run.

### Score a recording

```sh
uv run trainr score data/sessions/<session>      # → data/sessions/<session>/out/report.html
```

A session folder holds:

- `student.mp4` or `student.webm`: camera and microphone. Alternatively `conversation.wav`, with the student on the left channel and the patient on the right.
- `patient_log.json`: what the patient said and when.
- `layout.json`: the calibration segments.
- `case.yaml`: the case, with its persona, planted cues and expected actions.
- `labels.json`: optional, for scripted sessions.

Details are in [`docs/design.md`](docs/design.md) under "Session folder".

### Record sessions with LiveKit

```sh
livekit-server --dev                                     # or your LiveKit Cloud URL/keys via LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET
uv run --group kit python kit/server.py                  # student page on http://localhost:8765
uv run --group kit python kit/patient.py --room demo --script scenarios/scripts/depression_risk-strong.yaml --out data/raw/demo
# open http://localhost:8765/?session=demo&script=depression_risk-strong, wear wired headphones, press Start
uv run trainr ingest data/raw/demo data/sessions/demo --case depression_risk
uv run trainr score data/sessions/demo
```

The student page switches off echo cancellation, noise suppression and auto-gain, then runs a 12-second gaze calibration (camera → patient → notes). It records the camera with stereo audio (left: microphone, right: patient as heard) on one clock and shows the script with stage directions. The scripted patient (`kit/patient.py`) waits for the student to finish, stops when talked over and logs what it played.

To use your own patient, log each utterance (text, start, end, interrupted, cue ids) and keep the student-side stereo recording, and `trainr ingest` aligns the two. `kit/selftest.py` runs the whole chain with fake media in headless Chrome.

### Evaluate

```sh
uv run trainr synth scenarios/scripts/<script>.yaml data/sessions/<script>     # synthetic session from a script
uv run trainr eval data/sessions/<...> --reruns 2 --out data/eval.json         # accuracy vs labels, stability, cost
```

`eval` reports, per behaviour type, the precision, recall and F1 of detecting planted behaviours. It also reports check statuses and criterion levels against the script, abstention, stability over reruns, emotion-wording violations and cost.

Two scripts check the pipeline on public data: `scripts/primock.py` (real GP consultations) and `scripts/annomi.py` (expert-coded counselling transcripts). Most scripts call paid services and none load `.env`, so run them as `set -a; . ./.env; set +a; <venv>/bin/python scripts/<x>.py`. Each docstring names the environment and services it uses.

## Project layout

| Path | Contents |
|---|---|
| `src/trainr/` | The scoring pipeline and the `trainr` CLI (the rubric is `rubric.yaml`) |
| `server/` | Web app API (FastAPI), grading worker and record grader (`record_rubric.yaml`) |
| `agent/` | The live patient: its LiveKit agent and controller |
| `web/` | Next.js front end ([`web/README.md`](web/README.md)) |
| `kit/` | LiveKit recording kit: student page, scripted patient, server, self-test |
| `scenarios/` | `cases/` (case files) and `scripts/` (fully written interviews with planted behaviours and expected labels) |
| `scripts/` | Public-data checks (PriMock57, AnnoMI), the evidence audit, smoke tests and other dev tools |
| `docs/` | Design, results and research |
| `tests/` | Unit tests for the pipeline |

These are four independent projects with no root workspace, so run each one's tests from its own directory. They need no credentials or services.

```sh
uv run pytest                                                              # pipeline
(cd server && uv run pytest)                                               # API, worker, record grader
(cd agent && uv run pytest)                                                # live patient and controller
(cd web && npm run lint && npx tsc --noEmit && npm test && npm run build)  # front end
```

On a fresh checkout, run `npx next typegen` in `web/` first, or `tsc` fails with "Cannot find name 'PageProps'".

## Documentation

| Document | What is in it |
|---|---|
| [`docs/design.md`](docs/design.md) | Principles, pipeline, session-folder contract, rubric and the acceptance bar |
| [`docs/results.md`](docs/results.md) | What has been shown, on what data, and what has not |
| [`docs/rubric.md`](docs/rubric.md) | The rater guide, generated from the rubric |
| [`docs/research/`](docs/research/) | The research it rests on, 01–11, with a fact-check in 08 |
| [`GLOSSARY.md`](GLOSSARY.md) | The project's terms |
| [`.out-of-scope/`](.out-of-scope/) | Rejected ideas |
| [`docs/challenge.md`](docs/challenge.md) | The Avelios brief for HackaTUM 2026 |
| [`docs/ground-truth-roadmap.md`](docs/ground-truth-roadmap.md) | A proposal for collecting expert ratings |

## Data sources

Synthetic sessions use stock video from Mixkit clips 4833 and 4834 (Mixkit free licence). Public-data checks use PriMock57 (CC BY 4.0) and AnnoMI (public domain).
