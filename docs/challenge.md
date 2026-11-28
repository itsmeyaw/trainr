# The challenge: Avelios "VIP – Virtual Interview Patient"

HackaTUM, November 2026. Summarised on 2026-11-28 from Avelios's 8-slide pitch deck (`Avelios_Pitch_HackaTUM.pdf`, not in the repo). This note keeps only what matters for trainr; company background and partner logos are left out.

Avelios builds hospital software ("the AI-native OS for intelligent patient care") in Munich: 300+ employees, over half of them developers and doctors.

## Problem

Medical students must practise history-taking and breaking bad news with human simulated-patient actors. Actors are paid by the hour and hard to schedule, so each student gets a handful of slots, and because each one counts, students arrive nervous. What is missing is practice on demand: as often as you want, at 11 pm, with no one watching.

## What they want built

A virtual patient that students talk to by live voice, with:

1. **A medical background story**: symptoms, past illnesses, medication and a life story.
2. **A distinct personality**: anxious, chatty, or someone who downplays everything.
3. **A conversation that flows**: it feels like talking to a person, not filling in a form.

The realism they expect:

- **Facts come out only when asked.** Real patients rarely say everything up front; follow-up questions uncover the rest.
- **Lay language.** "My chest feels tight", not textbook terms.

Their example (marked "example data" on the slide):

| Student asks | Patient says | What's really going on |
|---|---|---|
| What brings you in today? | "Just a bit tired lately." | Chest tightness on the stairs since Tuesday |
| Any medication? | "Nothing special." | Blood-pressure tablets, often forgotten |
| Do you smoke? | "Now and then." | 20 a day for 30 years |

## Five directions: pick one and go deep

| # | Direction | What it means |
|---|---|---|
| 01 | Voice-first realism | Speech in and out, low latency, handles interruptions and pauses |
| 02 | Patient engine | Turns a scenario into a consistent persona that only reveals facts when asked the right questions |
| 03 | Feedback coach | After the talk, shows what the student covered, missed, and how they communicated |
| 04 | Embodiment | An avatar, facial expressions, emotion in the voice |
| 05 | Case creator | A tool for teachers to build new patients quickly, "home of the Patient Constructor" |

Their advice: "a focused, polished solution beats a broad, shaky one."

## How they judge

"We judge on how real the conversation feels."

| Criterion | What they look for |
|---|---|
| Naturalness | Fast responses, and the patient stays in character |
| Medical consistency | No invented or contradictory facts |
| Personality | Two patients with the same disease feel different |
| A live demo that works | Someone talking to your patient, live |

## Logistics

- Avelios's medically-informed technical team mentors on site and answers questions all weekend.
- The deck gives no dataset, API, required stack or expert ratings. The dialogues on the slides are illustrations. What that means for validation: [ground-truth-roadmap.md](ground-truth-roadmap.md).

## What this means for trainr

- **trainr is direction 03, the feedback coach.** "What the student covered and missed" maps to check statuses and expected actions; "how they communicated" maps to timestamped behaviour events.
- **All four judging criteria are about the patient, not the feedback.** Our patient ([kit/patient.py](../kit/patient.py)) speaks a script's lines in order and cannot hold a free conversation, so a judge who goes off-script breaks the live demo. A live demo needs a generative patient agent. `trainr ingest` already accepts any agent that logs its utterances (README → "Record sessions with LiveKit").
- **Our case files already hold what a patient engine needs.** `patient_persona`, `hidden_concerns` (e.g. "will only say more if asked directly") and `cues` in [scenarios/cases/](../scenarios/cases/) match direction 02's "reveals facts only when asked".
- **Domain mismatch.** The deck's examples are general medicine (chest tightness, history-taking, breaking bad news). trainr's cases are psychiatric interviews, in English only.
- **The report is not live.** Scoring runs after the recording and takes a few minutes on a laptop. Plan the demo around that wait, or keep a pre-scored session ready.

## Questions for the mentors

- Is a feedback coach judged on the same four criteria, or weighed differently?
- What is the "Patient Constructor"? Is there an existing Avelios case format we should read or write?
- Which language do students practise in: English, German, or both?
- Can they share real cases, or rate a few of our sessions? (Tiers 1–2 of [ground-truth-roadmap.md](ground-truth-roadmap.md).)
