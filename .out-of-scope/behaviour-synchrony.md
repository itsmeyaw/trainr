# Synchrony and mimicry scores

trainr does not score how closely the student and the patient mirror each other's posture, movements, facial expressions or vocal pitch.

## Why this is out of scope

- **The patient cannot take part.** The patient is AI-simulated and does not mirror the student's movements or voice, so a synchrony score would mostly measure the patient's software, not the student.
- **The evidence is inconsistent.** Meta-analyses of therapist–client synchrony disagree (r 0.19 against 0.03, and −0.20 for vocal pitch). In two small studies, mirrored facial affect and frequent therapist smiling went with worse outcomes (`docs/research/10`).
- **trainr scores the student's own behaviour around the patient's speech instead:** nods during longer patient accounts, gaze toward the patient during disclosures, and no smile while the patient describes distress.

## Prior requests

- None filed. Considered during design (`docs/research/10`, TL;DR 6) and not adopted in rubric v0.5.
