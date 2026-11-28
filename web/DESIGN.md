# trainr web: design rules

Updated: 2026-11-28

## Direction

A clinical exam console: white panels on a faint green-grey canvas, thin dividers, one deep green for whatever the Student acts on next. Professional, minimal, light mode, green accent (User confirmed).

## Brand (do not change)

- The lowercase `trainr` wordmark, text only, in Geist semibold at the top left of every page except the call (Agent inferred).

## Semantic roles

Variables live in `src/app/globals.css` (`:root` and `@theme inline`). Use the role, never a raw colour or size.

- `--primary`: the one primary button on a screen, the current step, the selected grade tab, domain score bars (Agent inferred).
- `--ring`: keyboard focus only; never the current position (Agent inferred).
- `--accent` and `--accent-foreground`: quiet green tint for done steps, numbered markers, the resume banner, "Next step" boxes (Agent inferred).
- `--success`, `--warning`, `--low` and their `-soft` backgrounds: the score scale, nothing else. Levels 4–5 / 3 / 1–2, Grades A–B / D / E, Domain bars (rounded score), checks present / partial / absent, facts recorded / missing. Always paired with a word, an icon or a count (Agent inferred).
- `--destructive` and `--danger-soft`: failures, grade caps and destructive actions only, never a score, so a low grade never reads as an error (Agent inferred).
- `--background` canvas, `--card` panels, `--border` dividers, `--input` field borders (Agent inferred).
- Type: headings in Geist (`font-heading`), body in Inter (`font-sans`, 14px), times, codes and timers in Geist Mono (`font-mono`); numbers that get compared use `tabular-nums` (fonts User confirmed). Emphasised body lines use `text-md` (15px); no other arbitrary sizes (Agent inferred).
- Shape: `--radius` 8px. Panels are `Section`: a card with a 1px ring and no shadow. Shadows only on overlays (Agent inferred).
- Motion: a 200ms fade when a tab or note section changes, colour transitions on hover, and nothing else; `motion-reduce` turns the fades off (Agent inferred).

## Components

- shadcn (base-nova, on Base UI) and lucide icons. Restyle through the variables, not per page.
- `src/components/app-header.tsx`: `AppHeader` on every page; `SessionHeader` adds the Patient, the four steps (Door note, Interview, Assessment note, Report) with their time limits, and the page's own actions on the right.
- `src/components/section.tsx`: `Section` (title, description, action slot) and `Details` (label and value rows).
- `src/components/marks.tsx`: `Pill` (status word with icon), `LevelMark` (a Level as five bars and n/5), `ScoreBar`, `Grade` (A–E tile); `levelTone` and `gradeTone` map scores onto the scale.
- `src/components/countdown.tsx`: the timer pill; it turns red at 2:00 left.

## Reference pages

- `src/components/report.tsx`: grade tiles as tabs, Practise next beside Domains, Criteria rows that open to Checks and Evidence, tables with status pills.
- `src/components/note-form.tsx`: section rail with filled counts, one section at a time, chart column on the right.

## Rules

- Structure first, prose on demand: counts, pills and tables are on screen; anchors, judge notes and explanations sit inside a disclosure (User confirmed: fewer paragraphs, more structure and detail).
- Desktop only: 1440×900 is the main viewport, 1280×800 the smallest that must hold (User confirmed).
- Light mode everywhere, the call included; only video tiles are dark (User confirmed).
- One filled button per screen, for the step that moves the task forward; an irreversible action such as Submit note is an outline button behind a confirmation (Agent inferred).
- Every Session page shows the step bar, so the Student always knows the step and the time left (Agent inferred).
- Note fields stay free text: the Record grader quotes the Student's own words. Hints are placeholders, generic to a psychiatric assessment, never taken from the Case or the rubric (Agent inferred).
- Evidence is a timestamp button that plays the Recording from one second before. Grader text shows times instead of utterance and event ids, and says "you" (Agent inferred).

## Do not

- No "pass" or "fail": Grades are formative, as `../GLOSSARY.md` says (Agent inferred).
- No words about the Student's feelings, intentions or attention; describe behaviour, as `../docs/design.md` says (Agent inferred).
- No second accent colour, no gradients, no decorative illustration (Agent inferred).
