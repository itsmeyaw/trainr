# Ground-truth roadmap: what to build as expert labels arrive

Status: proposal (2026-11-28), not implemented. Nothing here changes an ADR. Where an item would reopen one, it says so.

The challenge came without ground-truth data. Today trainr is validated on scripted labels, public proxies (PriMock57, AnnoMI) and an evidence audit. The open item is agreement with expert raters (acceptance bar item 3, `docs/results.md`). `trainr agreement` already computes QWK and ICC once ratings exist. Several thresholds are still starting values set by hand: rushed speech, silence after a disclosure, gaze bands, smile window, penalty weight and grade cut-offs.

Validating against expert ratings is the baseline use of ground truth. This roadmap assumes a later collaboration with the challenge provider, in which label quality rises step by step. It plans what each step unlocks, so the system becomes more expert-like as the labels improve.

The main lever is that, as collaborators, we do not just receive labels. We help design them.

## Label tiers

| Tier | Ground truth | What it unlocks |
|---|---|---|
| 0 (now) | Script labels, PriMock57, AnnoMI | Pipeline accuracy, stability, evidence validity (current results) |
| 1 | One expert's overall grade per session | Recalibrating grade cut-offs |
| 2 | Per-criterion levels from 3 raters | QWK validation, rater-severity modelling, threshold calibration, score intervals |
| 3 | Evidence-level annotations ("missed the cue here", with timestamps) | Evidence precision and recall, critical-moment detection, rewind-and-retry practice |
| 4 | Outcomes: standardized-patient ratings, repeated sessions per student | Calibrating the AI patient's responses, learning curves |

The proposals below are ordered by when they become possible.

## 1. The trainr report as the rating tool (Tier 2 → 3)

- **How it works:** raters review the report trainr has already filled in, with its evidence, instead of scoring from a blank sheet. For each check they mark the AI's evidence as right, partly right or wrong, and add anything it missed, with a timestamp.
- **What it gives**
  - **Less rating time.** This is the most direct value to the provider.
  - **Tier 3 labels as a by-product.** Every correction is an evidence-level label. These are otherwise the most expensive labels to collect.
  - **Targeted fixes.** Correction patterns show which checks, judge rules or detectors need work.
- **Anchoring risk:** raters who see a pre-filled answer drift toward it. A blind subset of sessions must be rated with no AI output, and acceptance bar item 3 is measured on that subset only. The same split lets us measure whether AI assistance changes rating time and rater–rater agreement. That comparison is a research result in itself.
- **Fit with ADR-0001:** this stays inside it, because tutors see recordings only as raters in a validation study.

## 2. Keep the rules; calibrate their parameters on expert ratings (Tier 2)

- **Calibration:** fit the hand-set thresholds, the penalty weight and the grade cut-offs to the expert consensus. The rules keep their form, and only their parameters move, so ADR-0005 holds: code, not the model, computes levels.
- **Monotonic constraints:** more evidence of a positive behaviour can never lower a level.
- **Parameter budget scales with data:** at about 50 sessions, tune only a few parameters per domain. Add more only as ratings grow, using cross-validation on sessions never used for tuning (`docs/design.md`, acceptance bar).
- **Level intervals:** report each level with a calibrated range, for example "3 (90% range 2–4)", using conformal prediction on the ordinal levels. When the range is too wide, the criterion becomes "insufficient evidence". This turns the existing rule (insufficient evidence beats guessing) into a statistical guarantee.

## 3. Use rater disagreement as information (Tier 2)

- **Separate rater severity:** model each rater's severity or leniency (many-facet Rasch model) before forming the consensus. The consensus target is then cleaner than a raw median.
- **Ranges for contested criteria:** where experts themselves disagree, show the student a range rather than a single level.
- **Feedback to the partner:** tell them which criteria need rater training. This concerns raters in a validation study, not students' grades.

## 4. Critical moments and rewind-and-retry (Tier 3, needs a live AI patient)

- **Learn the critical moments:** learn from evidence-level annotations which utterances and events (`U###`, `E###`) drive expert levels. The report then shows the three moments that changed the session most.
- **Rewind and retry:** restart the AI patient from the same case state at that moment, so the student can respond to the same cue again, for example the risk cue `C2` in `depression_risk`. This turns trainr from a scorer into a deliberate-practice loop. Built as the **Drill** (docs/adr/0010): the state comes from replaying the controller over the stored turns, and the feedback is the Report's own cue checks, never a grade.
- **Prerequisite:** a live LLM patient that logs each utterance (text, start, end, interrupted, cue ids) per the kit contract in `README.md`. Today the kit's patient is scripted (`docs/results.md`, "Real AI patients").

## 5. An AI patient that responds like real patients (Tier 4)

- **What to learn:** with standardized-patient ratings, learn how observable student behaviour relates to the patient's response. Examples: a direct question, waiting after a disclosure, interrupting.
- **What to calibrate:** use that relationship to set when the simulated patient reveals each of its `hidden_concerns`.
- **Fit with ADR-0002:** the predicted quantity is the patient-side outcome, never the student's feelings, intentions or attention. Report wording stays behavioural.

## 6. Fairness gate (Tier 2+, needs participant metadata)

- Test each criterion for differential functioning by gender, accent, skin tone and glasses against the expert consensus (`docs/results.md`, "Fairness").
- A criterion that fails is automatically shown as beta.

## What to do now, during the hackathon

1. **Propose the label contract.** Extend `ratings.csv` in a backward-compatible way. The current four columns (`session, criterion, rater, level`) stay required, so `trainr agreement` keeps working. Optional columns:
   - `blind`: rated without AI output (yes/no)
   - `evidence_verdict`: right / partly / wrong / missed
   - `evidence_ids`: ids the rater agrees with or adds
   - `t_s`: timestamp for a moment note
   - `comment`
   - `rater_training_version`
2. **Demo with a synthetic rater panel.** Generate ratings from the script labels with per-rater severity and noise, then run calibration, intervals and severity modelling end to end. Label it clearly as synthetic. It shows the pipeline the day real ratings arrive.
3. **Version every score.** Record the rubric, model and threshold versions with each report, so past results can be reproduced when labels change.
4. **Agree a held-out set in the collaboration terms.** Part of the partner's data is never used for tuning. This is already in the acceptance bar ("recordings never used for tuning").

## Pitch

> "Give us ground truth and we will do more than validate. trainr is built so that each step up in label quality switches on the next capability. Step one costs your raters less time: they correct our report instead of scoring from scratch, and those corrections become the evidence-level labels that are otherwise the most expensive to collect."

## Recommendation

If only one item fits the hackathon, build **1 (the report as the rating tool) with the synthetic rater panel demo (Now, item 2)**. It cuts the partner's cost immediately and produces the Tier 3 labels that unlock 4 and 5.
