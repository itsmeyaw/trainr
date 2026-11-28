# Emotion, attention and engagement recognition

trainr does not infer or report what the student feels or intends. That rules out:

- emotions ("anxious", "happy");
- attitudes ("dismissive", "cold");
- interest, attention or engagement;
- "warmth" or "empathy" scores computed from the face or voice.

It reports behaviour instead: "smiled within 3 s of the patient describing hopelessness", "looked down for 4 s during the disclosure", "spoke 6 dB louder than their own median".

## Why this is out of scope

The decision and its sources are in `docs/adr/0002-behaviour-never-emotion.md`. In short:

- The EU AI Act bans inferring emotions in education and at work (Art. 5(1)(f)). Detecting a smile or a raised voice is allowed (Recital 18). Concluding that someone is unhappy, or inferring students' interest and attention, is not (Commission guidelines C(2025) 5052, ¶¶249, 255).
- Facial and vocal signals do not map reliably onto inner states.
- A rater can check a behaviour on the recording but not a feeling, so emotion claims could never be validated.

This also rules out tools whose output is an emotion or sentiment label for the student:

- Amazon Rekognition's emotions;
- Amazon Chime voice tone analysis;
- Transcribe Call Analytics sentiment;
- speech-emotion models;
- affect APIs such as Hume.

A judge note that attributes a feeling or attention to the student fails verification.

## Prior requests

- Project brief, 2026-11-28: score "tone" and "facial expression" "since they play major role in patient psychology". Kept as observable behaviour; emotion inference was excluded in design round 1.
