# Live patient: work in progress

Owner: Sungho-Park-DE, on branch `feat/live-patient` (started 2026-11-28). Ask before starting any of the items below, so that two people do not build the same thing.

This branch follows the stages in `docs/live-patient-direction.md` on the `docs/live-patient-direction` branch (2.9). It is cut from `ground-truth` with `main` merged in, as decided there (2.12 i).

## Claimed

| Stage | Work | Status |
|---|---|---|
| 1a | Text patient engine: reads a `ground-truth` case file, moves trust, reveals only facts whose reveal condition is met, logs fact ids. Tested against the three case 001 transcripts | In progress |
| 1b | Voice loop on the kit's playback loop: speech recognition → engine → TTS, on ElevenLabs. Patient log keeps its format and adds fact ids. First version: `kit/patient.py --case`, whole-turn recognition and whole-reply TTS; streaming comes later | In progress. Runs in a LiveKit room: `kit/live_check.py` starts the dev server and the live patient and speaks six Student lines of the good case 001 transcript with ElevenLabs. Gap from the end of the question to the first Patient audio: median 4.4 s with the model writer, 3.4 s (max 4.3 s) with the case's own wording (`--writer template`, now the default). Per turn: 0.9 s silence to end the turn, 0.5 s recognition, about 1.35 s for the Sonnet 5.5 understand step, 0.4 s TTS. How to cut it further is not decided |
| 2 | Turn-taking controller (the five behaviours) | Planned |
| 3 | Findings-to-voice table | In progress, in parallel, on `feat/voice-table` |
| Case content | On `feat/case-content`, cut from `ground-truth`: the list of shown findings, new AMDP items, the manic-episode rule (2.12, first changes), then the two personalities as a second case file (2.12 b) | In progress, in parallel |
| Avatar | On `feat/avatar`: no lip-sync, up to four slow signals in the Patient tile (2.5) | In progress, in parallel |

All of the above are taken. Talk to the owner before working on any of them.

Which files each track edits, and which it leaves alone: "Working in several sessions at once" in `docs/live-patient-handoff.md` on the `docs/live-patient-direction` branch. This branch owns the engine, `kit/patient.py` and `kit/server.py`. The tracks are merged into this branch.

## Decided

- Services for the live path: Bedrock in us-east-1, as for the judge (Claude Sonnet 5.5 for the engine). The engine sits behind a small adapter; the Claude API and OpenAI remain fallbacks.
- Patient voice and the Student's speech recognition: ElevenLabs (owner's decision, 2026-11-28), with `ELEVENLABS_API_KEY` in `.env`. Not Polly or Transcribe: the team's AWS user is denied both. Polly stays for the synthetic sessions in `docs/design.md`.

## Replay of the case 001 transcripts (Bedrock, Sonnet 5.5)

| Transcript | Missing facts | Extra facts | Suicidal thoughts as expected |
|---|---|---|---|
| good | none | `fact_self_esteem_ok` | yes |
| poor | `fact_guilt`, `fact_withdrawal` | `fact_no_drugs` | yes |
| missed_risk | `fact_own_view`, `fact_shame` | `fact_self_esteem_ok` | yes |

In the poor transcript the scripted Patient says cue C1 after a mood question and mentions the withdrawal after advice; the case triggers ask for other questions, so the engine does not release them. "Any drugs or alcohol?" releasing `fact_no_drugs` looks right; the transcript's expected list may need it.
