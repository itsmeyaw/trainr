# Jordan's photo figure: openness and moments

What Jordan Hayes's photo figure (`scenarios/cases/depression_risk.yaml`, `web/src/lib/avatar/`) shows, and why.
Decided 2026-11-29. Every number is a starting value for a clinician to check. Not yet tried in a live call: see
[For the live test](#for-the-live-test).

## The face

- **Base face** (`avatar_signals`): low mood as studies of depressed faces describe it. The face moves little
  (`face_range` 0.45; even the sad mouth-corner pull shrinks as severity rises, Girard & Cohn 2014), so brows and mouth
  sit near neutral, with little eye contact and the gaze mostly down (Waxer 1974).
- **Openness** (`agent/trainr_agent/controller.py`, 0 guarded to 3 open): the agent moves the face toward
  `avatar_open` (more eye contact, more expression and movement) over 6 s whenever openness changes, on topic
  `trainr.avatar` (`agent/trainr_agent/avatar.py`). Easy and hard interviews start more and less open, and the face
  shows it from the start. [openness.jpg](openness.jpg): main before this change, openness 0, openness 3.
- **Habits** (behaviours by chance): only lowering the head and closing the eyes, tiredness that means nothing in
  particular. A sigh, nod, smile or tears by chance reads as a fault, for example a sigh while he says he is fine.
  Main had sighs and held-back tears as habits; they now come only from the events below.

## Moments: behaviours that come only from events

Sent as `{"type": "avatar_moment", "name", "turn", "reason", "at"}` on `trainr.avatar` and kept in the turn's
`metrics.avatar`, so graders know what the face showed. `at` is when the page plays it: `now`, `voice_start` or
`voice_end`. A moment whose voice never comes is dropped, never played late.

| Event | Face | When |
|---|---|---|
| The Student's turn, judged by Jev (below) | nod, looks up and holds, presses lips, looks down, looks away, held-back smile | Before he answers; dropped if he is already speaking |
| Reply opens with a sigh (onset clip or `[sighs]`) | sigh | Voice start |
| Reply opens with `[pause]` / `[sheepishly]` or `[nervously]` / `[crying]` | blank stare / looks away / tears well | Voice start |
| His saddest line ends (C1, "I just feel like I'm letting everyone down.") | fights tears: lips pressed, looks down | Voice end |
| A risk or shame Cue line ends (C2, C3) | looks down | Voice end |
| An irritated or angry Cue line (M1-M3) | brows drop and fixed look, then softens (`flare_then_drop`; `glare_then_down` for anger) | Voice start |
| Filler clips (`sigh*`, `dunno`, `think`, `lets_see`) | sigh / looks down / looks away | Table in `avatar.SOUNDS`; the fillers code still has to call `avatar.for_sound` |

Limits: one reaction per Student turn, none within 6 s of another moment; the held-back smile (Reed, Sayette & Cohn
2007) only from openness 2. The irritated and angry moments came from `feat/avatar-anger-moments`; they now use the same message.
A voice tag in the middle of a reply shows nothing yet: it needs word timings to land on time.

**Being cut off shows no moment.** A low-mood patient reacts little and slowly to good and bad alike (Rottenberg
2005). The cost of cutting him off is that openness drops and the face closes over 6 s.

[moments.mp4](moments.mp4) plays each moment once (31 s). It was rendered on denser test frames that are not in the app
yet, so the app shows the same moves a little choppier.

## How the reaction is picked

One Jev choice question (`avatar.REACTION`) asked in the agent's existing labels call, so no extra call. The face shows
Jev's pick only when it is at least 0.7 sure; below that, no reaction. The keyword fallback (Jev failed or was slow)
gives none.

Measured with `scripts/check_avatar_reactions.py` on 76 turns, each asked twice: 66 real Student turns from earlier
interviews and 10 invented ones (`agent/tests/avatar_reactions.yaml`). Which faces fit each turn was labelled by
Claude: **a clinician should check these labels.**

| Approach | Right | Wrong face | No face where one was due | Extra time |
|---|---|---|---|---|
| Jev labels + code rules | 74-82 % | 13-21 % | 5 % | 0 |
| Jev choice, top ≥ 0.7 (chosen) | 93 % | 3 % | 4 % | +3 ms (median 161 → 164 ms) |

The rules mostly failed by pressing the lips at any turn with two questions. A first version also required the turn to
ask the patient something; that hid the look-away at reassurance and advice ("Don't worry, you'll find another job"),
so it was removed. Examples from a run:

| Student | Jev's top pick | Face |
|---|---|---|
| "Don't worry, you'll find another job in no time." | look_away 0.98 | look_away |
| "Have you tried just getting out more? Exercise really helps." | look_away 0.97 | look_away |
| "…have you had any thoughts that life isn't worth living?" | look_down 0.94 | look_down |
| "So let me check I've got this right: low for two months, waking at four…" | nod 0.62 | none |
| "Five-a-side, eh? What position did you used to play?" | held_smile 0.37 | none |
| "Sorry, can I just stop you there, what's your date of birth?" | lips_press 0.49 | none |

## For the live test

Run an interview with Jordan on the photo figure (no Simli face) and check:

1. Opening up shows: after a few warm, reflecting turns his eye contact and expression grow slowly; after cutting him
   off or firing questions they shrink again.
2. Reactions land before his answer, not during it, and fit the words. Reassurance or advice → looks away; a risk
   question → looks down; an accurate summary → sometimes a nod; most turns → nothing.
3. A reply that starts with a sigh shows the sigh on the face with the sound, not before it.
4. After his sad line ("I just feel like I'm letting everyone down.") he fights tears once he has finished, not
   mid-sentence; no tears anywhere else.
5. Nothing meaningful happens at random: no sighs, smiles or tears that no event explains.
6. `metrics.avatar` in the stored turns lists what the face showed.

Report any face that does not match the words, with the Student's line.
