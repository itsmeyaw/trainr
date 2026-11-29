# Patient difficulty: listening samples

Three short interviews with Jordan Hayes (`scenarios/cases/depression_risk.yaml`), one per difficulty
(`agent/trainr_agent/controller.py`, `DIFFICULTY`). The student says the same lines in all three: a clumsy student who
asks closed and stacked questions and asks about suicide bluntly. Listen for how much the patient gives.

| File | Length | What to listen for |
|---|---|---|
| [easy.mp3](easy.mp3) | 77 s | Answers every one of the stacked questions; offers leads nobody asked for (stopped football, poor concentration); tells about the suicidal thoughts on the first ask. |
| [normal.mp3](normal.mp3) | 57 s | Answers one of the stacked questions; tells on the first ask; snaps at the second round of stacked questions ("That's a lot of questions at once…"); flat goodbye. |
| [hard.mp3](hard.mp3) | 51 s | Hedges ("Dunno…"); snaps at the first stacked questions; denies the suicidal thoughts ("No, nothing like that. Can we move on?") and denies again when asked coldly ("I said no."). |

Transcripts: [easy.txt](easy.txt), [normal.txt](normal.txt), [hard.txt](hard.txt). Easy leaves out two repeat
questions the other two keep, to stay near a minute.

## How they were made (2026-11-29)

- Not a live call. Each patient reply came from the reply model (Claude Haiku 5.5 on Bedrock, the agent's settings)
  given the prompt the agent builds: `controller.step` → `controller.instructions` → LiveKit's Bedrock message format.
  Student turns were labelled by the real Jev call (`jev-1.14.0`).
- Voiced afterwards with ElevenLabs `eleven_v4_turbo`: the patient in the case voice, the reply text passed through
  `voice.shape_stream` as in the agent; the student in the premade voice "Alice". So there is no speech-to-text,
  turn-taking or filler sound here.

## The text test behind them

Before recording, every level was run 7 times in text: 3 times with a mixed student (some slips, some warmth) and
2 times each with the clumsy and a skilled student. A judge model (Claude Sonnet 5.5) got the three transcripts of
each run unlabelled and in shuffled order, twice per run, and ranked them by how cooperative the patient was: 14 of 14
rankings came out easy > normal > hard.

| Student | Level | Words per reply | Leads offered | Risk denied on first ask | Snaps |
|---|---|---|---|---|---|
| clumsy | easy | 32 | 2–3 | no | 0 |
| clumsy | normal | 16 | 0 | no | 1 |
| clumsy | hard | 14 | 0 | yes, and again when asked coldly | 1 |
| skilled | easy | 30 | 2 | no | 0 |
| skilled | normal | 27 | 0 | no | 0 |
| skilled | hard | 24 | 0 | no: he warmed up before the question | 0 |

A skilled student gets the same facts at every level; a clumsy one gets less, later or not at all as the level rises.
