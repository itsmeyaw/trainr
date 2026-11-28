# 04 — AWS services & Bedrock models for trainr (incl. live account check)

**Researched: 2026-11-28** · Research agent 04 (AWS services/models & account check)

**Scope.** Which AWS services and Amazon Bedrock models (as of late Nov 2026) fit trainr's pipeline: perception (ASR, prosody, face/gaze/pose, video LLMs) → evidence timeline → LLM judge with structured, timestamped output. Covers capabilities, limits, prices, regions and deprecations, plus a **read-only** check of AWS account `109850456914`. Prices are us-east-1 list prices, Standard tier, USD. "Global" means a global cross-Region inference (CRIS) profile, which can route anywhere. "Geo" means `us.`/`eu.` profiles, which stay inside the geography and cost about 10 % more. General visual/audio models, clinical frameworks, validation and judge techniques are covered by sibling reports.

---

## TL;DR

1. **Only two model families in this account take video natively.**
   - **Amazon Nova** (Nova 2 Lite GA; Nova Pro/Lite v1): frames only, **audio ignored**, 1 fps, 672×672 [3][5].
   - **TwelveLabs Pegasus 1.5**: visual + audio + speech, JSON-schema or timestamped-segment output, **$0.00049 per video-second** (≈$0.44 per 15 min) [1][6][7][8].
   - Nova 2 Pro and Nova 2 Omni are gated previews and not in the account [13]. **Nova Premier reached EOL on 2026-09-14** [12].
2. **No judge-class Bedrock LLM accepts audio or video.** Claude, GPT, Grok, Kimi and Qwen3-VL take text and images only [16][17]. The judge must reason over a text **evidence timeline**, optionally with a few keyframes.
3. **Judge candidates:**
   - **Claude Opus 5.5**: $4/$20 per M (global), 1M context, 128K output, always-on adaptive thinking, structured outputs, prompt caching, no batch [1][16].
   - **Claude Sonnet 5.5**: $2/$10.
   - **GPT-6.2 Sol**: $2/$10; flagged traffic retained up to 30 days [21].
   - **Claude Haiku 5.5**: $0.10/$0.50, cheap enough for evidence extraction.
   - Bedrock structured outputs reject numeric `minimum`/`maximum` and allow ≤12 optional properties [18].
4. **ASR is cheap now.**
   - **Transcribe batch costs $0.006/min**, cut from $0.024 in mid-2026 [2][32][48]. It gives word timings and confidence, diarization up to 30 speakers, and 2 channels at no extra cost [28].
   - **Call Analytics** ($0.03/min) adds talk/non-talk time, interruptions, loudness (0–100), talk speed and sentiment. It **requires two-channel audio** [29][30].
5. **Rekognition Video face detection** ($0.10/min) returns smile, emotions, pose and eyes-open, but **`EyeDirection` and `FaceOccluded` are always null for video** [35].
   - Gaze needs `DetectFaces` on frames ($0.001/image) or your own model.
   - Emotion labels describe appearance only.
   - Rekognition Streaming closed to new customers on 2026-04-30; People Pathing ended on 2025-10-31 [37].
6. **Frame-accurate non-verbal evidence (≥10 fps) needs your own CV models.**
   - CPU route: Fargate, or Lambda, whose timeout is now 30 min [43].
   - GPU route: **SageMaker async inference**, which can scale to zero (ml.g6.xlarge $1.1267/h) [2][44].
   - **The account's EC2 G/VT vCPU quota is 0.** This blocks ECS, Batch and Lambda-GPU until it is raised; SageMaker endpoint quotas (g5 = 2, g6 = 1) are already usable [1].
7. **Bedrock Data Automation (BDA) video** costs $0.05/min standard and $0.084/min custom. It gives summaries, chapters and transcripts, but no face, gaze or prosody signals, so it is not a fit as primary perception [2][23].
8. **Account check:**
   - The account uses an IAM user with **AdministratorAccess**.
   - The Anthropic first-time-use form is already submitted.
   - All candidate models are AUTHORIZED.
   - Marketplace agreements are **not yet created** for TwelveLabs and GPT-6.2 Sol/5.5; they are created automatically on the first call [22].
   - The data-retention mode is **`aws_review`** and invocation logging is **off** [1][21].
9. **EU (eu-central-1).**
   - Nova 2 Lite and the Claude 5.5 family have `eu.` geo profiles.
   - **Pegasus 1.5 is `global.` only**, so data may leave the EU. Pegasus 1.2 has an `eu.` profile but is Legacy.
   - HealthScribe and Call Analytics generative summaries are US-only [1][11][29][34].
10. **Cost.** A full plausible pipeline costs **≈$2.9 per 15-min interview**, of which the Opus 5.5 judge is ≈$1.5. That fits one Opus pass, or about 3 Sonnet 5.5 passes, under the $5 ceiling (§4).

---

## 1. Comparison tables

### (a) Bedrock models with video and/or audio input

| Model (ID → profile) | State in account | Video limits | Sampling / audio | Context / max out | Structured output | us-east-1 / EU | Price |
|---|---|---|---|---|---|---|---|
| **Nova 2 Lite** `amazon.nova-2-lite-v1:0` → `us.`/`global.` (no in-Region) | GA | S3 ≤1 GB, base64 ≤25 MB, 1 video per request | 1 fps for ≤16 min, then 960 frames (docs conflict, §5); 672×672; **no audio**; ≈288 tokens/frame | 1M / 64K; reasoning low/med/high | Tool use only (Bedrock "structured outputs" not supported) | geo+global / `eu.`+global | $0.30/$2.50 per M (global), $0.33/$2.75 (geo); batch & Flex −50 % [2][3][4] |
| **Nova Pro v1** `amazon.nova-pro-v1:0` | Active | Same; ≤960 frames | 1 fps for ≤16 min; no audio | 300K / 10K | Tool use | in-Region+`us.` / `eu.` | $0.80/$3.20 [2][5] |
| **Nova Lite v1** `amazon.nova-lite-v1:0` | Active | Same | Same | 300K / 10K | Tool use | Same | $0.06/$0.24 [2][5] |
| **Pegasus 1.5** `twelvelabs.pegasus-1-5-v1:0` → `us.`/`global.` only | Active; agreement not yet created | ≤2 h, <2 GB via S3 (**bucket must be in the calling Region**); 360×360–5184×2160 | **Visual + audio + speech**; frame rate unpublished (**UNVERIFIED**) | 261,120 tokens (input + output) / 98,304 | JSON Schema with a `timestamp` type; `time_based_metadata` segments with `enum` fields; clip `start_time`/`end_time` | US geo+global / **global only** | **$0.00049 per video-s + $7.50 per M output**; no batch, no Guardrails, Invoke API only [1][6][7][8] |
| Pegasus 1.2 `twelvelabs.pegasus-1-2-v1:0` | **Legacy**, EOL 2027-03-22 | ≤1 h | Visual + audio | — / 4,096 | JSON Schema | Yes / `eu.` | Same as 1.5 [10][11] |
| Nova 2 Pro (preview) | **Not in account** (gated, Nova Forge) | — | Text, image, video, audio | 1M / 64K [49] | — | — | $1.25/$10 global [2][13] |
| Nova 2 Omni (preview) | **Not in account** | — | Text, image, video, speech → text and image | 1M | — | — | $0.30 (audio $1.00) / $2.50 [2][13] |
| Voxtral Small 24B / Mini 3B `mistral.voxtral-small-24b-2507` | API: ACTIVE. Card: **Legacy, EOL 2027-03-30** | Speech + text in | — | 32K | — | in-Region / eu-west-1, eu-west-2 only | $0.10/$0.30 (Mini $0.04/$0.04) [1][15][17] |
| Nova 2 / 2.5 Sonic | Active | Speech-to-speech streaming (patient simulation, not judging) | — | — | — | us-east-1 | Speech $3/$12 per M [2] |
| Nova Multimodal Embeddings; Marengo Embed 3.0 | Active (Marengo agreement not yet created) | Video and audio embeddings, search only | — | — | — | — | $0.0007 per video-s; $0.00014 per audio-s [1][2] |
| Image-only (send frames): Claude 4.x/5.x, GPT-5.x/6.x, Qwen3-VL 235B, Pixtral Large, Kimi K3.x, Grok 4.6/4.7, Llama 4 (Legacy) | Active / Legacy | No video | — | e.g. Qwen3-VL 256K / 8K | Varies | — | Qwen3-VL $0.53/$2.66 [11][15][17] |

There is no Qwen-Omni or Llama-4 video model on Bedrock. Custom Model Import accepts Qwen2/2.5-VL architectures, but video via Custom Model Import is **UNVERIFIED** [26].

### (b) Judge LLMs (text and images in)

| Model → profile | Context / out | Reasoning | Structured output | Caching | Batch / Flex | $ per M in / out (global) | Notes |
|---|---|---|---|---|---|---|---|
| **Claude Opus 5.5** `anthropic.claude-opus-5-5` → `global.`/`us.`/`eu.` | 1M / 128K | Adaptive thinking **always on**; effort low…max | Yes (`output_config.format` / Converse `outputConfig.textFormat`); `tool_choice` auto/none only | Explicit; ≥512 tokens; 5 min or 1 h | No / No | **4 / 20**; cache read 0.20, write 5 (5 min) or 8 (1 h) | Not a Bedrock Evaluations judge [1][16][20] |
| **Claude Sonnet 5.5** | 1M / 128K | Adaptive on by default | Yes | Explicit | No / No | **2 / 10**; cache read 0.10 | Cache-read price cut 50 % on 2026-10-07 [15][16] |
| Claude Haiku 5.5 | 1M / 128K | Adaptive, can be disabled | Yes | Explicit | No / No | **0.10 / 0.50** | Extractor / pre-pass [1][16] |
| Claude Fable 5.2 | 1M / 128K | Always on; **temperature must be 1.0** | — | Explicit | No | 8 / 40 | **All traffic retained ≤30 days**; needs `aws_review` [16][21] |
| Claude Opus 5 / Opus 4.8 | 1M / 128K | Adaptive | Yes | Explicit | **Batch −50 %** | 5/25 (batch 2.5/12.5) | Opus 4.8 is an Evaluations custom-metric judge [1][16][19][20] |
| Claude Sonnet 4.6 | 1M / 64K | Adaptive (off by default) | Yes | Explicit | **Batch −50 %** | 3/15 (batch 1.5/7.5) | Evaluations judge [2][16][20] |
| **GPT-6.2 Sol** `openai.gpt-6.2-sol` → `global.`/`us.` | 1.05M / 128K | Yes (details **UNVERIFIED**) | JSON Schema | Cache read 0.10 | Model card: Standard only | **2 / 10** | Flagged traffic retained ≤30 days; EU via `global.` only [1][17][21] |
| gpt-oss-120b `openai.gpt-oss-120b-1:0` | 128K / 16K | low/med/high | `response_format` | — | Batch & Flex −50 % | 0.15 / 0.60 | In-Region; no extra retention [2][17] |
| DeepSeek V3.2 `deepseek.v3.2` | 164K / **8K** | — | — | — | Batch | 0.62 / 1.85 | Output cap too small for long rationales [15][17] |
| Nova 2 Lite | 1M / 64K | low/med/high (no temperature at high) | Tool use | ≤20K cached tokens, 5 min | Batch & Flex −50 % | 0.30 / 2.50 | Cheapest long-context option [4][14] |

### (c) Perception services

| Service | Relevant output | Limits | Regions | Price |
|---|---|---|---|---|
| Transcribe batch | Word start/end time and confidence; diarization ≤30 speakers; channel ID; custom vocabulary / language model; PII redaction | 2 channels included in price | us-east-1, eu-central-1, … | **$0.006/min** [2][28][32] |
| Transcribe Call Analytics (post-call) | Talk time, non-talk time, interruptions, loudness (0–100), talk speed (wpm), sentiment (−5…+5 per quarter, label per turn), issues/outcomes, categories, gen-AI summary | **2-channel only** (agent/customer); ≤4 h; ≤500 MB | us-east-1, eu-central-1, eu-west-2; summaries us-east-1/us-west-2 (English) | $0.03/min + $0.0024/min summary [2][29][30][31] |
| Transcribe Medical | en-US medical ASR | — | Subset of Regions | $0.075/min [2] |
| HealthScribe | CLINICIAN/PATIENT roles, dialogue classes, medical terms, clinical note | en-US; 16 kHz+ | **us-east-1 only** | $0.10/min [2][34] |
| Rekognition Video `StartFaceDetection` (ALL attributes) | Pose, landmarks, smile, emotions, eyes/mouth open, quality…; **EyeDirection and FaceOccluded null** | ≤10 GB, ≤6 h, H.264 MP4/MOV, 20 concurrent jobs; timestamps not frame-accurate | Most Regions | $0.10/min [2][35][36] |
| Rekognition `DetectFaces` (image) | All attributes **including EyeDirection** | 5 MB per image; face ≥40 px at 1080p | Most Regions | $0.001/image [2][36] |
| BDA video / audio | Summary, chapter summaries (visual + audio), transcript with speakers, text in video, logos, moderation; custom fields per video or chapter | ≤240 min, ≤10 GB, 1 blueprint per video project, 20 concurrent jobs | us-east-1, eu-central-1, eu-west-1/-2 | Video $0.05/min (std), $0.084/min (custom); audio $0.006 / $0.009 [1][2][23][24] |
| Chime SDK voice tone analysis | Negative/neutral/positive from linguistic + tonal cues | Needs a media-insights pipeline and written consent | us-east-1, us-west-2 | **UNVERIFIED** [39] |

---

## 2. Account check results (read-only, 2026-11-28) [1]

- **Identity.** IAM user `yudhis-mbp-allrounder` has AWS-managed **AdministratorAccess**, with no inline policies and no groups. That means full permissions, including Marketplace subscribe. Long-lived admin keys on a laptop are a risk; the pipeline should use scoped roles.
- **Callable now in us-east-1:**

  | Group | Model IDs | Notes |
  |---|---|---|
  | Video | `amazon.nova-2-lite-v1:0` | `us.`/`global.` |
  | | `amazon.nova-pro-v1:0`, `amazon.nova-lite-v1:0` | |
  | | `twelvelabs.pegasus-1-5-v1:0` | `us.`/`global.` |
  | | `twelvelabs.pegasus-1-2-v1:0` | LEGACY |
  | Speech | `mistral.voxtral-small-24b-2507`, `mistral.voxtral-mini-3b-2507` | |
  | | `amazon.nova-2-sonic-v1:0`, `amazon.nova-2-5-sonic` | |
  | Judges (profile-only) | `anthropic.claude-opus-5-5`, `-sonnet-5-5`, `-haiku-5-5`, `-fable-5-2`, `-opus-5`, `-opus-4-8`, `-sonnet-4-6` | call as `global.<id>` or `us.<id>` |
  | | `openai.gpt-6.2-sol`, `gpt-6.1-sol`, `gpt-5.5` | profile-only |
  | | `xai.grok-4.7`, `moonshotai.kimi-k3.1` | profile-only |
  | Judges (on-demand) | `openai.gpt-oss-120b-1:0`, `deepseek.v3.2`, `qwen.qwen3-vl-235b-a22b` | |

- **Not callable.**
  - `amazon.nova-premier-v1:0` returns *"This model version has reached the end of its life"*. Note: the stale profile `us.amazon.nova-premier-v1:0` is still listed as ACTIVE.
  - Nova 2 Pro and Nova 2 Omni are absent.
  - `marengo-embed-2-7` reaches EOL on 2026-11-30.
- **Entitlements.** All checked models return `AUTHORIZED` with entitlement and Region `AVAILABLE`. The Marketplace `agreementAvailability` is **NOT_AVAILABLE** for Pegasus 1.5/1.2, Marengo 3.0, GPT-5.5 and GPT-6.2 Sol. It is created on the first invocation (≤15 min) or via `CreateFoundationModelAgreement`, and needs a payment method [22].
- **Settings.**
  - Anthropic first-time-use form: already submitted.
  - Data-retention mode: **`aws_review`** (set 2026-11-11).
  - Model invocation logging: **not configured**.
- **Quotas.**

  | Service | Quota |
  |---|---|
  | Pegasus 1.5 | 60 req/min (cross-Region), 30 concurrent |
  | Nova 2 Lite | 8M tokens/min; batch jobs need ≥100 records |
  | Claude (tokens/min) | Opus 5.5 30M, Sonnet 5.5 6M, Haiku 5.5 10M |
  | BDA | 20 concurrent video jobs |
  | **EC2 On-Demand G/VT** | **0 vCPU (Spot 0)** |
  | SageMaker endpoints | ml.g5.xlarge 2, ml.g6.xlarge 1, ml.g4dn.xlarge 2; GPU transform/processing 0 |
  | Fargate | 140 vCPU |
  | Lambda | 1,000 concurrent executions |
  | Transcribe | 250 concurrent jobs (Call Analytics 100) |

- **eu-central-1.**
  - `eu.` profiles exist for Nova 2 Lite, Nova Pro/Lite, Claude Opus 5.5 / Sonnet 5.5 / Haiku 5.5 / Opus 5 / Opus 4.8 / Sonnet 4.6, Pixtral Large and Pegasus 1.2.
  - Pegasus 1.5, the GPT family, Grok, Kimi and Fable are `global.` only.
  - No Voxtral in this Region.
- **Gaps to close:**
  1. Raise the EC2 G quota, only if you want ECS/Batch/Lambda on GPU.
  2. Create the TwelveLabs agreement.
  3. Choose a data-retention mode.
  4. Set up invocation logging and least-privilege roles.

---

## 3. Details

**3.1 Video/audio models.**
- **Nova 2 Lite.**
  - Resizes frames to 672×672 and samples 1 fps; AWS advises <16 min for high-motion video. "Audio tracks in videos are not processed" [3].
  - Profile-only access; Bedrock structured outputs not supported, so use tool use [4].
  - At reasoning effort "high", `temperature`/`maxTokens` cannot be set [14].
  - 1 fps is too coarse for nods, brief smiles and gaze shifts, so treat Nova as a holistic second opinion.
- **Pegasus 1.5** (on Bedrock from 2026-10-09 [9]).
  - `general` mode with `json_schema` supports a `timestamp` type. `time_based_metadata` returns `start_sec`/`end_sec` segments with `enum` fields [7].
  - TwelveLabs says it combines visual, audio and text, and the context window includes the audio transcription. English has full support; 12 other languages partial [8].
  - **Caveats:**
    1. AWS's own example used **249,408 input tokens for a 9.5-min clip**, against a 261,120-token context. How 15–20 min recordings fit is undocumented, so test or chunk with `start_time`/`end_time` [6][9].
    2. The blog uses camelCase (`analysisMode`) but the API reference uses snake_case [7][9].
    3. TwelveLabs dropped Pegasus 1.2 from its own platform on 2026-08-18 [8].
- **Previews and EOL.** Nova 2 Pro/Omni have been in early access for Nova Forge customers since 2025-12-02 and are still preview [13][2]. Nova Premier: **EOL 2026-09-14** [12]. Secondary sites give 2026-03-13 as the Legacy start (**UNVERIFIED**). AWS routes Nova Lite/Pro/Premier users to Nova 2 Lite [14].
- **Audio-native LLMs.** Only Voxtral (32K context) and the Sonic speech-to-speech models take audio. Neither is designed to grade paralinguistics (**UNVERIFIED** quality).

**3.2 Judge models.**
- **Claude 5.5 family** (Sept–Oct 2026): structured outputs on `bedrock-runtime`. Opus 5.5 supports only `tool_choice` auto/none, so force JSON via `output_config.format` [16].
- **Schema limits** [18]:
  - Every object needs `additionalProperties:false`.
  - ≤12 optional and ≤16 union-typed properties.
  - No numeric or length bounds, so encode grades as `enum`.
  - First use of a schema compiles a grammar (~90 s); grammars are cached 24 h.
- **Images.** Claude accepts keyframes up to 8000×8000 px within a 32 MB request [27].
- **Batch** halves the price but needs ≥100 records and excludes the 5.5 family. Use it for offline validation runs (Opus 5, Sonnet 4.6) [1][19].
- **Retention** [21]:
  - Fable 5.x: all traffic retained ≤30 days, with possible human review.
  - OpenAI frontier models: flagged traffic retained ≤30 days.
  - Claude 5.5, Nova and gpt-oss: unchanged.
  - Mode `none` blocks models that require retention.

**3.3 Bedrock platform features.**
- **BDA video** outputs summary, chapters, IAB categories, transcript with speakers, on-screen text, logos and moderation. Custom blueprints define video- or chapter-level fields. One audio track per video [23].
- **Evaluations** supports custom-metric LLM judges and "bring your own responses" [20].
  - Supported judges include Opus 4.8, Sonnet 4.6, Haiku 4.5, GPT-5.4/5.5 and Nova 2 Lite/Pro, but **not Claude 5.x or GPT-6.x**.
  - Judge tokens are billed at on-demand rates; human tasks cost $0.21 each [15].
  - It does not compute judge-vs-expert agreement (sibling 05).
- **Guardrails** ($0.15 per 1K text units for content filters, $0.10 for PII filters) [15] are not supported on Pegasus [6].
- **Prompt Management/Optimization** support Claude 5.5 [16].
- **AgentCore Evaluations** scores *agent traces*, which suits QA of the simulated patient, not the doctor [25].
- Bedrock Agents (2023 version) went into maintenance on 2026-07-30 [41].

**3.4 Transcribe.**
- Batch output `items` carry per-word time and confidence; diarization handles ≤30 speakers [28].
- Call Analytics is two-channel only, with loudness per second of speech and talk speed in wpm. Its sentiment is text-based [29][30][31].
- **For trainr:** produce stereo audio (left = doctor, right = AI-patient text-to-speech) and map doctor = AGENT.
- 2026 changes (no deprecations found) [33]:
  - Batch price cut to $0.006/min [32][48].
  - Customer-managed KMS keys for custom vocabularies (2026-09-25).
  - More PII-redaction languages.

**3.5 Rekognition Video.**
- `FaceOccluded`/`EyeDirection` are null for video. `Timestamp` "is not guaranteed to be accurate to the individual frame". The sampling rate is unpublished (**UNVERIFIED**) [35].
- Emotions are "not a determination of … internal emotional state" [35].
- Limits: ≤10 GB, ≤6 h, 20 concurrent jobs [36].
- Stored-video face detection is unaffected by the 2025–26 discontinuations [37].

**3.6 Recording infrastructure.**
- **Chime SDK capture** [38]:
  - Audio is 5-s MP4 chunks of the **mixed** meeting audio. Video is 5-s chunks **per attendee**, joined by a concatenation pipeline.
  - Per-speaker audio needs a media-stream pipeline (`IndividualAudio`) into Kinesis Video Streams.
  - Prices: attendee $0.0017/min, capture $0.0017/min per stream, concatenation $0.002/min [2].
- **Deprecations around Chime:**
  - Voice analytics is US-only and requires written consent [39].
  - The Chime app ended on 2026-02-20; the SDK is unaffected [40].
  - SIP Media Application closed to new customers on 2026-10-29 [40].
  - Carrier Voice Focus reached end of support on 2026-06-30 [41].
- **IVS real-time individual participant recording** writes each publisher's audio and video as HLS (fMP4) to S3, with EventBridge events [42]. Remux to MP4 for Rekognition or Nova. IVS prices not checked (**UNVERIFIED**).

**3.7 Hosting own models.**
- **SageMaker async inference** [44]: payload ≤1 GB, ≤60 min per request, scale-to-zero. Cold start is **UNVERIFIED**.
  - ml.g4dn.xlarge $0.736/h, ml.g6.xlarge $1.1267/h, ml.g5.xlarge $1.408/h, about 40 % above EC2 [2].
  - Serverless Inference has **no GPUs** [44].
- **EC2** [2]: g4dn.xlarge (T4) $0.526/h, g6.xlarge (L4) $0.8048/h, g5.xlarge (A10G) $1.006/h, g6e.xlarge (L40S) $1.861/h, g6f.large (⅛ L4) $0.202/h.
- **Lambda** [43]:
  - 30-min timeout, 10 GB memory; ARM price $0.0000133 per GB-s [2].
  - **GPU functions on Lambda Managed Instances** (G4dn/G5/G6/G6e/G6f) bill at EC2 prices with scale-to-zero, but need the G quota (0 here) [1].
- **Fargate**: no GPU [45]; $0.04048 per vCPU-h [2].
- **CPU path:** MediaPipe-class landmarking on Fargate or Lambda is cheap. Throughput at ≥10 fps is **UNVERIFIED** (sibling 01).

**3.8 Orchestration.**
- Pattern: S3 → EventBridge → **Step Functions Standard**, with a Parallel state for Transcribe, CV, Pegasus/Nova and prosody, then the judge.
- Price: $0.025 per 1K state transitions [2].
- Distributed Map (Standard workflows only) is for more than 40 parallel items, such as validation re-runs [46].
- Media2Cloud (Nov 2023) shows a frame-sampling Rekognition pattern but is dated [47].

**3.9 HealthScribe.** us-east-1 only, en-US, $0.10/min [2][34]. Its note and medical-term extraction could support the *content* dimension, but it does no communication scoring.

---

## 4. Cost sketch — one 15-min interview (us-east-1 list prices)

**Assumptions:**
- 900 s of 720p30 video; ~2,250 spoken words.
- The judge makes 5 per-dimension calls sharing a cached prefix of 40K tokens (transcript with utterance timestamps, evidence timeline, scenario, rubric). Each call adds 5K uncached input tokens and produces 12K output tokens, including thinking.
- Global profiles.

| Step | Unit price | Cost |
|---|---|---|
| Chime SDK meeting + capture + concatenation (~75 billable stream-min) | $0.0017–0.002/min | ≈ $0.15 |
| Transcribe batch, 15 min | $0.006/min | $0.09 |
| Call Analytics, 15 min (optional) | $0.03/min | $0.45 |
| Prosody features, Lambda ARM 4 GB × 120 s | $0.0000133/GB-s | $0.01 |
| Own CV, Fargate 4 vCPU × ~10 min (**UNVERIFIED** runtime) | $0.04048/vCPU-h | ≈ $0.04 |
| Pegasus 1.5, 1 segmentation call (900 s, ~6K output tokens) | $0.00049/s + $7.5/M | $0.49 |
| Nova 2 Lite visual pass (259K in, 8K out) | $0.30 / $2.50 per M | $0.10 |
| **Judge: Claude Opus 5.5** — cache write $0.20 + reads $0.03 + uncached input $0.10 + output 60K tokens $1.20 | | **$1.53** |
| Step Functions, Lambda glue, S3 | | ≈ $0.02 |
| **Total (base)** | | **≈ $2.88** |

**Variants:**
- Judge alternatives:

  | Judge setup | Judge cost | Pipeline total |
  |---|---|---|
  | Sonnet 5.5, one pass | $0.77 | ≈ $2.1 |
  | Sonnet 5.5 × 3 (self-consistency) | $2.31 | ≈ $3.7 |
  | Opus 5.5 × 3 | $4.59 | ≈ $5.9 (over budget) |

- Without Call Analytics (compute talk metrics from timestamps yourself): −$0.45.
- Adding Rekognition Video plus `DetectFaces` at 1 fps: +$2.40, total ≈ $5.3 (over budget).
- Lean pipeline (Transcribe + own CV + Nova 2 Lite + Sonnet 5.5): ≈ $1.2.
- Each extra Pegasus call: +$0.44, because video seconds are re-billed per call.
- EU geo profiles: about +10 % on model costs.

---

## 5. Risks, caveats, deprecations, open questions

- **Deprecations and EOL dates** [11][12][37][40][41]:
  - Nova Premier: EOL 2026-09-14.
  - Marengo 2.7: EOL 2026-11-30.
  - Pegasus 1.2: EOL 2027-03-22.
  - Llama 4, Voxtral, Gemma 3: EOL 2027-03-30.
  - Claude Sonnet 4.5: EOL 2027-04-08.
  - Claude Opus 4.5: Legacy from 2026-11-23.
  - Rekognition Streaming closed to new customers; People Pathing gone.
  - Chime app ended.
  - SageMaker Ground Truth, A2I and Clarify in maintenance (matters if you planned to use Ground Truth for expert labelling).
  - Models launched after 2026-09-07 may get only **45 days' Legacy notice** (e.g. Pegasus 1.5) [6][11].
- **Source conflicts:**
  1. Voxtral and Gemma: Legacy in the docs, ACTIVE in the API [1][11].
  2. Nova 2 Lite's >16 min sampling text contradicts its own token table, which shows 1 fps up to 45 min [3].
  3. Pegasus 1.5 launch dates: 2026-09-18 (API) vs 2026-10-08 (card) vs 2026-10-09 (What's New) [1][6][9].
  4. GPT-6.2 Sol: the rate card has Flex SKUs, the model card says Standard only [1][17].
  5. Voxtral in eu-central-1: the card says yes, the API says no [1][17].
- **Accuracy risks:**
  - Video LLMs at ≤1 fps miss brief non-verbal cues.
  - Pegasus's sampling rate and token budget for 15–20 min videos are unclear.
  - Rekognition gives no gaze in video, and its emotions are not validated affect measures.
  - Call Analytics sentiment is text-derived.
  - Validate every perception signal against human annotation (sibling 05).
- **Reproducibility:**
  - Thinking can't be disabled on Opus 5.5 or Fable.
  - Fable requires temperature 1.0.
  - Nova 2 Lite has no temperature control at high effort.
  - Plan repeated sampling and aggregation (sibling 06).
- **Data protection:**
  - The account's retention mode is `aws_review`.
  - Global profiles route derived prompts anywhere; Pegasus 1.5 in the EU means global routing.
  - Doctors' faces and voices are personal, possibly biometric, data.
  - Chime voice analytics requires written consent [21][39].
- **Open questions:**
  1. Which conferencing stack (Chime SDK, IVS, third-party WebRTC)? Is there a clean doctor-only audio track?
  2. US or EU residency?
  3. Consultation languages? Pegasus has full support only for English.
  4. Post-hoc scoring only, or near-real-time?
  5. Is a Marketplace payment method in place?
  6. Will a GPU quota increase be requested?

---

## 6. Recommendations for trainr (opinion)

1. **Use us-east-1**; it has every candidate model. If EU residency is mandatory, use eu-central-1 `eu.` profiles and drop Pegasus 1.5, or explicitly accept global routing.
2. **Record a doctor-only A/V track plus a two-channel audio mix** (doctor | AI patient). IVS individual participant recording is simplest; Chime needs an individual-audio media-stream pipeline. Keep the patient agent's turn log (text, TTS timings, scenario state) as exact ground truth.
3. **Perception: measurement first.**
   - Transcribe (with custom vocabulary) for word timings. Compute talk ratio, response latency, interruptions and speech rate yourself; Call Analytics is an optional cross-check.
   - Extract prosody features on Lambda.
   - Run your own face, gaze, head-pose and nod/smile models at ≥10 fps: start on Fargate CPU, then move to a SageMaker async GPU endpoint if needed.
   - Skip Rekognition for gaze.
4. **Video LLMs are secondary evidence.**
   - Call **Pegasus 1.5** in `time_based_metadata` mode with enum-typed segment definitions for the rubric's non-verbal events.
   - Accept a claim only if the CV or prosody timeline corroborates it.
   - Use Nova 2 Lite as a cheap visual-only second view.
5. **Judge: Claude Opus 5.5** (`global.`/`us.`/`eu.anthropic.claude-opus-5-5`).
   - One structured-output call per dimension, sharing a cached prefix.
   - The schema should use enum grades, require evidence IDs with `t_start`/`t_end`, and use nullable required fields rather than optional ones.
   - If single passes prove noisy, ensemble with Sonnet 5.5.
   - Use GPT-6.2 Sol as a cross-family check only after accepting its retention terms.
   - Use Haiku 5.5 to compress evidence, and Batch (Opus 5 / Sonnet 4.6) for validation re-runs.
6. **Governance:**
   - Set `data_retention_mode = none` in the processing Region, unless you choose Fable or OpenAI frontier models.
   - Write your own encrypted audit log of prompts and outputs.
   - Use least-privilege roles.
   - Pin model IDs, and poll `ListFoundationModels` for `LEGACY` status changes.
7. **Avoid as foundations:**
   - BDA as primary perception.
   - Rekognition "emotions".
   - Chime voice-tone sentiment.
   - Nova Premier and Nova 2 Pro/Omni.
   - Legacy models (Pegasus 1.2, Voxtral, Llama 4).

---

## 7. References (accessed 2026-11-28; "n.d." = page undated)

1. Live read-only AWS CLI 2.36.16 calls, account 109850456914 (us-east-1, eu-central-1; listings also in us-east-2, us-west-2, eu-west-1, eu-west-2): `sts`, `iam list-*`, `bedrock list-foundation-models / list-inference-profiles / get-foundation-model(-availability) / list-foundation-model-agreement-offers / get-use-case-for-model-access / get-account-data-retention / get-model-invocation-logging-configuration`, `service-quotas`. Run 2026-11-28.
2. AWS Price List API (`aws pricing get-products`, us-east-1): AmazonBedrock, AmazonBedrockFoundationModels, transcribe, AmazonRekognition, AmazonEC2, AmazonSageMaker, AmazonECS, AWSLambda, AmazonStates, AmazonChimeServices. 2026-11-28.
3. Nova 2 User Guide — Multimodal understanding. https://docs.aws.amazon.com/nova/latest/nova2-userguide/using-multimodal-models.html (n.d.)
4. Bedrock model card — Nova 2 Lite. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html (n.d.)
5. Nova v1 — Video understanding; Nova Pro card. https://docs.aws.amazon.com/nova/latest/userguide/modalities-video.html ; https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-pro.html (n.d.)
6. Bedrock model card — Pegasus v1.5. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-twelvelabs-pegasus-v1-5.html (n.d.; launch 2026-10-08)
7. Bedrock — TwelveLabs Pegasus 1.5 parameters. https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-pegasus-1-5.html (n.d.)
8. TwelveLabs — Pegasus 1.5; Migrate from Pegasus 1.2 to 1.5. https://docs.twelvelabs.io/v1.3/docs/concepts/models/pegasus/pegasus-1-5 ; https://docs.twelvelabs.io/docs/get-started/migration-guides/pegasus-1-2-to-1-5 (n.d.)
9. AWS ML Blog — "Pegasus 1.5 from TwelveLabs is now available in Amazon Bedrock" (2026-10-19); What's New (2026-10-09). https://aws.amazon.com/blogs/machine-learning/pegasus-1-5-from-twelvelabs-is-now-available-in-amazon-bedrock/ ; https://aws.amazon.com/about-aws/whats-new/2026/10/twelve-labs-pegasus-1-5-aws/
10. Bedrock — TwelveLabs Pegasus 1.2 parameters. https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-pegasus.html (n.d.)
11. Bedrock — Model lifecycle (Legacy); Model lifecycle. https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle-legacy.html ; https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle.html (n.d.)
12. Bedrock model card — Nova Premier (zh_cn edition; English card withdrawn). https://docs.aws.amazon.com/zh_cn/bedrock/latest/userguide/model-card-amazon-nova-premier.html (n.d.)
13. What's New — Nova 2 foundation models; Nova 2 Omni in Preview (both 2025-12-02). https://aws.amazon.com/about-aws/whats-new/2025/12/nova-2-foundation-models-amazon-bedrock/ ; https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-nova-2-omni-preview/
14. AWS ML Blog — "Migrate from Amazon Nova 1 to Amazon Nova 2 on Amazon Bedrock" (2026-03-18). https://aws.amazon.com/blogs/machine-learning/migrate-from-amazon-nova-1-to-amazon-nova-2-on-amazon-bedrock/
15. Amazon Bedrock pricing. https://aws.amazon.com/bedrock/pricing/ (n.d.)
16. Bedrock model cards — Claude Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable 5.2, Opus 5, Opus 4.8, Sonnet 4.6. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5-5.html (+ siblings) (n.d.)
17. Bedrock model cards — GPT-6.2 Sol, gpt-oss-120b, DeepSeek V3.2, Qwen3 VL 235B, Voxtral Small 24B. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-openai-gpt-6-2-sol.html (+ siblings) (n.d.)
18. Bedrock — Structured outputs. https://docs.aws.amazon.com/bedrock/latest/userguide/structured-output.html (n.d.)
19. Bedrock — Supported Regions and models for batch inference. https://docs.aws.amazon.com/bedrock/latest/userguide/batch-inference-supported.html (n.d.)
20. Bedrock — LLM-as-a-judge evaluation. https://docs.aws.amazon.com/bedrock/latest/userguide/evaluation-judge.html (n.d.)
21. Bedrock — Data retention; Abuse detection. https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html ; https://docs.aws.amazon.com/bedrock/latest/userguide/abuse-detection.html (n.d.)
22. Bedrock — Request access to models. https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html (n.d.)
23. BDA — Video standard output; Video blueprints. https://docs.aws.amazon.com/bedrock/latest/userguide/bda-ouput-video.html ; https://docs.aws.amazon.com/bedrock/latest/userguide/creating-blueprint-video.html (n.d.)
24. AWS General Reference — Bedrock endpoints and quotas (BDA). https://docs.aws.amazon.com/general/latest/gr/bedrock.html (n.d.)
25. AgentCore — Create evaluator. https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/create-evaluator.html (n.d.)
26. Bedrock — Custom Model Import architectures. https://docs.aws.amazon.com/bedrock/latest/userguide/model-customization-import-model.html (n.d.)
27. Bedrock — API restrictions. https://docs.aws.amazon.com/bedrock/latest/userguide/inference-api-restrictions.html (n.d.)
28. Transcribe — How it works (output items); Diarization. https://docs.aws.amazon.com/transcribe/latest/dg/how-input.html ; https://docs.aws.amazon.com/transcribe/latest/dg/diarization.html (n.d.)
29. Transcribe — Post-call analytics. https://docs.aws.amazon.com/transcribe/latest/dg/call-analytics-batch.html (n.d.)
30. Transcribe — Call Analytics (two-channel, Regions). https://docs.aws.amazon.com/transcribe/latest/dg/call-analytics.html (n.d.)
31. AWS General Reference — Transcribe endpoints and quotas. https://docs.aws.amazon.com/general/latest/gr/transcribe.html (n.d.)
32. Amazon Transcribe pricing. https://aws.amazon.com/transcribe/pricing/ (n.d.)
33. Transcribe — Document history (latest 2026-11-10). https://docs.aws.amazon.com/transcribe/latest/dg/doc-history.html
34. AWS HealthScribe. https://docs.aws.amazon.com/transcribe/latest/dg/health-scribe.html (n.d.)
35. Rekognition API — GetFaceDetection; FaceDetail; FaceDetection. https://docs.aws.amazon.com/rekognition/latest/APIReference/API_GetFaceDetection.html ; …/API_FaceDetail.html ; …/API_FaceDetection.html (n.d.)
36. Rekognition — Guidelines and quotas. https://docs.aws.amazon.com/rekognition/latest/dg/limits.html (n.d.)
37. Rekognition — Feature availability changes (2026-03-31/04-30); People Pathing EOS notice. https://docs.aws.amazon.com/rekognition/latest/dg/rekognition-availability-changes.html ; https://docs.aws.amazon.com/rekognition/latest/dg/how-it-works-types.html
38. Chime SDK — Audio/video capture folders; MediaStreamSink API. https://docs.aws.amazon.com/chime-sdk/latest/dg/configure-audio.html ; https://docs.aws.amazon.com/chime-sdk/latest/dg/configure-video.html ; https://docs.aws.amazon.com/chime-sdk/latest/APIReference/API_media-pipelines-chime_MediaStreamSink.html (n.d.)
39. Chime SDK — Voice analytics (dev & admin guides). https://docs.aws.amazon.com/chime-sdk/latest/dg/voice-analytics.html ; https://docs.aws.amazon.com/chime-sdk/latest/ag/enable-voice-analytics.html (n.d.)
40. Chime SDK product page (SIP Media App notice); Chime Admin Guide history (app EOS 2026-02-20, posted 2025-02-19). https://aws.amazon.com/chime/chime-sdk/ ; https://docs.aws.amazon.com/chime/latest/ag/doc-history.html
41. What's New — AWS Service Availability Updates (2026-06-30). https://aws.amazon.com/about-aws/whats-new/2026/06/aws-service-availability/
42. IVS — Individual participant recording. https://docs.aws.amazon.com/ivs/latest/RealTimeUserGuide/rt-individual-participant-recording.html (n.d.)
43. Lambda — GPU functions on Lambda Managed Instances; Lambda quotas. https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances-gpu.html ; https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html (n.d.)
44. SageMaker AI — Serverless Inference; Asynchronous inference. https://docs.aws.amazon.com/sagemaker/latest/dg/serverless-endpoints.html ; https://docs.aws.amazon.com/sagemaker/latest/dg/async-inference.html (n.d.)
45. AWS Batch — When to use Fargate. https://docs.aws.amazon.com/batch/latest/userguide/when-to-use-fargate.html (n.d.)
46. Step Functions — Distributed Map. https://docs.aws.amazon.com/step-functions/latest/dg/state-map-distributed.html (n.d.)
47. Media2Cloud on AWS (last update Nov 2023). https://docs.aws.amazon.com/solutions/latest/media2cloud-on-aws/solution-overview.html
48. *Secondary:* CostPulse — Transcribe price list 2026-09-11 (cuts effective Jun 2026). https://costpulse.io/aws-price-changes/amazon-transcribe/20260911124646/
49. *Secondary, UNVERIFIED:* LiteLLM — Nova 2 Pro Preview (`amazon.nova-2-pro-preview-20251202-v1:0`). https://models.litellm.ai/models/nova-2-pro-preview
