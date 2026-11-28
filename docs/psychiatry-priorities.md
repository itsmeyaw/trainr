# Psychiatry practice priorities

Status: chosen in a working session on 2026-11-28 from section 4 of [problem.md](problem.md), which holds the evidence behind each item. No code was written for this, and nothing here changes an ADR.

Labels follow `docs/live-patient-direction`:

- **Decided:** stated as settled in the session. Teammates who were not in it should object if they disagree.
- **Proposed:** recommended in the session and not rejected.
- **Open:** not answered yet.

The **choice of the five items and their order is Decided.** The details under each item are **Proposed**.

## Summary

| # | What the Student practises | Status | Builds on | New work |
|---|---|---|---|---|
| 1 | Suicide risk assessment, then the disposition decision | Decided, first | `depression_risk.yaml`; research/10 station S1; `ground-truth` case 001 | A stated decision at the end of the Interview, and feedback on the risk formulation |
| 2 | Recognising and naming psychopathology | Decided | `psychosis_paranoia.yaml`; AMDP item names on `ground-truth`; mania proposed on `docs/live-patient-direction` | A mania Case; a "what did you observe?" step with feedback in AMDP terms |
| 3a | De-escalating an agitated patient | Decided | research/10 station S4 (agitation, possibly hypomanic) | A Case; a Patient whose agitation rises or falls with the Student's behaviour |
| 3b | Telling causes apart in a confused patient on a general ward | Decided | Withdrawal features in `alcohol_ambivalence.yaml` | A new Case with nurse input; sight needed for tremor and fluctuating consciousness |
| 4 | Building an alliance with a patient who lacks insight or distrusts the doctor | Decided | `psychosis_paranoia.yaml`; research/10 stations S2 and S6 | Memory across several sessions |
| 5 | Seeing what the Student's diagnosis and treatment lead to | Decided, stretch: only if time allows | — | An outcome view after the Interview, for any of items 1–4 |

**Out of scope for now:**

- **The capacity and involuntary-admission procedure as a scenario of its own.** In item 1 the Student can still choose involuntary admission. The legal procedure (*PsychKG*, *Betreuungsrecht*, a judge's approval for restraint) is not simulated.
- **Teaching psychiatric drugs for their own sake.** Drug effects appear only as consequences in item 5.
- **The general-medicine scenarios** in problem.md section 3, such as the night on call.

## 1. Suicide risk assessment and the disposition decision

**Why first.** Every doctor meets this, it carries the highest stakes, and students avoid the direct question. trainr's rubric already treats it as a gate: a missed risk inquiry caps the grade at D. It also matches proposal 8 on `docs/live-patient-direction` (depression with suicide risk first).

**What the Student practises:**

- Picking up a Risk cue and asking about suicide directly, without euphemism or a leading question.
- Covering ideation, plan, means, intent, preparation, past attempts and protective factors.
- Being honest about the limits of confidentiality.
- Stating a **disposition decision** with reasons: discharge with a safety plan, voluntary admission, involuntary admission, or calling the senior.

**The Patient:**

- **Reveals in stages.** The plan ("I've been saving my tablets") comes only after a direct, non-leading question. After a leading one ("you wouldn't do anything silly?") the Patient withdraws. The `when_asked` and `when_trust` reveal classes on `ground-truth` already express this.
- **Two variants for the same Case:**
  - one who denies at first and drops hints later;
  - one with chronic suicidal thoughts, where admission may not help.
- **Speech form for low mood:** slower speech, a longer delay before replying, quiet, not verbose (research/10 settings).

**Feedback should cover:**

- whether and when the Student asked, and how;
- which risk elements were covered;
- the risk formulation and the reasons for the decision;
- whether a safety plan was made (means, triggers, coping, contacts).

**Feedback should not** grade a single "correct" disposition. Several choices can be defensible, so it judges the reasoning.

**New work:**

- An Expected action for the stated decision.
- Probably a new Criterion for the risk formulation.

## 2. Recognising and naming psychopathology

**Why.** Students learn the AMDP terms but cannot tell findings apart when they meet them, and SP actors cannot portray psychosis, mania or catatonia reliably.

**What the Student practises:**

- Noticing findings during the conversation.
- After the Interview, answering **"What did you observe?"** in their own words.
- Then naming the findings in AMDP terms, for example thought blocking (*Gedankenabreißen*) against flight of ideas (*Ideenflucht*), or a flattened against a depressed affect.

**The Patient:**

- **Shows each finding consistently,** so the same finding looks the same across sessions.
- **Puts findings in voice first:** pressured speech, jumping topics, long pauses.
- **Uses the avatar only for what a voice cannot carry:** gaze, range of expression, amount of movement (points 9–11 on `docs/live-patient-direction`).
- **Starting disorders:** mania, the second proposed disorder, and the existing psychosis Case. Rare findings such as catatonia come later.

**Feedback should cover:**

- findings observed and missed;
- findings named wrongly;
- the moment in the Interview where each finding could be seen.

**New work:**

- A mania Case.
- An ICD-10 rule for a manic episode, which is not on `ground-truth` yet.
- The observation step after the Interview.

## 3a. De-escalating an agitated patient

**Why.** Junior doctors face this on call, and the effect of what they do is immediate. Practice on a real agitated patient is not possible.

**What the Student practises:**

- Introducing themselves, acknowledging the patient and speaking briefly.
- Setting limits and offering choices.
- Checking immediate risk.
- Ending safely and getting help.

**The Patient:**

- **Agitation is a state that changes with the Student's behaviour.** It rises when the Student matches the Patient's volume, argues, interrupts or stands over them. It falls when the Student is calm, slower, quieter and offers choices.
- **Speech form:** faster, louder, talking over the Student (research/10 S4 settings).

**Feedback should cover:**

- the Student's volume, rate and turn length against the Patient's (trainr already measures these);
- whether limits and choices were offered;
- whether risk was checked.

## 3b. Telling causes apart in a confused patient on a general ward

**Why.** Delirium is common and often missed. A junior doctor called to a confused patient at night has to tell delirium from psychosis, intoxication and withdrawal.

**What the Student practises:**

- Asking the nurse the right questions: onset, fluctuation, medication, alcohol, sleep, falls.
- Testing orientation and attention with a patient who cannot give a reliable history.
- Naming a working diagnosis and the first steps.

**The Patient:**

- **Fluctuating attention and orientation.** The Patient is clearer at some moments than others.
- **Withdrawal signs that must be seen:** tremor, sweating, restlessness.
- **A nurse provides the history** the Patient cannot give.

**Feedback should cover:**

- whether fluctuation and attention were tested;
- whether withdrawal and medication causes were considered;
- whether the Student jumped to a psychiatric label too early.

**New work:**

- A new Case with a second speaker (the nurse).
- A Patient whose answers depend on a changing level of consciousness.

This is the item that depends most on the avatar.

## 4. Building an alliance with a patient who lacks insight or distrusts the doctor

**Why.** Adherence and relapse depend on the relationship, and the relationship is built over several meetings, not one.

**What the Student practises:**

- Staying curious about a delusion without arguing it or agreeing with it.
- Answering the Patient honestly, for example about whether the call is recorded.
- Eliciting concerns about medication, such as weight gain, and making the decision with the Patient.
- Motivational interviewing.

**The Patient:**

- **Remembers earlier sessions.** Trust built or lost in session 1 changes how open the Patient is in session 2.
- **Starting material:** the existing psychosis Case, research/10 S2 (persecutory beliefs) and S6 ("Can I just stop them?").

**Feedback should cover:**

- reflections against confrontations;
- whether the Student agreed to disagree rather than argued;
- whether the Patient's concerns were elicited;
- how trust changed between sessions.

**New work:** keeping the Patient's state across sessions.

## 5. Stretch: seeing what the Student's diagnosis and treatment lead to

Only if time allows.

**Why.** SP sessions and exams stop before the consequence. Psychiatric outcomes also take weeks, longer than a placement. Showing them is what problem.md calls the main gap: deciding, then learning from what the decision led to.

**What it is.** After the Interview the Student states a working diagnosis and a plan. An **outcome view** then shows a short, time-compressed course: two weeks or a month later, in a few lines and images. Examples:

| Item | Student's decision | A course to show |
|---|---|---|
| 1 | Discharged without a safety plan, or with means left at home | Re-presentation. Or, after a good plan, the follow-up call the Patient made in a crisis |
| 3b | Labelled as psychosis and given an antipsychotic, delirium missed | Night-time fall, worsening confusion, the infection or withdrawal found the next day |
| 4 | Argued with the delusion, dismissed the weight-gain worry | The Patient stopped the medication, then relapsed |
| any | SSRI started without warning about early side effects | Agitation in week 2 and the Patient stopping it |

**Rules (Proposed):**

- **A plausible course, not a verdict.** In psychiatry a good decision can still end badly. The view should say so, so that the Student does not learn from the outcome alone.
- **Show why.** Each course names the decision it follows from.
- **Show the other path.** Where useful, show what a different choice would likely have led to.
- **Authored per Case.** Courses come from a decision-to-outcome table written per Case and reviewed by a clinician, not generated freely. The brief judges medical consistency, and an invented course would break it.

**New work:**

- The decision-to-outcome tables.
- A screen after the Report.

## Open

- Which mentor or clinician reviews the Cases, the disposition options and the outcome tables?
- Is the Interview in English, German or both? The AMDP terms in item 2 are German.
- How is item 1's chronic-suicidality variant shown without teaching that risk can be ignored?
- New glossary entries if this is adopted:
  - **Disposition decision:** what the Student decides should happen to the Patient after the Interview.
  - **Outcome view:** the time-compressed course shown after the Report.
