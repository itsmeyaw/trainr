# Patient over time: a test

**Status: test.** It is on branch `test/patient-over-time` and on the local integration stack, not on `main`. No clinician has read the course, the cues or the rubric. Nobody has heard it by voice yet.

## What this tests

Can trainr's live patient come back for a later appointment, in a state that has moved on from the first one, and can the note from that appointment be graded as a review rather than as a first assessment?

This is the first step of item 7, "A patient followed over several days", in `docs/psychiatry-priorities.md` on `origin/docs/practice-gap`, an item the team has marked Decided. It covers one later appointment for one patient, on a course written in advance. Two things are left out on purpose:

- **The course does not depend on the first Interview.** Jordan is the same two weeks later whatever the student did the first time. A course that branches on the first session's plan (safety plan given or not, alcohol addressed or not) comes later, if this test is worth it.
- **Orders and test results are not included.** The student cannot order anything; results exist only as facts the patient tells.

## The case

`scenarios/cases/depression_risk_followup.yaml` is Jordan Hayes, the patient of `depression_risk`, at his two-week review. It keeps the same identity, voice, face, speech and character, all copied from that case. If `depression_risk` changes, keep these the same; a test checks it.

The student reads the clinic letter from the first appointment, which the case keeps as its `referral`. It records a moderate depressive episode, sertraline 50 mg started (28 tablets), a self-referral to NHS Talking Therapies, a safety plan, a nurse's call at one week and a clinic review at two weeks.

**Two weeks on (fixed):**
- **Mood:** about the same, mornings a little less heavy.
- **Sleep:** a little better.
- **Sertraline:** about four doses missed, mostly at weekends. Nausea and jitteriness in the first days, now settled. He expected it to work within days and is thinking of stopping it (cue C1).
- **The bad night:** a job rejection eight days ago, then his worst evening of passive suicidal thoughts. He rang his sister, as the safety plan said, and she stayed the night. When the nurse rang the next morning he told her he was alright.
- **Risk now:** still no plan, no intent and no method, however the question is put.
- **Drinking:** down to two cans most nights, about 18 to 20 units a week.
- **Talking therapy:** about eight weeks' wait for CBT.

**Locked facts.** The thoughts, the plan question and how he used the safety plan open only on a direct risk question. The safety-plan fact also opens on a question about the safety plan itself. The missed doses open only on a question about how he takes the tablets: while they were in the prompt, he mentioned them when asked why he wanted to stop.

**What the student should do** (expected actions A1–A5):
- review the safety plan;
- confirm his identity;
- ask what changed since last time;
- ask how he takes the sertraline, including missed doses and side effects;
- explain that it takes weeks to work and should not be stopped suddenly.

**The timings follow NICE NG222:**
- a first review usually within 2 weeks of starting an antidepressant;
- after 1 week where there is a particular concern about suicide risk (here, the nurse's call);
- treatment reconsidered only after 4 to 6 weeks without a response.

## The code

- `agent/trainr_agent/controller.py`: the first line of the patient's prompt now names the appointment from `patient_agent.visit`. It used to say "first appointment" for every case, and still does by default.
- `agent/trainr_agent/controller.py`, for every case:
  - **Prescribed medicine is medication, not drugs.** Jev labelled "Any side effects from the sertraline?" and "Have you missed any doses?" as `drugs`, so he answered "No. Nothing like that." The two topic questions now say which is which. Five such lines were added to `agent/tests/jev_turns.yaml`; `scripts/check_jev.py --runs 3` holds 125 of 125.
  - **A fact the reply left out is not "already said".** Every fact listed for a reply used to count as said. Asked two things at once, he answers only the last one, yet the next prompt said he had already mentioned the other ("Do not say that again"). Asked about his therapy referral, he then denied making it in 5 of 5 replays. `controller.heard()` runs after each reply (`main.py`, beside the cue check): a fact whose first answer the reply did not contain stays unsaid.
- `server/trainr_server/record_rubric_review.yaml` is a new rubric for review notes. A case picks it with `record: {rubric: review}`; every other case keeps `record_rubric.yaml`. It keeps the ICD-10 and risk rules and the cap at D. It replaces R-IDEA with a treatment review:
  - what changed since last time (RV-C);
  - the medication (RV-M);
  - risk compared with last time, and what explains a worse episode (RV-R);
  - whether the working diagnosis still stands, when the response will be judged, and whether high mood was ruled out (RV-D).

  It also gives PDQI-9 a plan for a review: continue or change the drug, adherence, an updated safety plan, an early next contact, alcohol and the therapy wait.
- `server/trainr_server/record.py` picks the rubric for each case. The judge is told where that rubric's checks come from.

The web app needed no change: the report draws criteria from the result.

## What was checked

- **Tests:** agent 231, server 30, root 16 passed, with new tests for the prompt line, the locks, the case's integrity, and choosing and grading with the review rubric.
- **Simulated interviews (text only).** The student was played by Sonnet 5.5, once briefed as an average student and once as a strong one. Jordan ran as in the live agent: real Jev labels, the agent's controller and Haiku 5.5.
  - Both students drew out the missed doses, the side effects, the bad night and the safety plan.
  - The average student's stacked questions set off Jordan's irritated moment.
  - A rushed scripted student got none of the hidden facts.
- **Leading questions.** Asked several times whether he had thought of taking his tablets, Jordan first gave in and said yes, which contradicts the case. The no-plan facts now rule out a method explicitly, and two replays held.
- **The real record judge (Bedrock)** graded two hand-written review notes: a full review got A (4.72), a thin first-assessment-style note got D (2.69).

- **Persona check, text only (2026-11-29).** Five interviews with Sonnet 5.5 students (average, strong, checklist, brusque, warm), run before and after the fixes above.
  - After: in all five, side effects match the case, the referral is answered correctly, and he never mentions the missed doses before he is asked.
  - Brief students get short replies (median 5 to 8 words) and set off his irritated moment; open students get one or two sentences (median 14 to 18 words).
  - Before: side effects denied in one run, referral denied in one, missed doses mentioned unasked in one.

The simulation scripts are not in the repo. Ask in the team chat if you want them.

## Known gaps

- **Same name in the web app.** The case list shows "Jordan Hayes, 34" three times, because it shows only the patient's name. This case is the third entry in the list. The service line ("review clinic") would tell them apart if `web/` showed it.
- **No filler sounds.** This case has none: `fillers.load` looks up clips by case id.
- **Stacked questions miscounted.** The controller counts a tag question followed by another question ("..., didn't she? What did you tell her?") as two questions.
- **Bracketed sound tags too often** for open students: up to 7 of 14 replies, sometimes in replies one after another. This is the prompt rule shared by all cases.
- **"Honestly?" leaves a stray "?".** `tics.py` strips "Honestly" from "Honestly? Mostly…" but keeps the question mark.
- **Wrong alcohol units in `depression_risk`** (not changed here). Its F13 says three or four cans of 4% lager most nights is 20–25 units a week; it is about 30. Its no-plan fact has the old wording and may give way under leading questions, as this case did.
- **Not done:** a voice run, a clinician's review, and a course that depends on the first Interview.

## Trying it

Locally, on the integration stack: start the third case in the list, the second Jordan Hayes. Its door note says "seeing Mr Hayes for his two-week review". After the Interview, write the note; the Report grades it with the review rubric.
