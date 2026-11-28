# trainr web: design rules

Updated: 2026-11-28

## Direction

White panels on a faint green-grey background, thin dividers, and one deep green for whatever the Student acts on next. The look is professional and minimal, in light mode with a green accent (User confirmed).

## Brand (do not change)

- The lowercase `trainr` wordmark, text only, in Geist semibold at the top left of every page except the call (Agent inferred).

## Semantic roles

Variables are defined in `src/app/globals.css` (`:root` and `@theme inline`). Use the role, never a raw colour or size.

- `--primary`: the one primary button on a screen, the current step, the selected grade tab, domain score bars (Agent inferred).
- `--ring`: keyboard focus only, never the current position (Agent inferred).
- `--accent` and `--accent-foreground`: pale green tint for done steps, numbered markers, the resume banner, "Next step" boxes (Agent inferred).
- `--success`, `--warning`, `--low` and their `-soft` backgrounds: the score scale, nothing else. Success covers Levels 4 and 5, Grades A and B, checks present and facts recorded. Warning covers Level 3, Grade D and checks partial. Low covers Levels 1 and 2, Grade E, checks absent and facts missing. Grade C has no colour. Domain bars take the colour of the rounded score. Pair each with a word, an icon or a count (Agent inferred).
- `--destructive` and `--danger-soft`: failures, grade caps and destructive actions only, never a score, so a low grade never reads as an error (Agent inferred).
- `--background` is the page, `--card` the panels, `--border` the dividers and `--input` the field borders (Agent inferred).
- Type: headings in Geist (`font-heading`), body in Inter (`font-sans`, 14px), times, codes and timers in Geist Mono (`font-mono`). Numbers that get compared use `tabular-nums` (fonts User confirmed). Emphasised body lines use `text-md` (15px). No other arbitrary sizes (Agent inferred).
- Shape: `--radius` is 8px. Panels are `Section`, a card with a 1px ring and no shadow. Only overlays have shadows (Agent inferred).
- Motion: a 200ms fade when a tab or note section changes, and colour transitions on hover. Nothing else moves. `motion-reduce` turns the fades off (Agent inferred).

## Components

- The project uses shadcn (base-nova, on Base UI) and lucide icons. Restyle through the variables, not per page.
- `src/components/app-header.tsx`: `AppHeader` on every page. `SessionHeader` adds the Patient, the four steps (Door note, Interview, Assessment note, Report) with their time limits, and the page's own actions on the right.
- `src/components/section.tsx`: `Section` (title, description, action slot) and `Details` (label and value rows).
- `src/components/marks.tsx`: `Pill` (status word with icon), `LevelMark` (a Level as five bars and a number out of 5), `ScoreBar`, `Grade` (A to E tile). `levelTone` and `gradeTone` map scores onto the scale.
- `src/components/countdown.tsx`: the timer pill, which turns red at 2:00 left.

## Reference pages

- `src/components/report.tsx`: grade tiles as tabs, Practise next beside Domains, Criteria rows that open to Checks and Evidence, tables with status pills.
- `src/components/note-form.tsx`: section rail with filled counts, one section at a time, chart column on the right.

## Rules

- Show counts, pills and tables on screen. Put anchors, judge notes and explanations inside a disclosure (User confirmed: fewer paragraphs, more structure and detail).
- Desktop only. 1440×900 is the main viewport and 1280×800 is the smallest that must hold (User confirmed).
- Use light mode everywhere, including the call. Only video tiles are dark (User confirmed).
- Each screen has one filled button, for the step that moves the task forward. An irreversible action such as Submit note is an outline button behind a confirmation (Agent inferred).
- Every Session page shows the step bar, so the Student always knows the step and the time left (Agent inferred).
- Note fields stay free text because the Record grader quotes the Student's own words. Hints are placeholders. They are generic to a psychiatric assessment and never taken from the Case or the rubric (Agent inferred).
- Evidence is a timestamp button that plays the Recording from one second before. Grader text shows times instead of utterance and event ids, and says "you" (Agent inferred).

## Do not

- Do not use "pass" or "fail". Grades are formative, as `../GLOSSARY.md` says (Agent inferred).
- Do not use words about the Student's feelings, intentions or attention. Describe behaviour, as `../docs/design.md` says (Agent inferred).
- Do not add a second accent colour, gradients or decorative illustration (Agent inferred).
