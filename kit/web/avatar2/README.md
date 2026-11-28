# Photo figures for the Avatar

Each folder is one Patient face for `avatar2-photo.js`: `base.jpg` (the portrait as LivePortrait re-renders
it with no edit), two regions of pre-rendered frames packed in WebP atlases (alpha is the region's soft
mask), and `manifest.json` (region boxes, the axis values of each grid, atlas layout).

- `jordan/`: from `scenarios/faces/jordan_hayes.jpg`, the portrait of case `depression_risk`.
  - eyes: brow × gaze up/down × gaze sideways × eyelids = 5 × 4 × 5 × 5 frames, one atlas per brow value.
  - mouth: corners × lips (pressed, closed, three openings) = 5 × 5 frames.
  - head lowered by 6° and 12° (`p6_`, `p12_`): base, eyes (brows 2 × gaze down 3 × sideways 3 × lids 4) and mouth
    again, so a bowed head is the photo's own and not a moved picture.
  - `lower_lids` in the manifest: the lower lid outlines, where tears are drawn.

Made with `scripts/avatar_frames.py` and LivePortrait (KwaiVGI, commit `9b294b3`) on an Apple M2 Pro, about
0.85 s a frame. The axis values are LivePortrait's own retargeting sliders; `avatar2-photo.js` maps the
Avatar's pose onto them. All values are starting values for a mentor to check.
