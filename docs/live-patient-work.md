# Live patient: work in progress

Owner: Sungho-Park-DE, on branch `feat/live-patient` (started 2026-11-28). Ask before starting any of the items below, so that two people do not build the same thing.

This branch follows the stages in `docs/live-patient-direction.md` on the `docs/live-patient-direction` branch (2.9). It is cut from `ground-truth` with `main` merged in, as decided there (2.12 i).

## Claimed

| Stage | Work | Status |
|---|---|---|
| 1a | Text patient engine: reads a `ground-truth` case file, moves trust, reveals only facts whose reveal condition is met, logs fact ids. Tested against the three case 001 transcripts | In progress |
| 1b | Voice loop on the kit's playback loop: streaming speech recognition → engine → sentence-by-sentence TTS. Patient log keeps its format and adds fact ids | Next |
| 2 | Turn-taking controller (the five behaviours) | Planned |
| 3 | Findings-to-voice table | In progress, in parallel, on `feat/voice-table` |
| Case content | On `feat/case-content`, cut from `ground-truth`: the list of shown findings, new AMDP items, the manic-episode rule (2.12, first changes), then the two personalities as a second case file (2.12 b) | In progress, in parallel |
| Avatar | On `feat/avatar`: no lip-sync, up to four slow signals in the Patient tile (2.5) | In progress, in parallel |

All of the above are taken. Talk to the owner before working on any of them.

Which files each track edits, and which it leaves alone: "Working in several sessions at once" in `docs/live-patient-handoff.md` on the `docs/live-patient-direction` branch. This branch owns the engine, `kit/patient.py` and `kit/server.py`. The tracks are merged into this branch.

## Open

- Services for the live path: AWS (Bedrock, Transcribe, Polly) or OpenAI. The engine sits behind a small adapter, so either works.
