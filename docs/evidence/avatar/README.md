# Jordan's photo figure: before and after

Evidence for the choices in `web/src/lib/avatar/` and the frames in `web/public/avatar/jordan_hayes/` (2026-11-29).

| File | What it shows |
|---|---|
| [natural-45s.mp4](natural-45s.mp4) | 45 s, 60 fps, the figure as the app runs it: Jordan's signals and habits on, two plain answers, then at 33 s the Student cuts in and M1 plays. Watch the moves between expressions and the head going down. |
| [irritated-and-angry.mp4](irritated-and-angry.mp4) | 25 s. At 4 s the M1 moment (irritability, "Can you let me finish?") plays `flare_then_drop`: brows pull down, he leans in and presses his lips, then drops his eyes. At 14 s `glare_then_down` plays, the stronger look kept for an `anger` Cue (no case has one yet). The label at the bottom says what the agent state is. |
| [brows.jpg](brows.jpg) | Why the frown frames pull the inner brow keypoints down. LivePortrait's own eyebrow slider at -40 reads as worried, not angry. |
| [eyes.jpg](eyes.jpg) | Why one eye stayed open while the head bowed (22.8 s in the old clip): the mouth layer, which carries the portrait's open eyes, reached up into the left eye. The mouth layer is now cut below the lower lids. |
| [head-bow-2deg-vs-half-deg.mp4](head-bow-2deg-vs-half-deg.mp4) | 3 s, old left, new right. Lowering the head was a crossfade between photos 2° apart (up to 7 px), so it moved in steps. There is now a photo every 0.5°, with the eye and mouth layers moved to match. |
| [after-anger.jpg](after-anger.jpg) | 17.0–19.4 s. After the glare he first looked sideways with his eyes alone; the photo cannot turn the head, so it read as side-eye. He now looks down. |

## How they were made

- Not a live call. The app's own `avatar.js` and `photo.js` drew the figure in headless Chromium, stepped at a fixed
  1/60 s, one screenshot per step, joined with ffmpeg. So the motion is what the code produces, without a slow
  laptop dropping frames. The agent's `avatar_moment` message was stood in for by calling `play` at the times above.
- Frames: `scripts/avatar_frames.py` with LivePortrait on this Mac (MPS), from the case photo. `fine` mode makes the
  0.5° head photos and the per-level eye and mouth offsets (`manifest.json`, `fine`).
- How smooth it looks live depends on the laptop. It has not been tried in a live call yet.
