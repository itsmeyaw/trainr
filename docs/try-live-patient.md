# Trying the live patient

Branch `demo/live-patient` puts the four live-patient tracks together so they can be tried in one checkout. It is `feat/live-patient` with `feat/case-content`, `feat/voice-table` and `feat/avatar` merged in (2026-11-28). From 2026-11-28 this is the working branch for the live patient: the engine work is committed here, the three tracks keep their branches and are merged in, and the whole branch goes to `main` when it is done.

| Track | Branch | What it adds |
|---|---|---|
| Engine and voice loop | `feat/live-patient` | `src/trainr/engine.py` (what the Patient reveals, trust), `src/trainr/voice_io.py` (ElevenLabs speech), `kit/patient.py --case` (live patient), `kit/live_check.py` |
| Case content | `feat/case-content` | Shown findings, new AMDP items, the mania rule, cases 002 and 003 |
| Voice table | `feat/voice-table` | `src/trainr/speech_form.py`: how mental-status findings sound |
| Avatar | `feat/avatar` | Drawn Patient figure in the kit's Patient tile |

## Setup

- `uv sync --all-groups`, and `brew install livekit` for `livekit-server`.
- `.env` with `ELEVENLABS_API_KEY`. All voice (Patient TTS and the Student's speech recognition) is ElevenLabs, on its newest models: `eleven_v4_turbo` for TTS and `scribe_v3` for recognition (`ELEVENLABS_TTS_MODEL`, `ELEVENLABS_STT_MODEL` override them).
- AWS credentials for Bedrock in `us-east-1` (Claude Sonnet 5.5), as for the judge.

## Tests

```bash
uv run pytest
```

166 passed, 7 skipped on 2026-11-28. The skipped ones call Bedrock or ElevenLabs and run with `TRAINR_LIVE_TESTS=1`; the voice-table live test writes WAVs to `out/voice-table/` for listening.

## A spoken session without a microphone

```bash
uv run --group kit --env-file .env python kit/live_check.py --turns 6
```

It starts `livekit-server --dev` and the live patient for case 001, joins as a Student who speaks the first lines of `tests/transcripts/case_001_good.json`, and prints each reply with the facts it released and the gap from the end of the question to the first Patient audio. On 2026-11-28 the median gap was about 4.0 s (max 5.3 s): 0.9 s silence to end the turn, 0.4 s speech recognition, about 1.35 s for the engine's understand step, 0.8 s TTS with `eleven_v4_turbo` (flash v2.5 took 0.35 s and gave a 3.4 s median). The log is in `data/live-check/patient_log.raw.json`.

## Talking to the patient yourself

In three terminals:

```bash
livekit-server --dev
```

```bash
uv run --group kit python kit/server.py
```

```bash
uv run --group kit --env-file .env python kit/patient.py --room demo --case scenarios/ground_truth/case_001.json --out data/raw/demo
```

Then open http://localhost:8765/?session=demo in Chrome, allow the microphone and press Start. The patient answers after you have been quiet for 0.9 s (`--silence`). `--writer model` lets a model reword the replies instead of speaking the case's own wording (about 1.5 s slower).

## Known gaps

- Replies take about 4 s; how to cut that is not decided yet.
- Whole-turn speech recognition and whole-reply TTS; streaming and the turn-taking controller (stage 2) come later.
- The understand step sometimes picks a neighbouring fact (a question about guilt released `fact_self_esteem_ok`).
