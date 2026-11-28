# Gaze is scored as calibrated regions, not camera eye contact

The student's gaze in each video frame is classified into a region: the patient tile, the camera, the student's notes, or away (down, side, up). A short calibration at the start of every session (camera → patient → notes) makes this possible, and looking at either the patient tile or the camera counts as looking toward the patient.

In a video call, the patient's face on screen sits roughly 8–16° below the lens (a geometric estimate). That is beyond the ~5° at which viewers still perceive eye contact, so a "looks into the camera" criterion would penalise students for watching the patient. Uncalibrated gaze models, off by 4–13°, also cannot tell the tile from notes beside it (`docs/research/01`, `docs/research/08` C14).

## Considered options

- **Score looking into the camera as eye contact:** viewers prefer it (88–90% in experiments, `docs/research/03`), but it means not seeing the patient, and without calibration it cannot be told apart from looking at the tile.

## Consequences

- A session without calibration gets only coarse regions (screen, down, side, up) and a "gaze uncalibrated" flag.
- Cases can set their own gaze band. The persecutory-beliefs case expects less sustained gaze, because it can feel intrusive to a suspicious patient (`docs/research/10`, P12).
- For each student, the classifier weighs head and eye features by how well they separated that student's calibration targets. A fixed nearest-centroid rule mislabelled 20–35% of facing-camera frames as notes in one session (`docs/results.md`).
