# Detectors measure behaviour; no model watches the video

Dedicated detectors measure voice and non-verbal behaviour:

- MediaPipe face landmarks on every frame;
- Praat;
- a voice-activity detector;
- timings from the patient log.

Their output reaches the judge as numbered, timestamped events. The judge reads only text (utterances, events and the case file), and no multimodal model watches the recording.

Video-capable models were the obvious shortcut, but they are weak at fine non-verbal behaviour:

- zero-shot facial action-unit F1 of 0.37–0.53, against about 0.65 for trained detectors;
- 94 of 111 vision-language models at chance on gaze targets;
- coarse timestamps;
- Amazon Nova 2 Lite samples at most one frame per second and ignores the audio.

In the one clinical test, Gemini's scores for non-verbal interview items had a Krippendorff's α of −0.47 against experts (`docs/research/01`, `docs/research/06`, `docs/research/08` C6).

## Considered options

- **A multimodal model scoring the video** (Gemini, Amazon Nova 2 Lite, TwelveLabs Pegasus): rejected for the reasons above. At most a later second opinion on short clips, never the source of a timestamp or a score.
- **Amazon Rekognition Video:** its stored-video face analysis gives no gaze direction and mostly emotion labels (ADR-0002).

## Consequences

- Every non-verbal finding points to an event a person can replay and check.
- Each detector needs its own validation on real student webcams. So far only stock footage and synthetic edits have been tested (`docs/results.md`).
