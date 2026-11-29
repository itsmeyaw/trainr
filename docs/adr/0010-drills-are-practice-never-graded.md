# Drills: retry one moment, as practice that is never graded

A Report shows the student which moment went wrong, most often the risk cue followed by no direct question about suicide. Doing it better meant a whole new 15-minute Interview. A **Drill** sends the student back to one **Moment** of a graded Interview: the patient says the same line again in the same state, and the student has two minutes to answer it differently (`server/trainr_server/drills.py`, `web/src/components/drill-room.tsx`).

1. **The same state comes from a replay, not a snapshot.** The agent posts every turn with the labels it acted on, and the controller is pure, so running `controller.step` over the stored turns gives back the state at every turn (`server/trainr_server/replay.py`). It matched the agent's final state and every reply's cue and facts on all stored Interviews. A Drill is offered only when the replay matches; the agent starts from that state, the history before the line, and says the line again in full, without interruption, before the student speaks.
2. **A Drill is its own Session, child of the Interview's.** It has its own turns and room, its status goes `created → interview → done` without a note, so the worker never grades it and the Interview's turns, state and grades are never written.
3. **Only after the note is submitted.** A Drill shows the facts the patient keeps back until asked directly; before the note they would raise the Record grade.
4. **Feedback in two layers, no level and no grade.** At once, from the replay, what the patient did after the line in the Interview and in this try: facts told (from replies that were not cut off, with the patient's own words), what it held back that opened, how openly it answered. About five seconds later, the Report's own checks for that cue (R1 or E1), answered by the unchanged judge on the Drill's transcript: three runs, majority, quotes verified, the emotion-claims filter. Nothing about timing: a Drill has no Recording (ADR-0007).
5. **Limits.** Five Drills per Interview, two minutes each; the agent closes the room 30 s after the time is up. One Drill costs about 5 LiveKit participant-minutes, 800 ElevenLabs characters and 5 cents of judge calls.

## Considered options

- **Snapshot the agent's whole state at every turn:** more storage and a second source of truth; the replay is exact and already stored.
- **Swap in the other personality (`depression_risk_irritable.yaml`) at the same moment:** it is another patient with other facts, so its state cannot be moved across; a new Interview with it trains discovery again.
- **Score a Drill into the Interview grade:** the student knows what comes next, so it would measure recall of the case, not the interview (ADR-0001: feedback is formative).

## Consequences

- The server imports the agent's `controller.py` (`server/Dockerfile` copies it), so a change to the controller changes the replay of old Interviews: an Interview that no longer replays exactly offers no Drill instead of a wrong one.
- A Drill trains the response, not the discovery: saying the direct question aloud, then plans, intent, means, past attempts and what keeps the patient safe. The page says the cue is known.
- Labels from the keyword fallback are marked; the student-facing statements about their own behaviour come only from the judge with verified quotes, never from labels (ADR-0009).
- Off by default (`DRILLS=1`): it needs an agent that starts from a Drill's state.
