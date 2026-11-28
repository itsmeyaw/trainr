# Photo figures for the Avatar

Each folder is one Patient face for `avatar2-photo.js`: `base.jpg` (the portrait as LivePortrait re-renders
it with no edit), two regions of pre-rendered frames packed in WebP atlases (alpha is the region's soft
mask), and `manifest.json` (region boxes, the axis values of each grid, atlas layout).

- `jordan/`: from `scenarios/faces/jordan_hayes.jpg`, the portrait of case `depression_risk`.
  - eyes: brow × gaze up/down × gaze sideways × eyelids = 5 × 4 × 5 × 5 frames, one atlas per brow value.
  - mouth: corners × opening = 5 × 4 frames.

Made with `scripts/avatar_frames.py` and LivePortrait (KwaiVGI, commit `9b294b3`) on an Apple M2 Pro, about
0.85 s a frame. The axis values are LivePortrait's own retargeting sliders; `avatar2-photo.js` maps the
Avatar's pose onto them. All values are starting values for a mentor to check.
