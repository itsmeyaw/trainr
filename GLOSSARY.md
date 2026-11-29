# trainr

trainr scores a medical student's communication in a recorded mock video interview with an AI-simulated patient, and backs every score with timestamped evidence. It gives formative feedback, starting with psychiatric interviews.

## Language

### People

**Student**:
The medical student who conducts the **Interview** and whose **Behaviour** trainr scores.
_Avoid_: doctor, trainee, candidate, clinician, learner, user

**Patient**:
The AI-simulated person the **Student** interviews, speaking lines from a **Case** or a **Script**.
_Avoid_: agent, bot, avatar, client, standardised patient

**Rater**:
A trained clinical educator who rates each **Criterion** of a **Session** 1–5 with the **Rubric**, independently of trainr.
_Avoid_: examiner, assessor, annotator, coder

**Expert panel**:
The three **Raters** who rate a **Session**; their consensus is the reference standard for trainr's **Levels**.
_Avoid_: gold standard, ground truth

**Judge**:
The language model that answers the **Checks** that need an understanding of what was said, reading the **Utterances**, the **Events** and the **Case**.
_Avoid_: grader, scorer, AI rater

### Cases and scripts

**Case**:
The situation the **Patient** plays: persona, presenting complaint, hidden concerns, planted **Cues** and **Expected actions**.
_Avoid_: scenario, station, vignette

**Cue**:
A **Patient** line planted in a **Case** that gives the **Student** an opportunity to respond; it is emotional, a concern, or a **Risk cue**.
_Avoid_: trigger, prompt, emotional opportunity

**Risk cue**:
A **Cue** that hints at suicide, self-harm or harm to others, calling for a direct question about risk.

**Red flag**:
A fact in a **Case** that signals danger, such as passive suicidal thoughts, which the **Student** must draw out and put in the **Record**. A **Risk cue** is the **Patient**'s hint at a psychiatric red flag.
_Avoid_: warning sign

**Disclosure**:
The **Utterance** in which the **Patient** speaks a **Cue**.
_Avoid_: emotional moment

**Expected action**:
Something a particular **Case** expects of the **Student** beyond the general **Criteria**, such as answering a fear of being sectioned honestly.

**Script**:
A fully written **Interview** for a **Case**: both speakers' lines, stage directions for **Planted behaviours**, and the **Labels** it should earn. Each **Case** has a strong, a mixed and a weak **Script**.
_Avoid_: role-play, transcript

**Knowledge graph**:
The facts of a **Case**, each with an id, the topics that make it relevant and, for a **Locked fact**, what unlocks it. The live **Patient** can only say what it holds; anything else about their health is absent.
_Avoid_: case notes, backstory

**Locked fact**:
A fact the **Patient** keeps back until the **Student** asks for it in a particular way, such as asking directly about suicide.
_Avoid_: secret, hidden fact

**Door note**:
What the **Student** reads before the **Interview**: who the **Patient** is, why they were referred and the task.
_Avoid_: brief, vignette

**Controller**:
The code that, after each **Student** turn, takes the turn's labels, updates what has been asked and unlocked and how open the **Patient** is, and tells the reply model what it may say.
_Avoid_: guardrail, orchestrator

**Openness**:
How freely the live **Patient** talks, from 0 (guarded) to 3: open questions and acknowledged feelings raise it, being talked over or asked several questions at once lowers it.
_Avoid_: rapport, mood

**Planted behaviour**:
A **Behaviour** placed at a known point of a **Script**, such as a smile, an **Interruption** or looking down at notes, so that its detection can be checked.
_Avoid_: injected behaviour

**Labels**:
The **Statuses** and **Levels** a **Scripted session** should receive, written with its **Script**.
_Avoid_: ground truth, gold standard

### Sessions

**Interview**:
The conversation between the **Student** and the **Patient**, from the end of **Calibration** to the goodbye.
_Avoid_: encounter, call, station

**Session**:
The record of one **Interview**: the **Recording**, the **Patient log**, the screen layout with **Calibration**, the **Case**, and for a **Scripted session** its **Labels**.
_Avoid_: sample, run

**Moment**:
One reply of the **Patient** in an **Interview** whose note is submitted that carried a **Cue** and said its line; a **Drill** goes back to it.
_Avoid_: checkpoint, timestamp

**Drill**:
A two-minute retry of one **Moment**, with the **Patient** in the same state; a **Session** of its own, child of the **Interview**'s, never graded (docs/adr/0010).
_Avoid_: rewind, replay (the replay is how the state is rebuilt), retake

**Recording**:
The media of a **Session** captured on the **Student**'s side of the call: their camera and microphone, and the **Patient** as they heard it.
_Avoid_: video (it includes audio), egress, capture

**Student-side clock**:
The one time base of a **Session**: seconds from the start of the **Recording**, so every time is when the **Student** saw or heard it.
_Avoid_: server time, agent time

**Patient log**:
The **Patient**'s own record of what it said: each **Utterance**'s text, start and end, whether it was cut off, and the **Cue** it carries.
_Avoid_: agent log

**Calibration**:
The short segment at the start of a **Session** in which the **Student** looks at the camera, the **Patient tile** and their notes in turn, so that their **Gaze regions** can be told apart.
_Avoid_: setup, warm-up

**Patient tile**:
The area of the **Student**'s screen that shows the **Patient**.
_Avoid_: patient window

**Scripted session**:
A **Session** performed from a **Script**, so its **Planted behaviours** and **Labels** are known in advance.

**Synthetic session**:
A **Scripted session** rendered by software, with synthetic voices and edited stock video, instead of performed by people.
_Avoid_: simulated session

**Pilot**:
The **Sessions**, mostly real mock interviews, that **Expert panels** rate so that agreement with **Raters** can be measured.

### Evidence

**Behaviour**:
What the **Student** observably said or did, and when: something a viewer of the **Recording** can verify. Feelings, intentions, attitudes, interest and attention are not behaviour.
_Avoid_: emotion, affect, engagement, attention, demeanour

**Timeline**:
Everything measured in a **Session**, on the **Student-side clock**: its **Utterances**, **Events** and **Measures**.

**Utterance**:
One stretch of speech by one speaker, with a number (U012).
_Avoid_: line, segment

**Turn**:
A speaker's consecutive **Utterances**, with no **Utterance** of the other speaker in between.

**Event**:
A **Behaviour** measured by software from the **Recording**, with a start, an end and a number (E034), such as a smile, a nod, looking down, an **Interruption** or a pause before replying.
_Avoid_: detection, signal, feature

**Interruption**:
The **Student** starting to speak while the **Patient** is still speaking. A **Backchannel** is not one, and nor is the **Student** carrying on within a second when the **Patient** began within a second of their last word: then the **Patient** cut in.
_Avoid_: overlap, barge-in

**Backchannel**:
A brief sign of listening given while the other person talks, such as "mm-hm", "go on" or a nod.
_Avoid_: continuer

**Gaze region**:
Where the **Student** is looking at a given moment: the **Patient tile**, the camera, their notes, or away (down, to the side, up). The tile and the camera both count as toward the **Patient**.
_Avoid_: eye contact, attention

**Measure**:
A number summarising the whole **Interview**, such as the **Student**'s share of talk time or the share of listening time spent looking toward the **Patient**.
_Avoid_: metric, statistic

**Baseline**:
The **Student**'s own median for a voice property, such as loudness or speaking rate, in the same **Interview**; "louder" and "faster" are always relative to it.
_Avoid_: norm, normal range

**Finding**:
A **Check**'s **Status** for the **Interview**, a **Cue** or an **Expected action**, with its **Evidence** and a one-line description of what the **Student** did.
_Avoid_: result, judgement, answer

**Evidence**:
The **Utterances** and **Events** a **Finding** cites, each with its time and a quote or description.
_Avoid_: proof, rationale, justification

**Verification**:
The automatic tests a **Finding** must pass before it counts: cited numbers exist, quotes match their **Utterance**, **Evidence** falls in the **Cue**'s time window and shows the **Student**'s own **Behaviour**, and the description names no feeling or attention.
_Avoid_: validation (that is about trainr as a whole)

### Rubric and scoring

**Rubric**:
The versioned set of **Criteria**, grouped into weighted **Domains**, with the **Grade** cut-offs and the **Safety gate**.
_Avoid_: marking scheme, scoresheet, checklist

**Domain**:
A weighted group of **Criteria**, such as Risk and safety, or Non-verbal behaviour.
_Avoid_: area, section, habit

**Criterion**:
One aspect of communication, such as asking about risk, given a **Level** from its **Checks**; some are assessed once per **Cue** or **Expected action** and averaged.
_Avoid_: item, dimension, competency

**Check**:
One observable **Behaviour** a **Criterion** looks for, such as "asks directly about thoughts of suicide"; the **Judge** answers it, or it is measured from the **Timeline**.
_Avoid_: indicator, item, question

**Check to avoid**:
A **Check** describing unwanted **Behaviour**, such as agreeing that a persecutory belief is true. If it happened, it costs credit; avoiding it earns none.
_Avoid_: negative indicator, penalty

**Status**:
The answer to a **Check**: present, partial, absent, **Not observable** or **Unverified**.
_Avoid_: score, verdict

**Not observable**:
A **Status** meaning the **Interview** gave no opportunity for the **Check**, or the material cannot show it, such as gaze in an audio-only **Session**.
_Avoid_: N/A, missing

**Unverified**:
A **Status** meaning no answer can be trusted: the **Evidence** failed **Verification**, or the **Judge**'s **Runs** flatly disagreed. It also marks a topic when the text of the **Turns** cannot settle whether the **Student** asked about it.
_Avoid_: uncertain, low confidence

**Run**:
One independent pass of the **Judge** over a **Session**; each **Session** gets three, combined by **Consensus**.
_Avoid_: sample, attempt, trial

**Consensus**:
The **Status** kept from several **Runs**: their median on the order absent < partial < present, or **Unverified** when they flatly disagree.
_Avoid_: majority vote

**Level**:
A **Criterion**'s score from 1 to 5, computed from the **Statuses** of its **Checks** by fixed rules.
_Avoid_: score, mark, band

**Anchor**:
The description of what a **Criterion** looks like at level 1, 3 or 5; levels 2 and 4 lie between.
_Avoid_: descriptor

**Not applicable**:
A **Criterion** the **Interview** gave no occasion for, such as psychotic experiences outside a psychosis **Case**, or a safety plan when no **Risk cue** reached the **Student**.
_Avoid_: skipped

**Insufficient evidence**:
A **Criterion** with too few answerable **Checks** for a **Level**; trainr says so rather than guess.
_Avoid_: unknown, unscored

**Beta criterion**:
A **Criterion** that is reported but not yet validated against **Expert panels**, such as the voice and non-verbal **Criteria**.
_Avoid_: experimental, provisional

**Grade**:
The overall A–E result of an **Interview**: the weighted mean of its **Domain** scores, capped by the **Safety gate** when it applies.
_Avoid_: mark, pass/fail

**Safety gate**:
The rule that caps the **Grade** at D when a **Risk cue** is not followed by a direct question about suicide or harm.
_Avoid_: fail rule

**Next step**:
The first unmet **Check** of a **Criterion** scored below 5, phrased as something to practise; a **Report** leads with the three that matter most.
_Avoid_: tip, recommendation

**Report**:
What the **Student** receives for a **Session**: the **Grade**, the **Domain** scores, each **Criterion**'s **Level** and **Anchor**, its **Findings** with **Evidence** linked to the moment in the **Recording**, and **Next steps**; in the web app, also the **Record grade**, what the **Record** missed and the **Debrief**.
_Avoid_: scorecard, feedback form

**Debrief**:
What the **Student** sees of the **Patient**'s side of the **Interview** as soon as the **Record** is submitted: which **Locked facts** opened and at which turn, and how **Openness** moved and what moved it, replayed from the stored turns through the **Controller** without calling a model. It changes no **Grade**. It covers only the **Patient**'s side, not the **Student**'s own reactions.
_Avoid_: patient feedback, trust meter

**Record**:
The psychiatric assessment the **Student** writes after the **Interview**: history, mental state examination, risk assessment, ICD-10 checklist, formulation, diagnosis and plan.
_Avoid_: write-up, documentation

**Record grade**:
The A–E result of a **Record**, from code checks against the **Knowledge graph** and judged R-IDEA and PDQI-9 checks; capped at D when the **Record** leaves out the **Case**'s **Red flag**.
_Avoid_: note score

### Validation

**Validation**:
Showing that trainr meets the **Acceptance bar**: against **Labels** on **Scripted sessions**, and against **Expert panels** on the **Pilot**.
_Avoid_: verification (that is about one **Finding**)

**Acceptance bar**:
The agreed thresholds that define "accurate" (detecting **Planted behaviours**, **Evidence** support, agreement with **Expert panels**, stability across **Runs**, abstention, behaviour-only wording), measured on **Sessions** never used for tuning.
_Avoid_: target, KPI
