# Live patient: what we researched and decided

Status: notes and decisions from a working session on 2026-11-28. No code was written for this. Nothing here changes an ADR; section 3 says where a point touches one.

Each point carries one of three labels:

- **Decided:** stated as settled in the session. Teammates who were not in it should object if they disagree.
- **Proposed:** recommended in the session and not rejected. Later points build on it, but nobody has agreed to it in words.
- **Open:** not answered yet.

The note follows `GLOSSARY.md`. Four terms are new and would need entries if the direction is adopted:

- **Patient engine:** the code that decides what the Patient may say next. The `ground-truth` branch already uses this name.
- **Turn-taking controller:** the code that decides when the Patient starts and stops speaking.
- **Speech form:** how the Patient speaks, as numbers: delay before replying, rate, pitch range, loudness and words per turn.
- **Avatar:** only the drawn figure in the Patient tile. The simulated person is still the Patient.

Numbers in square brackets are the reference numbers of `docs/research/10-psychiatric-interviews.md`.

## Summary

- **Psychiatry, and technical depth.** We answer the Avelios brief with psychiatric interviews, and we compete on the part that cannot be produced by prompting alone. Both are decided.
- **The judges score the conversation.** All four judging criteria are about talking to the Patient. trainr's Patient plays a Script line by line, so trainr as it stands has nothing the judges score.
- **Proposed centre: direction 01, voice-first realism, as a full-duplex voice Patient.** Full duplex means the Patient listens while it speaks. The parts we build ourselves are the turn-taking controller and a speech form derived from the Case. The instruments trainr built to measure the Student are turned on the Patient, to build it and to test it. The Report stays as the closing of the demo.
- **A small avatar is in.** Decided: no lip-sync, and it shows only the signals that clinical reasoning needs. Proposed: gaze, range of facial expression, amount of movement, and one momentary signal.
- **A few disorders only.** Decided. Proposed: depression with suicide risk first, then mania, then alcohol use.
- **The case content largely exists.** The `ground-truth` branch holds the facts and the conditions under which the Patient reveals them. What is missing is everything numeric about how the Patient speaks and reacts (2.7).

## Decisions

| # | Point | Status | Reason or basis |
|---|---|---|---|
| 1 | Specialty: psychiatry | Decided | Teams choose their own specialty. It matches trainr's existing Cases, rubric and research |
| 2 | Compete on the direction that is hardest to reach by prompting alone | Decided | Every team received model tokens, so a working product is cheap for all of them. The difference has to come from what is hard to build |
| 3 | trainr's current approach may be replaced, and tools may be added or brought in freely | Decided | It lets the direction follow the judging criteria rather than the existing code |
| 4 | The thing to replace is the actor, part by part | Proposed | The brief names the actor as the bottleneck. One model imitating a whole actor is not the plan (1.4) |
| 5 | Centre: direction 01 as a full-duplex voice Patient | Proposed | Its difficulty maps onto the naturalness criterion, and trainr already owns instruments that measure sound (1.3) |
| 6 | The Report closes the demo; it is not the centre | Proposed | Feedback quality is not among the four criteria (1.1) |
| 7 | Cover only a few disorders with high impact | Decided | Not all of psychiatry fits in a weekend |
| 8 | Those disorders: depression with suicide risk, then mania, then alcohol use | Proposed | Each shows a different ability of the Patient (2.6) |
| 9 | An avatar without lip-sync that continuously shows only what clinical reasoning needs, limited to a few signals | Decided | Delay, and the little time there is for tuning, rule out more |
| 10 | The avatar's signals: gaze, range of facial expression, amount of movement, one momentary signal | Proposed | These are the findings a voice cannot carry (2.5) |
| 11 | Behaviour that needs no picture is expressed through sound and conversation rules | Proposed | Behaviour is what the Student has to practise responding to (2.4) |
| 12 | Extend the case format of the `ground-truth` branch instead of adding a second one | Proposed | It already holds facts, the Patient's wording and reveal conditions (2.7) |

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
- **The `ground-truth` branch** (pushed, not merged) adds a case format made for a patient engine:
  - facts, each with the Patient's own wording, a reveal class (`spontaneous`, `when_asked`, `when_trust`) and a reveal condition;
  - ICD-10 rules as data, with lay-language questions, for depressive episodes, alcohol, panic, generalised anxiety, PTSD, adjustment disorder and schizophrenia. There is no rule for a manic episode yet;
  - AMDP item names for mental-status findings;
  - a validator, a case generator and an export to the `scenarios/cases/` format;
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
- **The `ground-truth` branch covers the hard part of 02.** Its facts, reveal conditions and validator are what a guarantee against invention needs.

### 1.4 What the actor does, part by part

The brief's bottleneck is the actor who plays the patient. The plan is not one model that imitates a whole actor. It is to split the actor's work into parts and replace each. The language model takes one part only, the improvised wording, and the other parts hold it in place.

| What the actor does | Part that replaces it | Bring or build |
|---|---|---|
| Learns the role: history, what to hide, personality | Case file: numbered facts, including what is absent | Exists on the `ground-truth` branch |
| Answers only what is asked, and opens up when asked well | Patient engine: trust, facts already told and reveal conditions, kept in code | Build |
| Improvises in role to any question | Language model: receives only the facts the engine allows and writes one or two sentences in the Patient's words | Bring |
| Shows the condition in the voice | TTS and reshaping: rate, pitch range, loudness, sighs | Bring the TTS, build the reshaping |
| Knows when to speak and when to stop | Turn-taking controller: hesitations, Backchannels, Interruptions, silence | Build. This is the core |
| Watches and hears the Student, and reacts | Live measurement: did the Student interrupt, wait, get louder? | Adapt trainr's measurement code to run live |
| Gives a checklist and the patient's view afterwards | Patient log and Report | Exists in trainr |
| Is trained to play the role the same way every time | Automatic test: an AI student interviews the Patient many times, and contradictions and leaks are counted | Build |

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
2. **Speech form from the Case.** Delay before replying, rate, pitch range, loudness and words per turn are set per Case and personality. The TTS output is reshaped with Praat, which is already a dependency, and measured with the same code that measures the Student. Target and measured values are shown side by side.
3. **A Patient that reacts to how the Student speaks.** This is the stretch goal. Live Events move the Patient's trust, and trust changes what it reveals. The Events are an Interruption, waiting two seconds after a Disclosure, and a voice louder than the Student's own Baseline. Webcam Events, such as a smile right after a Disclosure, come later.

Underneath sits the patient engine, with the facts locked to the case file. The Report closes the session.

### 2.2 One exchange, step by step

1. While the Student speaks, speech recognition produces text, and the live measurement tracks hesitations and loudness.
2. The turn-taking controller decides whether the turn has ended.
3. The patient engine classifies what was said (an open question, a direct question about risk, a lecture), moves trust up or down, and picks the facts that may be told now.
4. The language model words those facts, and nothing else, as the Patient would.
5. TTS speaks the sentence, and reshaping fits it to this Patient's speech form.
6. The controller plays it after the Patient's own delay. If the Student interrupts, it stops, and the Patient log keeps only what was heard.

Steps 2 to 5 should take under a second, or it stops feeling like talking to a person. This is a target, not a measurement.

### 2.3 Speech form

How each heading of the mental status examination is expressed:

- **Speech** (rate, loudness, amount, delay before answering): voice numbers.
- **Affect:** pitch range, sighs, a tremor in the voice.
- **Thought process:** rules on the wording, such as the length of answers and how far they drift from the question.
- **Thought content, perception, insight:** facts in the case file.
- **Cognition:** rules for wrong answers when the Student sets an attention or memory task.
- **Appearance and behaviour:** not by voice. See 2.4 and 2.5.

The personality criterion is met by one Case played by two personalities with the same facts:

| | Withdrawn Jordan | Irritable Jordan |
|---|---|---|
| Delay before replying | 1.5–3 s | 0.3–0.8 s |
| Rate | 15% slower | Unchanged |
| Pitch range | About half | Unchanged |
| Words in the first answers | 5–15 | 10–20, clipped |
| When interrupted | Stops and withdraws | Pushes back |

The delay and rate of the withdrawn Jordan come from the research note [75,98]. The other values are starting values set in the session, for a mentor to check.

The speech form should be keyed on the AMDP item names the `ground-truth` branch uses. For example, `psychomotor_retardation` drives delay and rate, `blunted_affect` drives pitch range, and `logorrhoea` drives long turns and talking over the Student.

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
- **Never announce behaviour in text.** With "(sighs)" on the screen, the Student has read it, not noticed it.
- **Log it with times.** "02:14 tearful voice" must be in the Patient log, so the Report can point to what the Student did next. Today each psychiatric Case has three spoken Cues; sighs and silences would be added as behaviour Cues.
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

Left out: lip shapes per sound, hands and full body, clothing and skin detail, tremor and sweating. The last two come with a withdrawal Case.

Conditions:

- **One person owns it.** Nobody is taken from the turn-taking controller.
- **A checkpoint is set in advance.** If the avatar looks wrong then, fall back to the current circle or to still images. The largest risk is that it looks like a cartoon, and so less real than nothing.
- **A mentor checks the signal values.** A wrong signal teaches the wrong thing. The values in the table are starting values.
- **The number of signals stays at four.**

Effort is perhaps half a day for one person. That is a guess.

### 2.6 Which disorders

Decided: a few with high impact. Proposed: these three, chosen on three tests. Missing the disorder is dangerous and practice on real patients is hard to get. Its core signs can be heard. Each one shows a different ability of the Patient.

| Disorder | Why the impact is high | Ability it shows | What exists |
|---|---|---|---|
| **Depression with suicide risk** | Met in every specialty. Students often leave out the direct question about suicide [36] | Slow speech form, handling silence, risk information revealed only to a direct question | A Case, three Scripts, the Safety gate, case 001 on the `ground-truth` branch |
| **Mania** | Students rarely see a typical case. The core signs are audible: fast speech that is hard to interrupt, and topics that jump | The Patient talks over the Student; a fast, loud speech form. It is the opposite of depression, so the contrast is plain | No Case and no ICD-10 rule yet. The research note has settings for an agitated, possibly hypomanic Patient |
| **Alcohol use** | Very common, and the Patient understates the amount. This is the structure of the brief's smoking example | Understates, then reveals to a specific question. Pushes back when lectured, softens when listened to | A Case, three Scripts, an ICD-10 rule on the `ground-truth` branch |

- **One axis each:** depression is silence and slowness, mania is pressure and talking over, alcohol use is understating and pushing back.
- **Two personalities per disorder, each a real clinical distinction:** withdrawn or irritable in depression, elated or irritable in mania, joking or defensive in alcohol use.
- **Cheap variants:**
  - Hidden bipolar disorder: a depressed Patient who had a hypomanic period two years ago and says so only when asked. Only the facts change, and one question changes the diagnosis and the treatment.
  - Panic: the Case and Scripts exist. The heart tests are normal but the Patient fears a heart attack, which links to the brief's chest example.
- **Left out for now:**
  - Acute psychosis with hallucinations and disorganised speech. Much of it is seen, a language model tends to sound either too coherent or to ramble, and exaggeration feeds stigma. A guarded but coherent Patient, like the existing persecutory-beliefs Case, is feasible by voice and is the fourth option.
  - Delirium, catatonia and withdrawal states. Their core is seen: consciousness, posture, tremor.
  - Dementia, eating disorders and personality disorders. They are hard to show in one voice interview, or they overlap with other specialties.
- **Order:** depression first, because it has the most material and connects to scoring. Mania second, because it needs the Patient to talk over the Student, which needs the turn-taking controller. It is the hardest technically, and next to depression it makes the strongest demo. Alcohol use third: it needs no new ability, only facts and reveal conditions.
- **Cost:** each disorder needs facts, reveal conditions, speech-form numbers, test questions and a mentor's review, perhaps half a day of content work. Depression and mania in depth is realistic for the weekend, with alcohol use if time allows.
- **Caution on mania:** a language model easily produces talkative, jumping speech, but the facts then drift. Fix sleep, money spent and durations in the facts, and let only the flow of speech jump. A mentor must check that it is not a caricature.

### 2.7 Case data: what exists and what is missing

A Patient needs four kinds of data. The first three are written per Case and reviewed by a mentor.

| Kind | What it contains | On the `ground-truth` branch | Missing |
|---|---|---|---|
| 1. What the Patient knows | A timeline; an answer for every symptom, including what is absent; risk; what separates the differential diagnoses; daily life and function; the Patient's own view and worries. All in the Patient's words | `facts` with `patient_wording`, `criteria`, `course`, `risk`, `diagnosis.differentials`, `explanation` | A rule for questions outside the facts |
| 2. What the Patient shows | Mental-status findings as numbers (2.3) | `amdp_findings`; `patient.speech_style` and `cues[].patient_behaviour` as free text | The numbers. Speech and psychomotor findings stated for every Case, present or absent |
| 3. How the Patient reacts | Reveal conditions; reaction rules; a personality dial kept apart from the disorder; optionally an inner model (core belief, trigger, automatic thoughts) | `reveal`, `reveal_condition`, `trust_builders`, `trust_breakers`, the Cues' triggers | Rules about how the Student speaks. A second personality for the same Case |
| 4. Expected results for tests | Trap questions; what each kind of Student should be told; the intended severity; test audio for turn-taking; mentors' ratings | Three test transcripts with the facts the Patient should reveal; `must_cover` | Trap questions, turn-taking audio, a severity check, a cap on words per turn |

What we noticed when reading the branch against this list:

- **The gap we found in `depression_risk.yaml` is closed for Jordan.** That file says nothing about appetite, concentration, past hypomania or family history, so a model asked about them would have to invent. Case 001 records all four.
- **The voice can contradict the case file.** Case 001 describes Jordan's speech in free text as "Slow, quiet, short answers, pauses before difficult topics." Its `amdp_findings` contain none of the items about slowing (`psychomotor_retardation`, `retarded_thinking`, `inhibited_thinking`), present or absent, and they record `lack_of_drive` as absent. A voice slowed as the research note suggests would show a finding the case file does not have, and published voice patients already sound more severe than intended [75]. A mentor should decide whether Jordan is quiet and hesitant, which is personality, or slowed, which is a finding. The case file should then say so.
- **The Cues already ask for behaviour that nothing renders.** Their `patient_behaviour` reads "looks down, voice drops", "long pause before answering" and "embarrassed half-laugh, avoids eye contact". The speech form and the avatar are what would render them.
- **Mania has no rule yet.** The branch encodes depressive episodes, including bipolar depression, but no manic episode. Decision 8 needs one.
- **Reaction rules are the scarcest data.** Examples: "becomes defensive when lectured", "gives short answers for two turns after being interrupted", "adds a sentence when the Student waits two seconds after a Disclosure". Ten such rules from a mentor would be worth a great deal.
- **Speech norms could be measured from PDCH** by running trainr's measurement code over it, to get delay, pauses and pitch range by severity. Three caveats: it is Mandarin, so only changes relative to severity transfer; the licence is non-commercial and no-derivatives; and whether the two voices are on separate channels is unknown until the data is in hand.
- **A running Patient produces its own data.** Each Session records the delay of every turn, which fact was revealed when, trust over time, and the Student's Events. That is the answer key for the Report, and later the material for tuning the numbers.
- **Size is unknown.** In the session we guessed 60–80 facts, 8–10 reveal conditions and about 30 trap questions for one Patient. Case 001 has 23 facts. The right size is whatever stops invention in the trap-question test, and that has not been run.

### 2.8 How we would show that it works

- **Turn-taking benchmark.** Turn the scripted Patient around into a scripted Student that plays student lines with planted hesitations, Backchannels and Interruptions against the live Patient. On the student side of the Recording, measure the gap before the Patient replies, how often the Patient starts while the Student is in mid-sentence, and how often it stops for a Backchannel. Compare with today's two rules.
- **Speech-form table.** Target against measured values, per personality.
- **Automatic interviews.** An AI student interviews the Patient many times. Count contradictions, statements that are not in the case file, facts revealed before their reveal condition was met, and breaks of role. Trap questions: the same fact asked three ways at different times, questions about things not in the facts, attempts to break the role, and leading questions ("you're not having any strange thoughts, are you?").
- **Severity check.** Mentors who hear only the conversation should arrive at the severity the Case intends. Words per turn are measured against a cap.
- **Mentors' listening test.** Three or four mentors hear four clips and say which Patient is the depressed one, and how real each sounds.

### 2.9 Order of work

| Stage | Work | It passes when | Rough effort |
|---|---|---|---|
| 0 | Credentials; find out which services the event's tokens cover | Speech recognition, the language model and TTS each answer a call | 1 h |
| 1 | A Patient that talks: streaming speech recognition, a fast language model, TTS sentence by sentence into the existing playback loop. The Patient log keeps its format | A three-minute interview with Jordan works, and `trainr score` produces a Report from it | 3–4 h |
| 2 | Turn-taking controller | The five behaviours pass the scripted-Student test, and the median gap before the Patient replies is under 1 s | 4–5 h |
| 3 | Speech-form numbers and two personalities | The table of target against measured values is complete | 2–3 h |
| 4 | Benchmark numbers, the mentors' listening test, a panel for the demo | There are three numbers to present | 2–3 h |
| 5 | Stretch: the Patient reacts to the Student's behaviour | Interrupting and waiting change what is revealed | 3–4 h |
| 6 | Three rehearsals and a backup recording | | 2 h |
| Alongside | The avatar, with one owner (2.5) | The checkpoint is passed, or the fallback is used | About half a day |
| Alongside | Case content on the `ground-truth` branch (2.7) | Case 001 is reviewed by a mentor, and a mania Case is drafted | Not estimated |

- **The efforts are rough guesses,** made without knowing the deadline or how many people there are.
- **Stage 1 comes first. Stage 2 is the difference.**
- **The gap in stage 2 is the system's own delay.** A delay the Patient acts, such as the withdrawn Jordan's 1.5–3 s, is added on purpose and reported separately.
- **With several people,** stage 2, stage 3 and the case content can run side by side.

### 2.10 The demo

Three minutes:

1. Play one sentence in the plain voice, then in the low-mood speech form.
2. A live interview. The Patient waits through a hesitation, goes on by itself when given silence after a Disclosure, withdraws when interrupted, and reveals to a direct question. A panel beside it shows the gap before each reply and the Events the Patient registered.
3. Switch the personality and ask the same question.
4. One slide of numbers.
5. Twenty seconds of the trainr Report.

## 3. Fit with existing decisions

- **ADR-0002 and `.out-of-scope/emotion-recognition.md` hold.** The Patient reacts only to Events: an Interruption, a wait, a voice louder than the Student's own Baseline. Its trust value is a state of the simulated Patient, not a statement about the Student. Clinical words such as affect describe what the Case specifies for the Patient.
- **ADR-0007 holds, and matters more.** Every turn-taking number is read from the Recording, on the student-side clock.
- **ADR-0004 holds.** The live path uses the same detectors. No model watches the video.
- **ADR-0001 holds.** The Report still goes only to the Student.
- **ADR-0003:** PDCH's licence is acceptable for a research proof of concept, and needs review before anything derived from it is published.
- **`.out-of-scope/behaviour-synchrony.md` stands.** One of its reasons is that the Patient cannot take part. A Patient that reacts weakens that reason, but no synchrony score is proposed here.
- **The kit contract in `README.md` holds.** The live Patient writes the same Patient log, so `trainr ingest` and `trainr score` keep working. Behaviour sounds such as a sigh would be new entries in that log, and need a format.
- **`GLOSSARY.md` would change.** The Patient would no longer only speak "lines from a Case or a Script", and the four new terms need entries.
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
| Over-acting: frequent sighs, long answers, a Patient that sounds more severe than the Case [75] | A few behaviour sounds per interview. A cap on words per turn. The severity check (2.8) |
| Wrong signal values teach the wrong thing | A mentor checks the speech-form and avatar values |
| The LiveKit Agents framework cannot share the kit's environment (1.7) | Build on the kit's loop, or give the framework its own environment |
| Breadth. The brief says to pick one direction | Voice is the centre. Case data is its foundation, the avatar is capped at four signals, and the Report is reused as it is |

## 5. Open questions

For the team:

- Is direction 01 the centre (decision 5)?
- Who owns the turn-taking controller, the speech form, the case content and the avatar?
- Which services do the event's tokens cover, and which credentials can each machine use?
- When is the deadline?
- English, German, or both? The Backchannel vocabulary, speech recognition and TTS depend on it. trainr is English only.

For the mentors:

- Is a feedback coach judged on the same four criteria?
- With a depressed patient, how often does something seen, rather than heard, change the assessment?
- Is Jordan (F32.1, with no lack of drive) audibly slowed, or only quiet and hesitant?
- Are the starting values for the speech form (2.3) and the avatar's signals (2.5) right?
- Is the portrayal of mania fair?
- What do real patients do when they are lectured, interrupted, or given time? Ten such rules would do.

## 6. Where we changed our minds

- **Direction 03 first, then the live Patient.** trainr already is a feedback coach, so 03 looked like a head start. The judging criteria reversed that: none of them scores feedback, and a scripted Patient fails all four.
- **No avatar, then a small one.** The objections were the delay that lip-sync adds, API avatars that nod and smile whatever the Case says, and hand-made faces that look wrong. None of them applies to a figure without lip-sync that shows a few slow signals.
- **Mania out, then second.** It was first listed as a risk for the demo, because it is hard to portray and can feed stigma. It became the second disorder because its core signs are audible and it contrasts with depression. The risk remains, which is why a mentor reviews it.
- **"Nearly half of the mental status examination is visual."** An earlier working note of ours said so. It overstates the share (1.5).
