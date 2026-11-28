# Live patient: what we researched and decided

Status: notes and decisions from a working session on 2026-11-28. Revised three times the same day: after reading the `ground-truth` branch in full, after the practice priorities were chosen in `docs/psychiatry-priorities.md` (2.11), and after we settled that decisions about extending that branch are ours and made the first of them (decisions 16 and 17). No code was written for this. Nothing here changes an ADR; section 3 says where a point touches one.

Each point carries one of three labels:

- **Decided:** stated as settled in the session. Teammates who were not in it should object if they disagree.
- **Proposed:** recommended in the session and not rejected. Later points build on it, but nobody has agreed to it in words.
- **Open:** not answered yet.

The note follows `GLOSSARY.md`. Four terms are new and would need entries if the direction is adopted:

- **Patient engine:** the code that decides what the Patient may say next. The `ground-truth` branch already uses this name.
- **Turn-taking controller:** the code that decides when the Patient starts and stops speaking.
- **Speech form:** how the Patient speaks, as numbers: delay before replying, rate, pitch range, loudness and words per turn.
- **Avatar:** only the drawn figure in the Patient tile. The simulated person is still the Patient.

One word is used differently from the glossary: **finding**. Here it means a mental-status finding of the Patient, as in `amdp_findings` on the `ground-truth` branch and in the priorities note. The glossary's **Finding** is a Check's Status in the Report. One of the two needs another name if this direction is adopted.

Numbers in square brackets are the reference numbers of `docs/research/10-psychiatric-interviews.md`.

## Summary

- **Psychiatry, and technical depth.** We answer the Avelios brief with psychiatric interviews, and we compete on the part that cannot be produced by prompting alone. Both are decided.
- **The judges score the conversation.** All four judging criteria are about talking to the Patient. trainr's Patient plays a Script line by line, so trainr as it stands has nothing the judges score.
- **Proposed centre: direction 01, voice-first realism, as a full-duplex voice Patient.** Full duplex means the Patient listens while it speaks. The parts we build ourselves are the turn-taking controller and a speech form derived from the Case. The instruments trainr built to measure the Student are turned on the Patient, to build it and to test it.
- **We build on the `ground-truth` branch.** Decided. That branch defines the case file, and it already names what a patient engine has to do: say only what the Case holds, and log which facts it revealed. The live Patient is that engine (2.7). We work on the branch ourselves, so decisions about extending it are ours. The first of them are made (2.12).
- **Findings first.** Proposed. The branch fixes the diagnosis in code and has the story written to match. The voice should follow the same rule: code derives the speech form and the avatar's signals from the findings in the Case, so the Patient cannot show what the Case does not have (2.3).
- **A small avatar is in.** Decided: no lip-sync, and it shows only the signals that clinical reasoning needs. Proposed: gaze, range of facial expression, amount of movement, and one momentary signal.
- **A few disorders only.** Decided. Proposed: depression with suicide risk first, then mania, then alcohol use.
- **What the Student practises is decided in `docs/psychiatry-priorities.md`.** In order: suicide risk assessment followed by a disposition decision, naming psychopathology, de-escalation, a confused patient on a general ward, an alliance kept over several Sessions and, as a stretch, a view of what the Student's decisions led to. Our first two disorders serve its first two priorities. Alcohol use as a Case of its own is not among them, and two things we had left out are (2.11).
- **What the case format cannot hold yet is anything the Patient shows rather than tells.** That is the main gap between the branch and a live Patient (2.7).

## Decisions

| # | Point | Status | Reason or basis |
|---|---|---|---|
| 1 | Specialty: psychiatry | Decided | Teams choose their own specialty. It matches trainr's existing Cases, rubric and research |
| 2 | Compete on the direction that is hardest to reach by prompting alone | Decided | Every team received model tokens, so a working product is cheap for all of them. The difference has to come from what is hard to build |
| 3 | trainr's current approach may be replaced, and tools may be added or brought in freely | Decided | It lets the direction follow the judging criteria rather than the existing code |
| 4 | The thing to replace is the actor, part by part | Proposed | The brief names the actor as the bottleneck. One model imitating a whole actor is not the plan (1.4) |
| 5 | Centre: direction 01 as a full-duplex voice Patient | Proposed | Its difficulty maps onto the naturalness criterion, and trainr already owns instruments that measure sound (1.3) |
| 6 | The Report and the diagnosis form close the demo; they are not the centre | Proposed | Feedback quality is not among the four criteria (1.1) |
| 7 | Cover only a few disorders with high impact | Decided | Not all of psychiatry fits in a weekend |
| 8 | Those disorders: depression with suicide risk, then mania, then alcohol use | Proposed. The first two agree with decision 15. The third is not among its priorities | Each shows a different ability of the Patient (2.6, 2.11) |
| 9 | An avatar without lip-sync that continuously shows only what clinical reasoning needs, limited to a few signals | Decided | Delay, and the little time there is for tuning, rule out more |
| 10 | The avatar's signals: gaze, range of facial expression, amount of movement, one momentary signal | Proposed | These are the findings a voice cannot carry (2.5) |
| 11 | Behaviour that needs no picture is expressed through sound and conversation rules | Proposed | Behaviour is what the Student has to practise responding to (2.4) |
| 12 | Build on the `ground-truth` branch: its case format and its rules. Extend it; add no second format | Decided | Stated after the first version of this note. The branch already holds the facts, the Patient's wording and the reveal conditions (2.7) |
| 13 | The live Patient is the patient engine that branch expects | Proposed | Its form check already takes the engine's log of revealed facts (2.7) |
| 14 | Findings first: speech form and avatar signals are derived in code from the Case's findings, not set by hand for each Case | Proposed | It mirrors the branch's "diagnosis first" rule, and it keeps the voice from contradicting the Case (2.3) |
| 15 | What the Student practises, and in which order: the priorities in `docs/psychiatry-priorities.md` | Decided | Chosen in a separate working session on the same day, from the evidence in `docs/problem.md`. This note says only what each priority asks of the live Patient (2.11) |
| 16 | We take the `ground-truth` branch as it is and work on it ourselves, so decisions about extending its case format and rules are ours | Decided | Stated in the session. It corrects earlier versions of this note, which left those decisions to the branch's owner (2.7, 2.12) |
| 17 | How the case format is extended: the nine points in 2.12, and the first changes | Decided | Proposed in the previous version of this note and confirmed as they stood |

## 1. What we found

### 1.1 The brief rewards the conversation, not the feedback

The brief (Avelios, "VIP – Virtual Interview Patient", HackaTUM 2026) asks for a virtual patient that students talk to by live voice. It names five directions and advises picking one and going deep: 01 voice-first realism, 02 patient engine, 03 feedback coach, 04 embodiment, 05 case creator. It judges "how real the conversation feels" on four criteria:

| Criterion | What it asks for |
|---|---|
| Naturalness | Fast responses; the patient stays in character |
| Medical consistency | No invented or contradictory facts |
| Personality | Two patients with the same disease feel different |
| A live demo that works | Someone talks to the patient, live |

What follows from it:

- **Feedback quality is not a criterion.** trainr is direction 03. Whether 03 is judged on other terms is open, and worth asking a mentor.
- **The brief's example implies two layers of patient data.** Its table has three columns: what the Student asks, what the Patient says first, and what is really going on. A Patient needs both layers, and a condition for moving from the first to the second.
- **Lay language.** A Patient that says "anhedonia" has given the answer away.
- **Mentors with medical knowledge are on site all weekend.** Every clinical number in this note is a starting value for them to check.

### 1.2 What trainr has today

Checked in the code on 2026-11-28.

- **The Patient is scripted.** `kit/patient.py` speaks the patient lines of a Script in order. There is no language model, and the student page shows the Script. A question outside the Script gets the next scripted line. `docs/results.md` lists "Real AI patients" under "Not validated yet".
- **The playback loop is a good base.** Audio goes out in 10 ms frames. Playback stops when the Student talks over it, and the Patient log keeps what was actually heard (`played_text`, `interrupted`).
- **Turn-taking is two fixed rules.** The Student's turn ends after 0.9 s of quiet. The Patient stops once the Student has spoken over it for 0.4 s.
- **The instruments built for the Student can measure the Patient.** They are voice activity detection (Silero), pitch median, pitch range and intensity (Praat, `voice_measures`), the Backchannel vocabulary, the conversation Events (Interruption, pause before replying, fast speech, louder voice) and face landmarks (MediaPipe).
- **Both voices are recorded on one clock.** The Recording has the microphone on the left channel and the Patient as heard on the right, so gaps and Interruptions can be measured as the Student heard them (ADR-0007).
- **The page already receives small messages from the Patient** (`speaking` and `done`, on the `trainr` data topic). The Patient tile is a plain circle.
- **Cases.** `scenarios/cases/` has four psychiatric Cases and one primary-care mock. Each psychiatric Case has a strong, a mixed and a weak Script.
- **The `ground-truth` branch** (pushed, not merged) defines the case file a patient engine reads:
  - facts, each with a clinical text, the Patient's own wording, a reveal class (`spontaneous`, `when_asked`, `when_trust`) and a reveal condition;
  - ICD-10 rules as data, with lay-language questions and lists of jargon, for depressive episodes, alcohol, panic, generalised anxiety, PTSD, adjustment disorder and schizophrenia. There is no rule for a manic episode yet;
  - AMDP item names for mental-status findings;
  - a validator, a case generator and an export to the `scenarios/cases/` format;
  - a diagnosis form that the Student fills in after the interview, and a check of that form against the Case;
  - case 001: Jordan Hayes, F32.1, the same Patient and Cues as `depression_risk.yaml`. It has 23 facts, including explicit negatives (no plan, no earlier episodes, no hypomania, normal energy, concentration and appetite), and three test transcripts. A mentor has not reviewed it yet.

### 1.3 Where prompting alone stops

This is our assessment of each direction. Nothing in the table was measured.

| Direction | What prompting alone gets quickly | What stays hard | Does the hard part earn points? |
|---|---|---|---|
| **01 Voice-first realism** | A patient that talks, in about an hour, from a voice API or sample code | Deciding whose turn it is (hesitation, interruption, silence), a delay under a second, a way of speaking that fits the symptoms. Reading the code cannot show whether it works; the sound has to be measured | Yes. It is the naturalness criterion |
| 04 Embodiment | A realistic face at once, from an avatar API | Exact control of clinical signals such as a flat expression or an averted gaze | Weakly. Nothing visual is judged, and a hand-made avatar can look worse than an API face |
| 02 Patient engine | Most of the way, with the hidden facts in a prompt | A guarantee that nothing is invented | Yes, but most teams will be here |
| 03 Feedback coach | A report, from a transcript given to a model | Evidence that is checked. trainr already does this | Not among the criteria |
| 05 Case creator | A form and a model | Automatic validation | Weakly |

- **01 and 04 are the technically hard ones.** 01 is the proposed centre because its difficulty maps directly onto a judged criterion, and because this team already owns the instruments that measure sound.
- **The avatar in 2.5 is the small part of 04 worth doing.**
- **The `ground-truth` branch covers the hard part of 02.** Its facts, reveal classes and validator are what a guarantee against invention needs. The engine that uses them is not written yet.

### 1.4 What the actor does, part by part

The brief's bottleneck is the actor who plays the patient. The plan is not one model that imitates a whole actor. It is to split the actor's work into parts and replace each. The language model takes one part only, the improvised wording, and the other parts hold it in place.

| What the actor does | Part that replaces it | Bring or build |
|---|---|---|
| Learns the role: history, what to hide, personality | Case file: numbered facts, including what is absent | Exists on the `ground-truth` branch |
| Answers only what is asked, and opens up when asked well | Patient engine: trust, facts already told and reveal conditions, kept in code | Build, to that branch's contract (2.7) |
| Improvises in role to any question | Language model: receives only the facts the engine allows and writes one or two sentences in the Patient's words | Bring |
| Shows the condition in the voice | TTS and reshaping: rate, pitch range, loudness, sighs | Bring the TTS, build the reshaping |
| Knows when to speak and when to stop | Turn-taking controller: hesitations, Backchannels, Interruptions, silence | Build. This is the core |
| Watches and hears the Student, and reacts | Live measurement: did the Student interrupt, wait, get louder? | Adapt trainr's measurement code to run live |
| Gives a checklist and the patient's view afterwards | Patient log, Report and the check of the diagnosis form | Exist in trainr and on the `ground-truth` branch |
| Is trained to play the role the same way every time | Automatic test: an AI student interviews the Patient many times, and contradictions and leaks are counted | Build. The branch's three test transcripts are a start |

- **Bring:** speech recognition, the language model, TTS and voice activity detection. Anyone can use them, so they make no difference between teams. Swap them when a better one appears.
- **Build:** the patient engine, the turn-taking controller, the speech-form table and the automatic test. They cannot be bought, and this is where the Patient becomes like an actor.

Compared with a human actor:

- **Easy for us:** available at 11 pm, any number of repeats, the same facts every time, everything logged, rewinding to the hard moment. A suicidal patient can also be a heavy role for a human actor to repeat.
- **Hard for us:** natural timing, feeling in the voice, reacting to the Student who is there. People do these without training. This is why direction 01 is the hard one.
- **Not replaced:** the body, so no physical examination. Psychiatry leans on the interview, which is why it suits a voice Patient. The face is covered only as far as 2.5 goes.

This does not remove the actor from the examination. It fills what the brief says is missing: practice before meeting the actor.

### 1.5 How much of a psychiatric assessment is seen rather than heard

It depends on the disorder.

| Share of what is seen | Disorders | What is seen |
|---|---|---|
| Small | Depressive, anxiety and panic disorders, PTSD, OCD | The diagnosis rests almost entirely on the history: symptoms, duration, loss of function. What is seen adds to the judgement of severity and risk |
| Medium | Mania, schizophrenia | Flamboyant dress and overactivity, a flat expression, disorganised behaviour, responding to things that are not there |
| Large | Catatonia, delirium, drug-induced movement disorders, withdrawal | Fixed posture, fluctuating consciousness, mouth movements and restlessness, tremor and sweating. Observation is nearly the diagnosis |

What this rests on:

- **Checked in the repo:** the F32 rule on the `ground-truth` branch (ICD-10, three core and seven additional symptoms) has no observational criterion. All ten are established by asking.
- **From memory, no source checked (UNVERIFIED):**
  - DSM-5 major depression: of nine symptoms, only psychomotor agitation or retardation must be observable by others.
  - Depression scales: MADRS rates 1 of 10 items from appearance (apparent sadness). HAM-D-17 rates 2 of 17 mainly from observation (retardation, agitation).
  - Schizophrenia scales have many more observed items, such as flat affect, posture and motor slowing. The examination for tardive dyskinesia is observation only.
  - Reviews report that diagnoses made by video agree with those made in person, and that structured interviews by telephone largely agree for common disorders.

Sight still does work beyond the diagnostic label:

- **It starts the hypotheses.** The first impression sets what gets asked.
- **It exposes a mismatch.** "I'm fine", said in tears, is the most objective clue with a patient who hides things.
- **It informs risk.** Agitation, self-care, marks of self-harm.
- **It points to physical causes.** Tremor, gait, level of consciousness.

Two conclusions:

- **Much of what is "observed" is heard.** An earlier working note of ours said that nearly half of the mental status examination is visual. That overstates it. Of its ten or so headings only appearance and behaviour are purely visual; affect, perception and level of consciousness are partly so. Rate of speech, delay before answering, intonation and amount of speech are all heard, and a voice Patient can carry them.
- **Depression needs little picture; other Cases need more.** Jordan gives almost everything the diagnosis needs by voice. A psychosis, delirium or alcohol-withdrawal Case would make sight necessary.

### 1.6 What published AI patients got wrong

From `docs/research/10-psychiatric-interviews.md`, sections 2.4 and 4.

- **Too severe and too talkative.** Raters of voice patients overstated severity (mean absolute error 5.8 MADRS points), and the patients were "unrealistically verbose" when severe [75].
- **Stereotyped, and held back by content filters.** One expert judged a voice prototype's portrayals, which included mania and schizophrenia, as stereotyped. Platform content filters restricted it, and they can block suicidal content [76].
- **Depressed patients pause more** [98]. The research note's settings for a low-mood Patient are TTS about 15% slower, a delay of 1.5–3 s, quiet and not verbose. For an agitated, possibly hypomanic Patient they are TTS 20% faster, louder, and talking over the Student.
- **Missing non-verbal cues are a known weakness.** Students scored lower with a text AI patient than with a human one, and the authors blame the missing cues [80]. In another system, which had a 3D avatar, 88% of 68 students struggled with non-verbal cues [78]. The research note's own caveat is that unless something renders tears or an averted gaze, only verbal and paralinguistic Cues can be planted.
- **Today's Patient cannot react to how the Student behaves.** The note says the Patient "neither perceives nor adapts to the student's NV behaviour unless trainr feeds it in".
- **Frameworks worth borrowing from:** PSYCHE for the structure of a psychiatric patient profile [72], PATIENT-Ψ for a cognitive model, with code and data released [67], and Roleplay-doh for steering a patient with principles written by experts [68].
- **A possible source of speech norms:** PDCH, 100 real Mandarin psychiatric consultations, 2,937 minutes of audio with HAMD-17 scores, CC BY-NC-ND 4.0 [106].

### 1.7 What we tried in the session

On one Mac, on 2026-11-28. No cloud service was called.

- **The test suite passed** (12 tests).
- **No AWS credentials were on that machine.** Nothing in this note was tried against Bedrock, Polly or Transcribe.
- **The LiveKit Agents framework cannot share the kit's environment as it is.** A trial dependency resolution of `livekit-agents` 1.9.0 with its AWS and Silero plugins moved four packages down: `livekit` 1.3.0 → 1.2.1, `livekit-api` 2.0.1 → 1.2.3, `livekit-protocol` 2.0.1 → 1.1.32 and `botocore` 1.44.13 → 1.43.117. The kit requires `livekit>=1.3` and `livekit-api>=2.0`. This is one reason to build the turn-taking controller on the kit's own loop.
- **Reshaping speech with Praat works and is fast.** One sentence from the macOS system voice was resynthesised with a changed pitch range, rate and level, and then measured with trainr's `voice_measures`:

| | Duration | Pitch range | Level | Time to render |
|---|---|---|---|---|
| Original | 3.81 s | 8.6 semitones | 76.0 dB | |
| "Low mood": pitch range × 0.45, rate × 0.85, −6 dB | 4.48 s | 3.9 semitones | 69.4 dB | 24 ms |
| "Pressured": pitch range × 1.35, rate × 1.25, +4 dB | 3.05 s | 12.2 semitones | 79.7 dB | 22 ms |

The measurement recovered the intended change, and rendering is fast enough to sit in the reply path. It says nothing yet about how natural the result sounds with a real TTS voice. The prototype was throwaway and is not in the repo.

## 2. What we propose to build

Everything in this section is proposed unless the decision table says otherwise.

### 2.1 The voice Patient

In psychiatry, rate of speech, delay before answering, intonation and silence are themselves mental-status findings. So *what* the Patient says is fixed by the case file, and *how* it says it is built in both directions: how the Patient speaks, and how it responds to the way the Student speaks.

1. **Turn-taking controller.** This is the core, and we build it on the kit's playback loop. It replaces the two fixed rules with five behaviours:
   - The Student hesitates in mid-sentence: the Patient waits.
   - The Student gives a Backchannel ("mm-hm", "okay"): the Patient keeps talking. The vocabulary is already in `src/trainr/timeline.py`.
   - The Student really interrupts: the Patient stops within about 0.3 s and reacts in character. It withdraws, or it says "let me finish".
   - The Student stays silent after a Disclosure: the Patient breaks the silence itself and says more.
   - The Student lectures at length: the Patient cuts in.
2. **Speech form from the Case.** Delay before replying, rate, pitch range, loudness and words per turn follow from the Case's findings and the Patient's personality (2.3). The TTS output is reshaped with Praat, which is already a dependency, and measured with the same code that measures the Student. Target and measured values are shown side by side.
3. **A Patient that reacts to how the Student speaks.** For the first Case this is the stretch goal. For de-escalation it is the core (2.11). Live Events move the Patient's trust, and trust changes what it reveals. The Events are an Interruption, waiting two seconds after a Disclosure, and a voice louder than the Student's own Baseline. Webcam Events, such as a smile right after a Disclosure, come later.

Underneath sits the patient engine that the `ground-truth` branch expects (2.7). The Report and the diagnosis form close the session.

### 2.2 One exchange, step by step

1. While the Student speaks, speech recognition produces text, and the live measurement tracks hesitations and loudness.
2. The turn-taking controller decides whether the turn has ended.
3. The patient engine classifies what was said (an open question, a direct question about risk, a lecture) and moves trust up or down. It then picks the facts whose reveal condition is met: `spontaneous` facts unprompted, `when_asked` facts after a fitting question, `when_trust` facts only when trust is there as well.
4. The language model words those facts, and nothing else, as the Patient would.
5. TTS speaks the sentence, and reshaping fits it to this Patient's speech form.
6. The controller plays it after the Patient's own delay. If the Student interrupts, it stops, and the Patient log keeps only what was heard, with the ids of the facts that were heard.

Steps 2 to 5 should take under a second, or it stops feeling like talking to a person. This is a target, not a measurement.

### 2.3 Speech form

How each heading of the mental status examination is expressed:

- **Speech** (rate, loudness, amount, delay before answering): voice numbers.
- **Affect:** pitch range, sighs, a tremor in the voice.
- **Thought process:** rules on the wording, such as the length of answers and how far they drift from the question.
- **Thought content, perception, insight:** facts in the case file.
- **Cognition:** rules for wrong answers when the Student sets an attention or memory task.
- **Appearance and behaviour:** not by voice. See 2.4 and 2.5.

**Findings first.** The `ground-truth` branch works diagnosis first: code fixes the diagnosis and the criteria, and the story is written to match. The speech form should work the same way. One table in code turns each finding in the Case, that is each item of `amdp_findings` with its severity, into voice values. The personality may vary only what no finding governs. No voice is tuned by hand for a Case, and a mentor reviews the table once, not every Case.

A starting table, in the branch's item names. Every row is a starting value for a mentor.

| Finding | Heard | Seen (2.5) |
|---|---|---|
| `psychomotor_retardation`, `retarded_thinking` | A longer delay before replying, a slower rate, fewer words | Little and slow movement |
| `blunted_affect` | A narrow pitch range | A narrow, slowly changing expression |
| `depressed`, `hopeless` | Quieter; a sigh at set moments | Gaze mostly down |
| `logorrhoea`, `pressured_thinking` | Faster and louder, long turns, talking over the Student | |
| `flight_of_ideas` | Topics that jump, as a rule on the wording | |
| `motor_restlessness`, `increased_drive` | | Much and fast movement |
| `distrust` | Short, guarded answers; a question answered with a question | Looking away, leaning back |

What the personality may vary without a finding: words per turn, hesitation before difficult topics, how the Patient takes an Interruption, how guarded it is.

The personality criterion is met by one Case played by two personalities with the same clinical content:

| | Withdrawn Jordan | Irritable Jordan | Needs a finding |
|---|---|---|---|
| Delay before replying | 1.5–3 s | 0.3–0.8 s | Yes, beyond an ordinary pause |
| Rate | 15% slower | Unchanged | Yes |
| Pitch range | About half | Unchanged | Yes |
| Words in the first answers | 5–15 | 10–20, clipped | No |
| When interrupted | Stops and withdraws | Pushes back | No |

The delay and rate of the withdrawn Jordan come from the research note [75,98]. The other values are starting values set in the session, for a mentor to check. Under "findings first", the withdrawn Jordan's slower rate and narrow pitch range are allowed only if case 001 lists the matching findings. Today it does not (2.7).

### 2.4 Behaviour through sound

Behaviour matters more than appearance. It is a finding (the "behaviour and attitude" heading), it is what the Student has to practise responding to, and it changes with what the Student says, where appearance is seen once. Most of it needs no picture:

| Behaviour | How it is expressed | What the Student practises |
|---|---|---|
| Slow, short answers | Delay before replying, a limit on words | Waiting without pressing |
| Silence after a Disclosure | Turn-taking controller; when given time, the Patient adds a sentence | Tolerating silence |
| Sighs, a shaky breath, a tearful voice | Sound clips and reshaping | Noticing the feeling and naming it |
| Playing down and deflecting | "I'm fine", a change of subject (patient engine) | Asking again, gently |
| Testing remarks | "You think I'm weak, don't you?", "You won't tell anyone?" | Answering honestly and reassuring |
| Shutting down | Two short answers after being interrupted or ignored | Repairing the relationship |
| Trying to end the interview | "I should go" | Keeping the Patient, closing well |

- **Start with the first four.**
- **Start from what the Cases already say.** On the `ground-truth` branch each Cue has a `patient_behaviour`, and a Cue can be marked `crying` or `silence`. Case 001 has three: looking down with the voice dropping, a long pause before answering, an embarrassed half-laugh. Nothing renders them today.
- **Never announce behaviour in text.** With "(sighs)" on the screen, the Student has read it, not noticed it.
- **Log it with times.** "02:14 tearful voice" must be in the Patient log, so the Report can point to what the Student did next.
- **Use it sparingly.** Frequent sighs sound over-acted, and published voice patients already sounded more severe than intended [75]. A few per interview, at set moments.
- **Match the voice.** Sighs and breaths carry little of the voice's character, so recorded clips will do. Crying has to be in the Patient's own voice, which needs a TTS that can express it. This is a criterion for choosing the TTS.

Cheap additions that need no avatar: background sound that leads somewhere (Jordan's dog barking leads to a protective factor), and two or three still images for appearance (unshaven, curtains drawn at midday). After the interview, ask the Student what they observed and compare it with the log.

### 2.5 The avatar

Decided: no lip-sync, continuous, only what clinical reasoning needs, and only a few signals. Proposed: the signals and rules below.

Why this works where a full avatar does not: clinical signals are slow. Lip shapes must match the sound within tens of milliseconds, but gaze and range of expression change over seconds. A lag of about 0.3 s goes unnoticed, so the avatar can be built apart from the voice path, where delay matters.

Three continuous signals and one momentary signal. They are the findings a voice cannot carry: eye contact, range of affect and psychomotor activity.

| Signal | Depression | Mania | Alcohol use | What it tells the clinician |
|---|---|---|---|---|
| Gaze | Mostly down; eye contact is brief | Intense, then darting about | Looks away when stating amounts | Eye contact, distractibility |
| Range and reactivity of facial expression | Narrow, changes slowly | Wide, changes fast | Ordinary | Range and reactivity of affect |
| Amount and speed of movement | Little and slow | Much and fast; cannot keep still | Leans back when lectured | Psychomotor slowing and agitation |
| Momentary signal | Tears well up; shoulders drop | Suddenly leans forward | Folds arms | A Cue the Student should notice |

Under "findings first" (2.3) each continuous signal follows a finding in the Case. Range of expression follows `blunted_affect`, and movement follows `psychomotor_retardation` or `motor_restlessness`. Gaze has no item in the branch's AMDP list. It would need an entry of its own there, as the branch already has for its substance items, which are not AMDP either.

What it adds to a voice-only Patient:

- **Delay reads as behaviour.** While the system prepares a reply (we assumed 0.6–1 s), the Patient lowers its gaze and hesitates. The wait then reads as the Patient's, not the system's.
- **The patient engine becomes visible.** The gaze comes up when the Student acknowledges what was said, and drops when the Student interrupts. A judge sees the Patient react.
- **Words and appearance can disagree.** "I'm fine", with the gaze down and a set face.
- **Observation can be checked.** The log records which signal was shown when, to compare with what the Student writes down afterwards.

How to build it:

- **A simple drawn figure.** A restrained style, not a realistic face, carries the least risk of looking wrong.
- **The mouth only opens with the loudness of the audio.** It does not follow the sounds of speech. The Patient's audio already plays in the browser, so its level can be read there with no added delay.
- **The signals come from the same table as the speech form.** The patient engine sends values such as "gaze down, expression range 0.2, movement 0.2", and the page eases toward them. The messages the kit already sends to the page can carry them.
- **Build it apart from the voice work,** with sliders standing in for the engine.

Left out: lip shapes per sound, hands and full body, clothing and skin detail, tremor and sweating. The last two come with the confused patient on a general ward, which is now a decided practice priority (2.11).

Conditions:

- **One person owns it.** Nobody is taken from the turn-taking controller.
- **A checkpoint is set in advance.** If the avatar looks wrong then, fall back to the current circle or to still images. The largest risk is that it looks like a cartoon, and so less real than nothing.
- **A mentor checks the signal values.** A wrong signal teaches the wrong thing. The values in the table are starting values.
- **A Case shows at most four signals.** Which four depends on the Case. The confused patient would swap in tremor and sweating.

Effort is perhaps half a day for one person. That is a guess.

### 2.6 Which disorders

Decided: a few with high impact. Proposed: these three, chosen on three tests. Missing the disorder is dangerous and practice on real patients is hard to get. Its core signs can be heard. Each one shows a different ability of the Patient.

This section chooses disorders by what the Patient can show. What the Student practises was decided afterwards in `docs/psychiatry-priorities.md`, and 2.11 sets the two side by side. Where they differ, that note's order holds.

| Disorder | Why the impact is high | Ability it shows | What exists |
|---|---|---|---|
| **Depression with suicide risk** | Met in every specialty. Students often leave out the direct question about suicide [36] | Slow speech form, handling silence, risk information revealed only to a direct question | A Case, three Scripts and the Safety gate. On the `ground-truth` branch: the rule, case 001 and three test transcripts |
| **Mania** | Students rarely see a typical case. The core signs are audible: fast speech that is hard to interrupt, and topics that jump | The Patient talks over the Student; a fast, loud speech form. It is the opposite of depression, so the contrast is plain | No Case and no rule. The research note has settings for an agitated, possibly hypomanic Patient |
| **Alcohol use** | Very common, and the Patient understates the amount. This is the structure of the brief's smoking example | Understates, then reveals to a specific question. Pushes back when lectured, softens when listened to | A Case and three Scripts. On the `ground-truth` branch: the rule for dependence and harmful use, no case file yet |

- **One axis each:** depression is silence and slowness, mania is pressure and talking over, alcohol use is understating and pushing back.
- **Two personalities per disorder, each a real clinical distinction:** withdrawn or irritable in depression, elated or irritable in mania, joking or defensive in alcohol use.
- **Cheap variants:**
  - Hidden bipolar disorder: a depressed Patient who had a hypomanic period two years ago and says so only when asked. On the `ground-truth` branch this is one flag in the course of the Case. It turns the diagnosis into bipolar depression, and a test already covers a Case that gets this wrong. One question changes the diagnosis and the treatment.
  - Panic: the Case, the Scripts and the rule exist. The heart tests are normal but the Patient fears a heart attack, which links to the brief's chest example.
- **Left out for now:**
  - Acute psychosis with hallucinations and disorganised speech. Much of it is seen, a language model tends to sound either too coherent or to ramble, and exaggeration feeds stigma. A guarded but coherent Patient, like the existing persecutory-beliefs Case, is feasible by voice. We listed it as the fourth option, and priorities 2 and 4 now build on it (2.11). The branch has a rule for schizophrenia.
  - Catatonia. Its core is seen: a fixed posture.
  - Dementia, eating disorders and personality disorders. They are hard to show in one voice interview, or they overlap with other specialties.
- **No longer left out:** delirium and withdrawal states. We had left them out because their core is seen: consciousness, tremor, sweating. Priority 3b is a confused patient on a general ward, so they are on the list, and they need the most new work (2.11).
- **Order:** depression first, because it has the most material and connects to scoring. Mania second, because it needs the Patient to talk over the Student, which needs the turn-taking controller. It is the hardest technically, and next to depression it makes the strongest demo. After these two the order follows the practice priorities (2.11). Alcohol use as a Case of its own is not among them. It stays a cheap option, because it needs no new ability, only facts and reveal conditions.
- **Cost:** each disorder needs facts, reveal conditions, test questions and a mentor's review, perhaps half a day of content work. Mania also needs a rule, which on the branch is one rule object and its tests. Depression and mania in depth is what we judged realistic for the weekend. That covers priorities 1 and 2 and the speech form of priority 3a. Whether more fits is open (5).
- **Caution on mania:** a language model easily produces talkative, jumping speech, but the facts then drift. Fix sleep, money spent and durations in the facts, and let only the flow of speech jump. A mentor must check that it is not a caricature.

### 2.7 Building on the `ground-truth` branch

Decided: we build on that branch and extend it, and decisions about those extensions are ours (decision 16). How we extend it is decided in 2.12 (decision 17). This section gives the reasoning. Anything in it that 2.12 does not cover is still proposed.

**What we take from it as given**

- **The case file is the only source of what is true.** The branch calls its schema "the contract the patient engine and the scoring import".
- **Diagnosis first.** Code chooses the ICD-10 diagnosis and the criteria that are met. The story is written to match, and a validator checks it. A language model never decides what the Patient has.
- **Two halves of the score, kept apart.** The trainr Report covers communication. The branch's form check covers diagnosis and reasoning: after the interview the Student fills in a diagnosis form, and it is compared with the Case. A correct diagnosis must not hide a missed question about risk, and good rapport must not hide a wrong diagnosis.
- **Grounding.** The form check takes the ids of the facts that came up in the conversation, "from the patient engine's log". A right answer that never came up counts as a guess, for half credit.
- **Fictional, and reviewed.** Every Case is fictional and carries a flag that says whether a mentor has reviewed it.

**The four kinds of data a Patient needs, and where the branch stands**

| Kind | On the branch | Missing for a live Patient |
|---|---|---|
| 1. What the Patient knows: a timeline, an answer for every symptom including what is absent, risk, what separates the differential diagnoses, daily life, the Patient's own view. All in the Patient's words | `facts` with a clinical `text` and `patient_wording`, `criteria` with their evidence, `course`, `risk`, `diagnosis.differentials`, `explanation` | A rule for questions outside the facts |
| 2. What the Patient shows: mental-status findings | `amdp_findings`; free text in `patient.speech_style` and `cues[].patient_behaviour` | A place for findings that are shown, not told |
| 3. How the Patient reacts | The reveal classes and conditions, `trust_builders`, `trust_breakers`, the Cues' triggers, and how the Patient takes the closing explanation (`acceptance_signals`, `rejection_triggers`) | Trust as something code can compute. Rules about how the Student speaks. A second personality for the same clinical content |
| 4. Expected results for tests | Three test transcripts with the facts the Patient should reveal, the Cue outcomes and the expected form points; `must_cover` with example questions; lay questions and jargon lists in the rules | Test audio for turn-taking, a severity check, a cap on words per turn |

**What the live Patient reads from a Case**

| In the case file | Used for |
|---|---|
| `facts`: `text` and `patient_wording` | What may be said, and in which words. The language model gets nothing else |
| `facts[].reveal` and `reveal_condition` | When it may be said (2.2) |
| `patient.trust_builders`, `trust_breakers` | What moves trust |
| `cues`: `trigger`, `patient_line`, `patient_behaviour` | When the Patient speaks a Cue, and how |
| `risk.reveal_condition` | How risk comes out |
| `explanation`: `acceptance_signals`, `rejection_triggers` | How the Patient answers the Student's closing explanation |
| `amdp_findings` | What the Patient shows: the speech form (2.3) and the avatar (2.5) |
| `patient.personality`, `speech_style` | The manner of speaking, within what the findings allow |
| `must_cover[].example_questions`, and the rules' lay questions | How Students will ask. Material for recognising a fitting question, and for the automatic interviews (2.8) |
| The rules' `jargon` lists | Words the Patient must never say |
| `terms` | The custom vocabulary of the speech recognition |
| `time_budget_min` | The length of the interview |

**What the live Patient writes**

- **The Patient log, as the kit contract has it** (text, start, end, interrupted, what was played, Cue ids), with two additions for each Utterance: the ids of the facts in it, and the behaviours shown.
- **Revealed means heard.** If the Student interrupts, a fact counts as revealed only when the words that carry it had been played. The turn-taking controller knows where playback stopped.
- **What moved trust.** For each turn of the Student, the Events that raised or lowered it. This feeds the demo panel, and it explains afterwards why the Patient closed up.

With that log the branch's form check runs unchanged.

**What the format cannot hold yet**

| Gap | Why it matters for a live Patient | Smallest change |
|---|---|---|
| A finding must be backed by a fact the Patient tells. Facts belong to sections of the history, and the validator rejects a finding without a fact | Slowed speech, a narrow range of expression and little eye contact are shown, not told. Today they can only sit in free text, outside validation | Let a finding be backed by being shown: one optional list of shown findings on the Case |
| `speech_style` and `patient_behaviour` are free text | Code can neither render nor check them | A small fixed vocabulary of behaviours, such as a long pause, a dropped voice, looking down |
| Trust builders and breakers are sentences | The engine has to detect them live | Map each sentence to a Student behaviour that can be detected: an open question, a run of closed questions, waiting after a Disclosure, an Interruption, advice before listening, a direct question about risk |
| A Case has one `patient` | The personality criterion needs the same clinical content played by two people | A second case file that the validator checks against the first, or a list of personalities. The generator already takes a personality and a seed, which gives the same diagnosis and criteria with a different person and story |
| The diagnosis form does not ask what the Student observed | What the voice and the avatar show is never checked | An optional list of observed findings in the form, counted in full only if the finding was shown in the Session. The weights are the scoring owner's |
| The export to the scorer's case format drops `patient_behaviour` | The Report cannot point at a sigh or a silence | Export the behaviours with the Cues |
| No rule for a manic episode | Decision 8 | One rule object and its tests |
| No rule for a question outside the facts | This is where a model invents | The Patient says no, or "not that I know of", in role. It adds no fact. The question is logged, so the author of the Case sees it |

Two of these rows have become necessary. Priority 2 has the Student name what they observed. It needs the list of shown findings, to compare the Student's observations with, and the observation step in the form. The other practice priorities open further gaps, which 2.11 lists.

Three things about these changes:

- **None is needed to start.** The live Patient can read case 001 as it is, render the three behaviours its Cues already describe, and log the ids of the facts it revealed. The form check then runs on a real conversation.
- **New fields have to be optional.** The schema rejects unknown fields, and the branch's own rule for its course fields is that old case files stay valid.
- **No voice numbers in the case file.** Under "findings first" the numbers live in one table in code. A Case says only which findings are present, how severe, and which of them are shown.

**Checks worth adding to the validator**

- Nothing is shown that the findings do not list. This is the check that matters most: it stops the voice from contradicting the Case.
- Every finding that can be shown is either backed by a fact or marked as shown.
- A Case with `when_trust` facts has at least one trust builder that can be detected.
- At run time, not in the validator: the Patient's live wording is checked against the rules' `jargon` lists, as `patient_wording` is checked today.

**What we noticed in case 001**

- **Every expected question has an answer.** All 22 must-cover items link to a fact, and every fact is linked from one. The gap we found in `depression_risk.yaml`, which says nothing about appetite, concentration, past hypomania or family history, is closed.
- **The voice can contradict the case file.** Case 001 describes Jordan's speech in free text as "Slow, quiet, short answers, pauses before difficult topics." Its `amdp_findings` contain none of the items about slowing (`psychomotor_retardation`, `retarded_thinking`, `inhibited_thinking`), present or absent, and they record `lack_of_drive` as absent. A voice slowed as the research note suggests would show a finding the case file does not have, and published voice patients already sound more severe than intended [75]. A mentor should decide whether Jordan is quiet and hesitant, which is personality, or slowed, which is a finding. The case file should then say so.
- **The Cues already ask for behaviour that nothing renders** (2.4).

**Other data**

- **Reaction rules are the scarcest data.** Examples: "becomes defensive when lectured", "gives short answers for two turns after being interrupted", "adds a sentence when the Student waits two seconds after a Disclosure". Ten such rules from a mentor would be worth a great deal.
- **Speech norms could be measured from PDCH** by running trainr's measurement code over it, to get delay, pauses and pitch range by severity. Three caveats: it is Mandarin, so only changes relative to severity transfer; the licence is non-commercial and no-derivatives; and whether the two voices are on separate channels is unknown until the data is in hand.
- **A running Patient produces its own data.** Each Session records the delay of every turn, which fact was revealed when, trust over time, and the Student's Events. Later this is the material for tuning the numbers.
- **Size is unknown.** In the session we guessed 60–80 facts and about 30 trap questions for one Patient. Case 001 answers all of its must-cover items with 23 facts. The right size is whatever stops invention in the automatic interviews, and they have not been run.

### 2.8 How we would show that it works

- **Turn-taking benchmark.** Turn the scripted Patient around into a scripted Student that plays student lines with planted hesitations, Backchannels and Interruptions against the live Patient. On the student side of the Recording, measure the gap before the Patient replies, how often the Patient starts while the Student is in mid-sentence, and how often it stops for a Backchannel. Compare with today's two rules.
- **Speech-form table.** Target against measured values, per personality.
- **Replay of the branch's test transcripts.** The `ground-truth` branch has three written interviews with Jordan: a good one, a poor one, and one that misses the risk. Each lists the facts the Patient should have revealed. Play the Student's lines against the live Patient and compare. In the poor one the only question about risk is vague and leading, so the passive suicidal thoughts must stay hidden.
- **Automatic interviews.** An AI student interviews the Patient many times. Its questions come from the Case's must-cover items and the rules' lay questions, each in several wordings and at different times. To these add questions about things not in the facts, attempts to break the role, and leading questions ("you're not having any strange thoughts, are you?"). Count contradictions, statements that are not in the case file, facts revealed before their reveal condition was met, breaks of role, and words from the jargon lists.
- **Severity check.** Mentors who hear only the conversation should arrive at the severity the Case intends. Words per turn are measured against a cap.
- **Mentors' listening test.** Three or four mentors hear four clips and say which Patient is the depressed one, and how real each sounds.

### 2.9 Order of work

| Stage | Work | It passes when | Rough effort |
|---|---|---|---|
| 0 | Credentials; find out which services the event's tokens cover | Speech recognition, the language model and TTS each answer a call | 1 h |
| 1 | A Patient that talks, reading case 001 in the branch's format: streaming speech recognition, a fast language model, TTS sentence by sentence into the existing playback loop. The Patient log keeps its format and adds fact ids | A three-minute interview with Jordan works. The form check runs on the logged facts, and `trainr score` produces a Report | 3–4 h |
| 2 | Turn-taking controller | The five behaviours pass the scripted-Student test, and the median gap before the Patient replies is under 1 s | 4–5 h |
| 3 | The findings-to-voice table and two personalities | The table of target against measured values is complete | 2–3 h |
| 4 | Benchmark numbers, the mentors' listening test, a panel for the demo | There are three numbers to present | 2–3 h |
| 5 | The Patient reacts to the Student's behaviour. A stretch for the first Case, the core of de-escalation (2.11) | Interrupting and waiting change what is revealed | 3–4 h |
| 6 | Three rehearsals and a backup recording | | 2 h |
| Alongside | The avatar, with one owner (2.5) | The checkpoint is passed, or the fallback is used | About half a day |
| Alongside | Case content on the `ground-truth` branch (2.7) | Case 001 is reviewed by a mentor. A rule and a Case for mania are drafted | Not estimated |

- **The efforts are rough guesses,** made without knowing the deadline or how many people there are.
- **Stage 1 comes first. Stage 2 is the difference.**
- **Stage 1 needs the `ground-truth` branch.** Our working branch is cut from it. We do not wait for it to be merged into `main` (2.12).
- **The gap in stage 2 is the system's own delay.** A delay the Patient acts, such as the withdrawn Jordan's 1.5–3 s, is added on purpose and reported separately.
- **With several people,** stage 2, stage 3 and the case content can run side by side.
- **After stage 3 the order follows the practice priorities** (decision 15). What each one needs is in 2.11.

### 2.10 The demo

Three minutes:

1. Play one sentence in the plain voice, then in the low-mood speech form.
2. A live interview. The Patient waits through a hesitation, goes on by itself when given silence after a Disclosure, withdraws when interrupted, and reveals to a direct question. A panel beside it shows the gap before each reply and the Events the Patient registered.
3. Switch the personality and ask the same question.
4. One slide of numbers.
5. The closing, in half a minute: the Student states the disposition decision and fills in the diagnosis form. The form is checked against the Case, including what the Student concluded without asking. Then comes the trainr Report.

### 2.11 What the practice priorities ask of the live Patient

`docs/psychiatry-priorities.md` on the `docs/practice-gap` branch (pushed, not merged) fixes what the Student practises and in which order. Its evidence is in `docs/problem.md` on the same branch. That choice is decided (decision 15), and it was made in a separate working session after decisions 7 and 8. The rest of this section is proposed. It is our reading of what each practice priority asks of the live Patient and of the `ground-truth` branch, checked against that branch's code on 2026-11-28.

**Where the two notes agree**

- **Depression with suicide risk comes first** (priority 1 there, decision 8 here).
- **Findings go into the voice first, and the avatar shows only what a voice cannot carry** (priority 2 there, decisions 9 to 11 here).
- **"Shows each finding consistently" is what findings first provides.** One table in code turns a finding into voice and avatar values, so the same finding sounds and looks the same in every Session (decision 14).
- **Nothing clinical is generated freely.** There, the courses of the outcome view are written for each Case and reviewed. On the branch, code fixes the diagnosis. Here, code computes the voice.

**Where this note had to move**

- **Alcohol use as a Case of its own is not among the priorities.** It was our third disorder. Alcohol now appears only as withdrawal, in priority 3b.
- **Delirium and withdrawal are on the list.** We had left them out because their core is seen (2.6).
- **The guarded psychosis Case is on the list.** We had it as a fourth option. Priorities 2 and 4 build on it.
- **A Patient that reacts to the Student's behaviour is no longer only a stretch goal.** Priority 3a is built on it (2.1, 2.9).
- **The avatar's limit of four signals becomes four in a Case** (2.5).

**What each priority needs**

| Priority | Already in this note | New for the live Patient | Not on the `ground-truth` branch yet |
|---|---|---|---|
| 1. Suicide risk assessment, then the disposition decision | Reveal classes and trust (2.2). The low-mood speech form (2.3). The replay of the branch's poor transcript, where a leading question keeps the thoughts hidden (2.8) | Nothing in the conversation. The decision is stated after it | A Case in which the decision is hard (see below). A check of the decision: the form has a free-text `next_step` that nothing reads. Fields for intent and preparation in `risk` |
| 2. Recognising and naming psychopathology | Findings first (2.3). The avatar's signals (2.5). The list of shown findings and the observation step proposed in 2.7 | The Patient log names each shown finding by its item name, with start and end on the student-side clock, so that feedback can point to the moment | An item for thought blocking, which is that note's own example; `flight_of_ideas` exists. A rule and a Case for mania. A case file for the existing psychosis Case; the rule for schizophrenia exists |
| 3a. De-escalating an agitated patient | The fast, loud speech form and a Patient that talks over the Student, both needed for mania (2.6). The live Events (2.1) | Agitation as a state that the Student's behaviour moves during the Session, and a speech form that follows it | A Case. A way to give a finding bounds within which its severity may move. The items `aggressiveness`, `irritable` and `motor_restlessness` exist |
| 3b. Telling causes apart in a confused patient on a general ward | The avatar, and the log of what was shown | A second simulated speaker, the nurse. A level of consciousness that changes with time, not with the Student. Wrong answers that are written in advance. Tremor and sweating on the avatar | A rule for delirium or for a withdrawal state: the alcohol rule covers dependence and harmful use only. Items for consciousness and orientation: there are none, while `tremor`, `sweating`, `disturbed_concentration` and `disturbed_memory` exist. A speaker for a fact: every fact is in the Patient's wording |
| 4. An alliance with a patient who lacks insight or distrusts the doctor | Trust, the Events that move it, and the log of both (2.7). `distrust` in the findings table (2.3) | The Patient's state at the end of a Session is kept, and read at the start of the next | An item for lack of insight. Reveal conditions that depend on an earlier Session |
| 5. Stretch: what the Student's decisions lead to | The log of revealed facts | Nothing in the conversation | The decision-to-outcome table. As an optional part of the case file, the validator could check that each course names a decision and the facts it follows from |

**Priority 1 needs a harder Case than case 001.** Case 001 has passive thoughts of death, no plan and no means, in an outpatient consultation. Its own next step is to discuss with the senior and agree a safety plan, so the disposition is hardly in doubt. The priorities note's example Patient has been saving tablets and says so only to a direct question. That Patient is S1 in the research note (45, lives alone). On the branch it would be a second case file with a different `risk` block. Of the priorities note's two variants, the Patient who denies first and hints later is close to what case 001 already does: Jordan hints first and opens up only to a direct, empathic question. The Patient with chronic suicidal thoughts has a different course, so it is a Case of its own.

**The decision already has a place on the branch.** The diagnosis form has a free-text `next_step`, and a `risk` part that records the level of suicidal thoughts, whether there is a plan, the protective factors and whether a safety plan was agreed. The form check gives that risk part 15 of 100 points and does not read `next_step`. The priorities note proposes an Expected action and a Criterion, which belong to the Report. We decided for the form check (2.12). There it is judged on its reasons, as that note says. The branch's grounding rule fits it as it is: a reason that rests on a fact the Patient never revealed is a guess.

**One mechanism serves priorities 1, 3a, 3b and 4: named Patient states.** Trust is the only state so far. Agitation and level of consciousness are two more, and priority 4 is trust kept between Sessions. The patient engine holds each state in code. Events move trust and agitation, and time moves the level of consciousness. The log records every change with its cause, and both the reveal conditions and the speech form read the states. The states belong to the simulated Patient. They say nothing about what the Student feels (ADR-0002).

**Findings first still holds when a state moves.** The Case lists the finding and the bounds of its severity. The state picks the point between the bounds, and the same table turns it into voice and avatar values. Nothing is shown that the Case does not list.

**What an agitated Patient can react to.** Only what can be measured during the Interview: the Student's voice against their own Baseline (louder, faster), Interruptions, the length of the Student's turns, and what the Student says (an acknowledgement, a limit, a choice offered, an argument). Posture and distance matter with a real agitated patient, and they cannot be measured this way.

**A confused Patient's wrong answers have to be written into the Case.** The brief judges medical consistency, and the automatic interviews count contradictions (2.8). A delirious Patient gives wrong answers by design. So its wrong answers are facts of the Case ("It's March. 1998, I think."), each tied to a finding, and the true history belongs to the nurse. The Patient is then disoriented in the same way every time, and a contradiction stays a defect.

**Turn-taking stays between two speakers.** The nurse answers only when the Student addresses the nurse, before or after the conversation with the Patient. The turn-taking controller then never handles three speakers at once. The Patient log needs a speaker for each Utterance. One name clash to avoid: on the branch, `nurse` on a Cue is the NURSE mnemonic for responding to an emotional Cue, not this speaker.

**What exists for priority 3b is thin.** The existing alcohol Case (`alcohol_ambivalence.yaml`) has no withdrawal features. What exists is one sentence of S3 in the research note ("I need one in the morning to steady my hands") and the withdrawal criterion of the branch's alcohol rule, with its lay questions.

**What this does to the order of work (2.9)**

- **Stages 1 to 3 serve priority 1 as they stand.**
- **Mania is built for priority 2 and prepares priority 3a.** Its speech form and its talking over the Student are what an agitated Patient needs. Priority 3a then needs stage 5.
- **Priorities 3b and 4 need the most that is new.** Priority 3b needs a rule, new AMDP items, a second speaker and new avatar signals. Priority 4 needs state kept between Sessions.
- **The steps after the Interview are not what the brief judges.** The decision, the observation step and the outcome view fall outside its four criteria (1.1). Our proposal stays that the conversation comes first, and that those steps are kept thin and built on the branch's form.
- **How many of the priorities fit the weekend is open** (5).

### 2.12 How we extend the case format

Decided (decision 17). The nine points were proposed in the previous version of this note and confirmed as they stood. Section 2.7 gives the reasons.

| # | Point | Decision |
|---|---|---|
| a | A finding that is shown and not told | One optional list on the Case. The validator accepts a finding that is backed by a fact or is on that list. It rejects an entry on the list that the Case's findings do not have |
| b | Two personalities for one disorder | Two case files. The second names the first, and the validator checks that the diagnosis, the criteria, the course, the risk, the findings and the clinical text of every fact are the same. The Patient's wording, the reveal conditions and the Cues may differ |
| c | What the Student observed | The diagnosis form gets an optional list of observed findings. It is reported beside the form's points and does not change them until the weights are agreed |
| d | Behaviours such as a sigh or a silence | No ids of their own. A Cue gets a short list of behaviours from a fixed vocabulary, the free text stays as a description, and the export carries the list |
| e | A question outside the facts | The Patient says no, or "not that I know of", in role, and adds no fact. The question is logged. What the Patient said is kept for the rest of the Session, so that a later reply cannot contradict it |
| f | Where the disposition decision is judged | In the form check. The form's `next_step` becomes a choice among the four dispositions with the reasons beside it, and the Case lists which choices are defensible and on which facts. The Report keeps the Safety gate |
| g | A Case in which the disposition decision is hard | A second depression case file with a plan and means, starting from S1 in the research note. A mentor reviews it before it is used |
| h | A speaker other than the Patient, and a severity that moves during a Session | Not yet. Both wait until priority 3a or 3b is started |
| i | Where the work happens | On a branch of our own, cut from `ground-truth`. We do not wait for that branch to be merged into `main` |

**The first changes.** All three are optional additions, so case 001 stays valid.

1. The list of shown findings with its two checks (a).
2. The AMDP items the priorities need: thought blocking, consciousness, orientation and lack of insight, and an entry of our own for gaze.
3. The rule for a manic episode, with its tests.

**What point f leaves open.** The priorities note proposes an Expected action and a Criterion in the Report for the disposition decision. That was a proposal, and it gives way to this decision. How many of the form's points the disposition gets is not decided: the weights of the form check are themselves still a proposal on the branch.

**What a mentor still has to check.** The names of the new items and the criteria for mania, as for the branch's other rules, and the second depression Case (g).

## 3. Fit with existing decisions

- **The practice priorities set the order (decision 15).** This note does not choose what the Student practises. It says how the Patient is built, and what each practice priority asks of it (2.11).
- **The `ground-truth` branch is the base (decision 12).** The live Patient imports its case format and rules. It adds fields only through that schema, and only optional ones.
- **The two halves of the score stay apart.** The live Patient feeds both the Report and the form check, and mixes neither into the other.
- **ADR-0002 and `.out-of-scope/emotion-recognition.md` hold.** The Patient reacts only to Events: an Interruption, a wait, a voice louder than the Student's own Baseline. Its trust value is a state of the simulated Patient, not a statement about the Student. Clinical words such as affect describe what the Case specifies for the Patient.
- **ADR-0005 is the model for "findings first".** There the judge answers checks and code computes the levels. Here the Case states findings and code computes the voice.
- **ADR-0007 holds, and matters more.** Every turn-taking number is read from the Recording, on the student-side clock.
- **ADR-0004 holds.** The live path uses the same detectors. No model watches the video.
- **ADR-0001 holds.** The Report still goes only to the Student.
- **ADR-0001 and a Patient that remembers.** Priority 4 keeps the Patient's state between Sessions, and that state comes from one Student's behaviour. Where it is kept, and for how long, needs a decision.
- **ADR-0003:** PDCH's licence is acceptable for a research proof of concept, and needs review before anything derived from it is published.
- **`.out-of-scope/behaviour-synchrony.md` stands.** One of its reasons is that the Patient cannot take part. A Patient that reacts weakens that reason, but no synchrony score is proposed here.
- **The kit contract in `README.md` holds.** The live Patient writes the same Patient log, so `trainr ingest` and `trainr score` keep working. Fact ids and behaviours are new entries in that log, and need a format.
- **`GLOSSARY.md` would change.** The Patient would no longer only speak "lines from a Case or a Script", and the four new terms need entries. The `ground-truth` branch was cut before the glossary existed, so its wording needs a pass when it merges. The priorities note proposes two more entries, **Disposition decision** and **Outcome view**. Section 2.11 would add a name for the second simulated speaker and one for several Sessions with the same Patient. **Finding** is used in two senses, as the top of this note says.
- **`docs/results.md`, "Real AI patients":** this note is about that item.

## 4. Risks

| Risk | What to do |
|---|---|
| Echo. The kit turns the browser's echo cancellation off so that measurements stay clean. Over loudspeakers the Patient hears its own voice as the Student's and stops itself | Headphones for the demo, as the capture rules in `docs/design.md` already require |
| A slow Patient looks like a slow system | Show system delay and acted delay separately on the panel. Contrast with a fast personality. Let the avatar lower its gaze during the wait |
| Suicide content | No description of methods. One line outside the role that points to help. Test in stage 1 that the model and voice providers accept the role-play [76] |
| Mania becomes a caricature, or its facts drift | Fix the numbers in the facts. A mentor reviews it before it is shown |
| Reshaped audio sounds robotic when the pitch range is pressed hard | Check by ear, with the real TTS voice |
| The avatar looks like a cartoon | The checkpoint and the fallback (2.5) |
| Over-acting: frequent sighs, long answers, a Patient that sounds more severe than the Case [75] | Findings first (2.3). A few behaviour sounds per interview. A cap on words per turn. The severity check (2.8) |
| Wrong signal values teach the wrong thing | A mentor checks the findings-to-voice table and the avatar values once, in code, not Case by Case |
| The live Patient depends on a branch that is not merged | Our working branch is cut from `ground-truth` (2.12), and takes in that branch's later changes as they come |
| Two case formats drift apart: the scorer's YAML and the branch's JSON | The JSON is the source. The branch exports the YAML from it |
| The LiveKit Agents framework cannot share the kit's environment (1.7) | Build on the kit's loop, or give the framework its own environment |
| Breadth. The brief says to pick one direction | Voice is the centre. Case data is its foundation, the avatar is capped at four signals in a Case, and the Report and the form check are reused as they are |
| The practice priorities, and the steps after the Interview that the brief does not judge, take hours from the conversation | Build in the decided order. Keep the steps after the Interview thin and on the branch's form (2.11) |
| A confused or agitated Patient contradicts itself, or is over-acted | Wrong answers are written into the Case as facts. Severity moves only within the Case's bounds. A mentor reviews both (2.11) |

## 5. Open questions

For the team:

- Is direction 01 the centre (decision 5)?
- Who owns the turn-taking controller, the speech form, the case content and the avatar?
- Which services do the event's tokens cover, and which credentials can each machine use?
- When is the deadline?
- English, German, or both? The Backchannel vocabulary, speech recognition and TTS depend on it. trainr is English only.
- How many of the practice priorities fit the weekend? Our estimate was depression and mania in depth (2.6).

Decided since the last version, and no longer open: how the case format is extended, where the disposition decision is judged, and where the work happens (2.12).

For the mentors, in one sitting with the review the branch still needs (its thresholds, its lay questions and case 001):

- Is a feedback coach judged on the same four criteria?
- With a depressed patient, how often does something seen, rather than heard, change the assessment?
- Is Jordan (F32.1, with no lack of drive) audibly slowed, or only quiet and hesitant? Under which finding should slowing of speech and movement be recorded?
- Are the starting values of the findings-to-voice table (2.3) and the avatar's signals (2.5) right?
- Is the portrayal of mania fair?
- What do real patients do when they are lectured, interrupted, or given time? Ten such rules would do.
- For a given Case, which disposition decisions are defensible, and on which reasons?
- How does a delirious patient answer questions about time and place, and how quickly does that change?

## 6. Where we changed our minds

- **Direction 03 first, then the live Patient.** trainr already is a feedback coach, so 03 looked like a head start. The judging criteria reversed that: none of them scores feedback, and a scripted Patient fails all four.
- **No avatar, then a small one.** The objections were the delay that lip-sync adds, API avatars that nod and smile whatever the Case says, and hand-made faces that look wrong. None of them applies to a figure without lip-sync that shows a few slow signals.
- **Mania out, then second.** It was first listed as a risk for the demo, because it is hard to portray and can feed stigma. It became the second disorder because its core signs are audible and it contrasts with depression. The risk remains, which is why a mentor reviews it.
- **"Nearly half of the mental status examination is visual."** An earlier working note of ours said so. It overstates the share (1.5).
- **Our own list of case data, then the branch's format.** The first version of this note listed the data a Patient needs as if it had to be written. Most of it exists on the `ground-truth` branch, so the list became a comparison with that branch (2.7).
- **A voice set per Patient, then a voice computed from findings.** The first version gave each personality its own numbers. Read against the branch, that lets the voice show what the Case does not contain. The numbers now follow from the findings (2.3).
- **A list of disorders, then what the Student practises.** We chose disorders by what the Patient can show. The practice priorities were then chosen by what students cannot practise elsewhere. That brought back two things we had left out, the confused patient with delirium or withdrawal and the guarded psychosis Case, and it took alcohol use as a Case of its own off the list (2.11).
- **Questions for the branch's owner, then decisions of our own.** Earlier versions of this note left changes to the case format to the owner of the `ground-truth` branch. We work on that branch ourselves, so those questions are ours. We answered them the same day (2.12).
