# trainr web: design rules

Updated: 2026-11-29

## Direction

Follows the Avelios brand (avelios.com) as a compact, full-width clinical workspace: navy ink instead of black, slate-blue secondary text, one clinical blue for actions, white cards with Avelios's soft outline and halo on a faint blue-grey page, mono uppercase labels for structured data. Dense like a hospital system, lean like a modern product: less spacing, fewer words, nothing that repeats another component. Pages run edge to edge, never in a boxed column (User confirmed).

## Brand (do not change)

- The lowercase `trainr` wordmark in Geist semibold at the top left of every page except the call, with Vippy (`public/vippy.svg`, 28px, still) to its left. Vippy appears nowhere else (User confirmed).

## Semantic roles

Variables are defined in `src/app/globals.css` (`:root` and `@theme inline`). Use the role, never a raw colour or size.

- `--foreground` is Avelios navy, `--muted-foreground` its slate blue. Never pure black or neutral grey text (User confirmed: Avelios brand).
- `--primary`: Avelios blue `#0058DC`. The one filled button on a screen, the current step, the selected grade tab, links. Forward buttons end with a chevron (User confirmed: Avelios brand).
- `--ring`: keyboard focus only, never the current position (Agent inferred).
- `--accent` and `--accent-foreground`: pale blue tint for done steps, numbered markers, the resume banner, ticked boxes, "Next step" boxes (Agent inferred).
- `--success`, `--warning`, `--low` and their `-soft` backgrounds: the score scale, nothing else. Success covers Levels 4 and 5, Grades A and B, checks met and facts recorded. Warning covers Level 3, Grade D and checks partly met; its fill is yellow and its text uses `--warning-foreground`. Low covers Levels 1 and 2, Grade E, checks not met and facts missing. Grade C has no colour. Domain bars take the colour of the rounded score. Pair each with a shape, a word or a count (Agent inferred).
- A check that is partly met is a filled yellow dot (`FilledDot`), met is a green tick, not met an orange cross (User confirmed).
- `--destructive` and `--danger-soft`: failures, grade caps and destructive actions only, never a score (Agent inferred).
- `--done` and `--done-foreground`: Avelios mint, for completion markers only (done steps, complete note sections, a working camera, a submitted note) (Agent inferred).
- `--highlight`: Avelios teal, only for the calibration target on the dark overlay (Agent inferred).
- `--card` (white) is the header and panels; `--background` (faint blue-grey) is the page; `--border` the hairlines and `--input` the field and outline-button borders (Agent inferred).
- Type: body 13px Inter (`text-sm`), emphasis and panel titles 14px (`text-md`), headings in Geist medium with tight tracking, no semibold. `caps` (DM Mono, 11px, uppercase) labels structured data: table heads, group headers, field labels. Times, codes and timestamps use `font-mono` (DM Mono). Compared numbers use `tabular-nums` (User confirmed: Avelios brand; sizes Agent inferred).
- Shape: `--radius` is 8px: buttons 8px, pills 6px, cards about 11px with the Avelios finish (a 1px soft outline plus a faint halo, no hard ring). Only overlays have real shadows (Agent inferred).
- Motion: a 200ms fade when a tab or note section changes, and colour transitions on hover. Nothing else moves. `motion-reduce` turns the fades off (Agent inferred).

## Components

- The project uses shadcn (base-nova, on Base UI) and lucide icons. Restyle through the variables, not per page.
- `src/components/app-header.tsx`: `AppHeader` (48px) and `Page` (the full-width `main`, 24px side padding matching the header) are on every page. `SessionHeader` adds the Patient, the four steps (Door note, Interview, Assessment note, Report) and the page's own actions.
- `src/components/section.tsx`: `Section` (title, optional action, no description by default) and `Details` (label and value rows).
- `src/components/marks.tsx`: `Pill` (status word with icon), `LevelMark` (a Level as five bars, no number), `ScoreBar`, `Grade` (A to E tile), `FilledDot`. `levelTone` and `gradeTone` map scores onto the scale.
- `src/components/countdown.tsx`: the timer pill, which turns red at 2:00 left.
- Segmented controls (fact filter, overall risk, ICD-10 symptom marks, difficulty): grey `bg-muted` track, the chosen option a white chip with a hairline (Agent inferred). `src/components/segmented.tsx` holds the radio version the note form and the dashboard share.
- Difficulty: Easy / Normal / Hard sits in the Cases panel header on the dashboard and applies to the next Start; the browser keeps the last pick (`trainr.difficulty` in localStorage) and the report shows the level before the date. It sets how cooperative the Patient is (`agent/trainr_agent/controller.py`, `DIFFICULTY`) (User confirmed).

## Reference pages

- `src/components/report.tsx`: grade tiles as tabs with the date beside them; Practise next beside a Domains table, Measured strip below; Criteria rows that open to Checks and Evidence; tables with tick and cross cells.
- `src/components/door-note.tsx`: patient card with time limits on the left; referral and the continue button on the right.
- `src/components/note-form.tsx`: a tab strip under the header (step number or done tick, title, filled count), one section at a time, chart column on the right. The ICD-10 checklist marks each symptom Present, Absent or Not assessed.

## Rules

- Cut text that another component already says: no descriptions under panel titles, no page headings that repeat the step bar, no helper lines that restate a button (User confirmed).
- Labels are as short as they can be read: "Eye contact", "Share of talk", "Facts", "Ticked" (User confirmed).
- Yes and no in a table are a tick and a cross, both neutral. Verdicts (results, recorded or missing, criteria checks) are the same marks in score colours with a heavier stroke, and no words. A check to avoid, or one that could not be judged, adds its state in words after the text (User confirmed: ticks and crosses; Agent inferred: verdict marks).
- A criterion without a Level shows its reason ("Not applicable") where the check summary would be; the bar column stays empty (Agent inferred).
- Show counts, pills and tables on screen. Put anchors, judge notes and explanations inside a disclosure (User confirmed).
- Desktop only. 1440×900 is the main viewport and 1280×800 is the smallest that must hold (User confirmed).
- Use light mode everywhere, including the call. Only video tiles are dark, in navy (User confirmed).
- Each screen has one filled button, for the step that moves the task forward. An irreversible action such as Submit note is an outline button behind a confirmation (Agent inferred).
- Every Session page shows the step bar, so the Student always knows the step (Agent inferred).
- Note fields stay free text because the Record grader quotes the Student's own words. Hints are placeholders. They are generic to a psychiatric assessment and never taken from the Case or the rubric (Agent inferred).
- Evidence is a timestamp button that plays the Recording from one second before. Grader text shows times instead of utterance and event ids, and says "you" (Agent inferred).

## Do not

- Do not use "pass" or "fail". Grades are formative, as `../GLOSSARY.md` says (Agent inferred).
- Do not use words about the Student's feelings, intentions or attention. Describe behaviour, as `../docs/design.md` says (Agent inferred).
- Do not add gradients or decorative illustration. The Vippy mark beside the wordmark is the one exception. Mint is for completion markers only, never text (Agent inferred).
- Do not show the door note's service, task, role, setting or on-arrival text; the Student meets the Patient on screen (User confirmed).

## Design lineage

- The note form's horizontal step tabs and the Present / Absent / Not assessed mark on each ICD-10 symptom come from Xiaoxiao's prototype (`ui/form.html` on branch `ground-truth`, commit `923982b`), restyled to this system.
- Vippy, the mascot beside the wordmark, is Xiaoxiao's design (`ui/vippy-logo.svg`, commit `69c20ad`), copied without its animation.
