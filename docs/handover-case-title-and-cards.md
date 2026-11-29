# Handover: Case title leak and Case cards

Written 2026-11-29. What was done, and what is left for the next person.

## Done (on `main`)

| Commit | What |
|---|---|
| `e5867b2` | `server/tests/test_api.py`: the Case list and Session responses must not contain `title` or the text "suicid". |
| `2f14454` | Case YAML may set `card_label`. `cases.public()` sends it as `label`; the home page cards, the Session list and the resume banner show it after the patient's name. |

Background:

- Case titles name the hidden facts ("Low mood with passive suicidal thoughts"), so a Student must never see them
  before the Interview. `d735962` already stopped `cases.public()` from sending `title`; cards show the patient's
  name and age instead. Nothing failed if a title came back, so `e5867b2` adds that test.
- PR #8 (neutral `public_title` until submit, full title after) was closed unmerged: `main` had fixed the leak
  another way and the PR conflicted.
- `depression_risk` and `depression_risk_irritable` share the patient Jordan Hayes, so both cards read
  "Jordan Hayes, 34". Only `depression_risk_irritable` has `card_label: Irritable` today.

Checks run on the latest `main`: `cd server && uv run pytest` (79 passed), `uv run pytest tests` (16 passed),
and in `web/`: `npx tsc --noEmit`, `npm run lint`, `npm test` (11 passed).

## Left to do

1. **Look at the cards in a browser.** Not done. Check the home page Case list ("Jordan Hayes, 34 · Irritable"),
   the Session list (shown only when Sessions span more than one Case) and the resume banner, on a narrow screen
   too: the label may wrap or truncate.
2. **Decide whether "Irritable" may be shown before the Interview.** It tells the Student the patient's manner,
   not a finding. If the team wants it hidden, change the one `card_label` line in
   `scenarios/cases/depression_risk_irritable.yaml` to something neutral (for example "Version B").
3. **Give every new Case that reuses a patient a `card_label`.** Nothing enforces it. A test that fails when two
   playable Cases have the same name, age and label would catch it.
4. **Decide whether the Report should show the full Case title after submit.** Today it never does. If wanted,
   send `title` from `_detail` only when `s.submitted_at is not None` (the predicate `_observed` uses) and show
   it in `web/src/components/report.tsx`.
5. **Fix the skill name in `AGENTS.md`.** It says to use the `immplement` skill; no skill of that name is
   installed, so it was not used for this work.
6. **Delete the stale remote branch** `claude/nostalgic-gates-97117b` (the head of closed PR #8).

## Notes for whoever picks this up

- On a fresh checkout `npx tsc --noEmit` in `web/` fails with "Cannot find name 'PageProps'" until
  `npx next typegen` has run.
- `card_label` must describe manner only. Never put a finding, a diagnosis or a risk in it.
