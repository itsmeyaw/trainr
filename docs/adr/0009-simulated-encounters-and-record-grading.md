# Simulated encounters with a live patient, and a graded record

The project brief asks for an interactive AI patient anchored to a structured case, a workspace where the student interviews the patient and writes a record, and a two-stage grader with a safety cap. trainr's scorer (ADR-0004 to ADR-0008) becomes the extension that grades the interview itself: what the student said, their voice and their visible behaviour. The web app (`web/`, `server/`, `agent/`, `compose.yaml`) runs the whole encounter:

1. **A realistic video consultation over LiveKit Cloud.** A LiveKit agent plays the patient: ElevenLabs realtime speech-to-text, LiveKit's end-of-turn model, a controller, Claude Haiku 5.5 on Bedrock and ElevenLabs v4 Turbo speech (expressive tags such as `[sighs]`). The student sees the patient's portrait while they talk; a Simli lip-synced avatar plugs in when the case names a fitting face. Simli's stock faces were tried and dropped: they smile in a bright office, which contradicts this patient's appearance and affect and would mislead the mental state examination. The microphone stays open, with no push-to-talk; short backchannels do not interrupt the patient.
2. **The case is a knowledge graph.** The case file lists facts with ids, the topics that make each one relevant, and locks: a locked fact, such as the passive suicidal thoughts, stays out of the patient's prompt until the student asks directly, so it cannot leak. Hard facts open and close the prompt, with the persona in the middle.
3. **A controller decides what the patient may say.** The OpenAI Decisions API labels each student turn with typed yes/no questions (asks about sleep, asks directly about suicide, acknowledges feelings, open question). Code updates the state — what was asked, what is unlocked, how open the patient is, which cue is due — and writes the guidance for that one reply. The patient opens up when listened to and goes quiet when talked over or asked several questions at once.
4. **The student's own recording is still the clock.** The browser records the camera and stereo audio as the kit did (ADR-0007) and the agent logs each patient utterance, so `trainr ingest` and `trainr score` grade the interview unchanged. Word timings come from ElevenLabs Scribe (`TRAINR_ASR=elevenlabs`); Amazon Transcribe stays the default for reproducing `docs/results.md`.
5. **The record is graded in two stages.** After the interview the student writes a UK psychiatric assessment (history, mental state examination, risk grid, ICD-10 checklist, formulation, diagnosis, plan). Stage 1: Claude finds each expected fact in the note with an exact quote that code verifies, and code checks the ICD-10 criteria and severity, the risk assessment and what was never asked. Stage 2: R-IDEA and PDQI-9 split into yes/no checks, three runs, median, levels by fixed rules (ADR-0005). A record that does not mention the case's red flag is capped at D.

## Considered options

- **ElevenLabs' agent platform instead of LiveKit:** less infrastructure and managed turn-taking, but its browser kit forces echo cancellation, noise suppression and auto-gain on, which distort the voice measures; it gives the page no patient audio to record; the controller would need a public address; and it costs about four times the credits.
- **Text chat or push-to-talk:** more reliable speech recognition, as the brief notes, but rejected for realism and because typed turns cannot be graded for voice or behaviour.
- **The Decisions API as the record or interview judge:** it returns no evidence and its probabilities are poorly calibrated (`docs/research/07`). It is used only in the live controller, where its speed matters.
- **A holistic 1–5 rating of the record by the model:** rejected for the same reasons as ADR-0005.

## Consequences

- Data now leaves AWS: student audio goes to LiveKit Cloud and ElevenLabs (live and grading speech-to-text), the text of each student turn to OpenAI, and, with an avatar, the patient's speech to Simli. Privacy stays deferred (ADR-0003) and must be reopened before real students use it.
- Reports still go only to the student (ADR-0001). There is no login: a session's unguessable link is its access.
- Measured with a scripted voice client over LiveKit Cloud (7 turns): median 2.1 s from the end of the student's speech to the patient's first audio at the agent; as heard by the student, 2.6 s with the portrait and 2.8 s through a Simli avatar.
- LiveKit Cloud's free tier allows about 165 fifteen-minute interviews a month (two participants each; about 110 with an avatar).
