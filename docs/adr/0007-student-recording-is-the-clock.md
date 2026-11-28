# The student's own recording is the clock of record

All times in a session are seconds from the start of the student's recording. The student's browser makes this recording locally, on one clock: the camera plus stereo audio, with the microphone on the left and the patient as heard on the right. The patient's log is mapped onto that clock by snapping each utterance to its onset in the right channel.

Server-side timestamps (LiveKit egress, or the clock of the machine that plays the patient) leave out network delivery. In the kit's self-test they were 120–200 ms off what the student heard, and listeners blame delay on the other speaker. Measuring interruptions, reply pauses and silence after a disclosure on any other clock would therefore score the network, not the student (`docs/research/03`, `docs/research/09`, `docs/results.md`).

## Considered options

- **LiveKit egress as the recording of record:** one API call and nothing to upload, but it gives server time, limits video to what crossed the network, and re-encodes and time-stretches the audio.

## Consequences

- Whatever plays the patient only has to log each utterance (text, start, end, whether it was cut off, its cue); `trainr ingest` aligns the log.
- Capture rules are part of the contract:
  - wired headphones;
  - browser echo cancellation, noise suppression and auto-gain off, because they distort voice measures;
  - OS or GPU "eye contact" effects off.

  The manifest records the browser's audio settings, and the report flags a session recorded with them on.
