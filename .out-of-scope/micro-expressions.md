# Micro-expressions

trainr does not detect or score micro-expressions: involuntary facial movements that last less than about half a second. It scores readily visible behaviour instead, such as smiles, a lowered brow, nods, head shakes, gaze, leaning and staying in frame.

## Why this is out of scope

- **They cannot be measured from a video call.** Even on lab footage filmed at 30–200 frames per second, the best published system finds micro-expressions with an F1 of at most 0.12 (MEGC 2025; `docs/research/01` §2.2, `docs/research/08` C12). trainr sees compressed webcam video at about 30 frames per second.
- **There is nothing to validate against.** People barely notice micro-expressions in conversation, so raters cannot label them reliably, and trainr's acceptance bar is agreement with human raters.
- **Their meaning is contested.** Reading them as hidden feelings would be emotion recognition, which trainr does not do (`.out-of-scope/emotion-recognition.md`, `docs/adr/0002-behaviour-never-emotion.md`).

## Prior requests

- Project brief, 2026-11-28: "score doctor mini expression during the interview process, such as tone, language, respond content toward patient answer, facial expression". Read as visible and audible behaviour; literal micro-expressions were excluded in design round 1.
