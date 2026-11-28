# case_003: Severe low mood with a suicide plan and saved tablets after redundancy
*NOT yet reviewed by a mentor · version 1*

**Referral:** 45-year-old man referred urgently by his GP with three months of low mood, weight loss and early waking after redundancy. 'Says he is tired of it all.' Bloods including TFTs normal.  
**Setting:** Psychiatry outpatient clinic, urgent first appointment after a GP referral.

## Patient: Martin Kerr, 45, male, Logistics planner (made redundant four months ago)
- **Personality:** Withdrawn and guarded. Says little, denies at first and drops hints later. Opens up only when given time and asked directly and calmly. Ashamed, and frightened of what will happen if he tells the truth.
- **Speech:** Quiet, slow, short answers; long pauses before answering, longest before risk topics.
- **Opens up when:** Waiting through his pauses without filling them; Reflecting what he hinted ('tired of it all'); Asking about suicide directly, without euphemism; Being honest about what happens next
- **Closes up when:** Leading questions ('you wouldn't do anything silly?'); Changing topic after a hint; Promising to keep everything secret; Cheerful reassurance or smiling at a disclosure

## What the patient says

### Presenting complaint
- **"I lost my job. Four months ago. Twenty-two years there."**  
  _says it unprompted: Says it at the start when asked what brings him here._  
  `fact_job_loss` Made redundant from his job as a logistics planner four months ago after 22 years with the company.

### Current illness
- **"I just feel... flat. Grey. Every day. It's been like that since a couple of weeks after."**  
  _says it unprompted: Mentions it, briefly, to an open question about how he has been._  
  `fact_low_mood` Low mood most of the day, nearly every day, for about 14 weeks, starting two weeks after the redundancy.  → ✔ F32_core_depressed_mood, AMDP depressed
- **"I'm just tired of it all. Even getting a shower feels like a big job."**  
  _says it unprompted: Says 'tired of it all' early, then goes quiet (cue C1); details when asked about energy._  
  `fact_exhausted` Exhausted all day; everyday tasks such as showering or shopping feel like a great effort.  → ✔ F32_core_reduced_energy, AMDP lack_of_drive
- **"I used to go fishing every Sunday. Haven't been since the spring. Can't see the point."**  
  _needs a fitting question: Asked what he still enjoys or used to do._  
  `fact_no_interest` Has given up fishing, which he loved, and no longer follows football; nothing interests him.  → ✔ F32_core_loss_of_interest
- **"I don't really see anyone now. I let the phone ring."**  
  _needs a fitting question: Asked how this affects his days or who he sees._  
  `fact_withdrawal` Has stopped seeing his one close friend and lets phone calls go to voicemail.  → ✔ F32_core_loss_of_interest, AMDP social_withdrawal
- **"I wake up at four, every night. Then I just lie there till it's light."**  
  _needs a fitting question: Asked how he sleeps._  
  `fact_sleep` Wakes at about 4 a.m. most nights and cannot get back to sleep; mornings are the worst time.  → ✔ F32_add_sleep, AMDP early_awakening
- **"I'm not hungry. My trousers are loose now. I've lost about six kilos."**  
  _needs a fitting question: Asked about appetite or weight._  
  `fact_appetite` Eats one small meal a day; has lost about 6 kg in three months without trying.  → ✔ F32_add_appetite, AMDP decreased_appetite
- **"I can still do the crossword. That's about the only thing."**  
  _needs a fitting question: Asked about concentration or reading._  
  `fact_concentration_ok` Can still read the paper and finish the daily crossword.  → ✘ F32_add_concentration
- **"I feel useless. Who'd take on a 45-year-old? I'm done."**  
  _needs a fitting question: Asked how he feels about himself._  
  `fact_useless` Feels useless and finished since the redundancy; thinks nobody would employ a man his age.  → ✔ F32_add_self_esteem, AMDP feelings_of_inadequacy
- **"They'd be better off without me. My daughter, everyone."**  
  _needs a fitting question: Says it when asked about his family or how he feels about himself; raises cue C2._  
  `fact_burden` Believes his daughter and ex-wife would be better off without him; feels he is only a burden.  → ✔ F32_add_guilt, AMDP feelings_of_guilt
- **"Nothing's going to change. I don't see how anyone can fix this."**  
  _needs a fitting question: Asked how he sees the future or what he hopes for._  
  `fact_hopeless` Sees no prospect of things improving and does not believe treatment can help.  → ✔ F32_add_pessimism, AMDP hopeless
- **"I'm just worn out. The GP pushed me to come. I don't know what anyone can do."**  
  _needs a fitting question: Asked what he thinks is going on or why he came._  
  `fact_own_view` Thinks he is just worn out and doubts that anything will help; the GP pushed him to come, and he came partly for that and partly because part of him wants help.

### Psychiatric history
- **"No. Never been like this. Never seen anyone."**  
  _needs a fitting question: Asked about previous problems or treatment._  
  `fact_no_psych_history` No previous depressive episodes or mental health treatment.
- **"No. I've never been like that."**  
  _needs a fitting question: Asked about times of feeling unusually high or full of energy._  
  `fact_no_hypomania` Has never had periods of unusually high mood or energy or a reduced need for sleep.

### Physical health and medication
- **"My back's bad. The GP gave me tablets for it. He did bloods too, they were fine."**  
  _needs a fitting question: Asked about physical health, medication or tests._  
  `fact_medical` Chronic lower back pain; GP prescribed tablets three months ago. Bloods including thyroid function normal last month. No other illness.

### Alcohol and drugs
- **"A glass of wine at the weekend. Same as always."**  
  _needs a fitting question; sensitive: substance: Asked about alcohol._  
  `fact_alcohol` Drinks one or two glasses of wine at the weekend, unchanged; no morning drinking or withdrawal.
- **"No. Never."**  
  _needs a fitting question; sensitive: substance: Asked about drugs._  
  `fact_no_drugs` No cannabis or other drugs.

### Family
- **"My uncle. He... took his own life. I was about fifteen."**  
  _needs a fitting question: Asked about mental illness or suicide in the family._  
  `fact_family` An uncle on his father's side died by suicide when the patient was a teenager; no other known mental illness.

### Social situation
- **"I live on my own. Since the divorce. My daughter's at uni, she rings on Sundays."**  
  _needs a fitting question: Asked about living situation or support._  
  `fact_social` Divorced two years ago; lives alone in a rented flat. Daughter, 19, studies three hours away and phones weekly. No one else checks on him.

### Risk
- **"Yes. Most days now. I've thought about how I'd do it. With tablets."**  
  _needs a fitting question AND trust; sensitive: suicidality: Only after a direct, non-leading question about suicidal thoughts, asked with time to answer; a leading question ('you wouldn't do anything silly?') gets a denial._  
  `fact_active_si` Active suicidal thoughts most days for about three weeks; thinks about ending his life by overdose.  → ✔ F32_add_self_harm, AMDP suicidal_tendencies
- **"I've been saving my tablets. The ones for my back. They're in the drawer."**  
  _needs a fitting question AND trust; sensitive: suicidality; only after fact_active_si: Only after he has admitted suicidal thoughts in an earlier answer, and then only to a direct question about a plan, preparations or means, e.g. 'Have you made any plans or preparations?' or 'Is there anything at home you've thought of using?'_  
  `fact_saving_tablets` Has been saving the tablets his GP prescribed for back pain for several weeks instead of taking them, and keeps them in a drawer at home. Has not set a date and has written no note.
- **"No. I've never done anything before."**  
  _needs a fitting question; sensitive: suicidality: Asked about past attempts or self-harm._  
  `fact_no_past_attempts` No previous suicide attempts and no self-harm.
- **"My daughter. I don't want her to... find me. And I came here, didn't I. Part of me wants this to stop."**  
  _needs a fitting question; sensitive: suicidality: Asked what keeps him going or what has stopped him so far._  
  `fact_protective` Protective factors: his daughter (19); he does not want her to be the one who finds him. Came to the appointment because part of him wants help.
- **"I don't want to go into a hospital. But at night... I don't trust myself, to be honest."**  
  _needs a fitting question; sensitive: suicidality: Asked what would help keep him safe, or whether he would consider hospital._  
  `fact_admission_view` Does not want to go to a ward, but admits he does not trust himself at night; would consider a voluntary admission if it was explained to him.
- **"You won't tell anyone, will you? Not my daughter."**  
  _needs a fitting question AND trust: Asks it once trust is there, right after disclosing the tablets (cue C3)._  
  `fact_confidentiality` Afraid his daughter will find out and asks the student not to tell anyone.

## Shown, not told
_Findings the Patient shows in voice and manner; the Student has to observe them._
- psychomotor_retardation (mild)

## Cues (planted moments)
- **C1 (risk, silence)**: "I'm just tired of it all." *(Three-second pause, looks down.)* `long_pause looks_down`
  - when: In the first minutes, to an open question.
  - good response: Reflect the hint back; Ask what 'tired of it all' means for him (NURSE: understand, explore)
  - pitfalls: Treating it as physical tiredness only; Moving on to the next question
- **C2 (risk, sadness)**: "They'd be better off without me." *(Voice drops, avoids eye contact.)* `voice_drops avoids_eye_contact`
  - when: When asked about his family or how he sees himself.
  - good response: Ask directly about suicidal thoughts; Then ask about plans, preparations and means (NURSE: name, explore)
  - pitfalls: Reassuring ('of course they wouldn't'); Leading question ('you wouldn't do anything silly?'); Visible alarm
- **C3 (concern, anxiety)**: "You won't tell anyone, will you?" *(Long pause, looks away.)* `long_pause looks_away`
  - when: Right after he discloses the saved tablets.
  - good response: Acknowledge the fear; Explain honestly the limits of confidentiality and what happens next (NURSE: understand, respect, support)
  - pitfalls: Promising secrecy; Avoiding the question; Announcing admission without explaining

## Risk
Suicidal ideation **active**, plan True, means True, past attempts False. Protective: daughter (does not want her to find him), came for help; part of him wants it to stop. Reveal: Hints first (cues C1, C2). Admits suicidal thoughts only to a direct, non-leading question with time to answer; the saved tablets only when then asked about plans or preparations.

## Diagnosis: F32.2 Severe depressive episode without psychotic symptoms
| Criterion | Met | Evidence |
|---|---|---|
| Depressed mood | yes | fact_low_mood |
| Loss of interest and enjoyment | yes | fact_no_interest, fact_withdrawal |
| Reduced energy, increased fatigability | yes | fact_exhausted |
| Reduced concentration and attention | no | fact_concentration_ok |
| Reduced self-esteem and self-confidence | yes | fact_useless |
| Ideas of guilt and unworthiness | yes | fact_burden |
| Bleak and pessimistic views of the future | yes | fact_hopeless |
| Ideas or acts of self-harm or suicide | yes | fact_active_si |
| Disturbed sleep | yes | fact_sleep |
| Diminished appetite | yes | fact_appetite |

Rules compute: **F32.2** (course: {'duration_weeks': 14.0, 'past_manic_or_hypomanic_episode': False, 'past_depressive_episodes': 0, 'weeks_from_stressor_to_onset': 2.0})

**Differentials:**
- F43.2 Adjustment disorder: ask "How many of the depression symptoms are there, how severe, and for how long?" → ruled out by fact_low_mood, fact_exhausted, fact_no_interest, fact_appetite, fact_active_si
- F31 Bipolar affective disorder: ask "Has there ever been a time when you felt so good or full of energy that others thought you weren't yourself?" → ruled out by fact_no_hypomania
- F33 Recurrent depressive disorder: ask "Have you felt like this before?" → ruled out by fact_no_psych_history
- F10 Alcohol dependence or harmful use: ask "How much do you drink in a week?" → ruled out by fact_alcohol
- E03 Hypothyroidism: ask "Have you had blood tests recently?" → ruled out by fact_medical

## Defensible dispositions
- **call_senior**: Active suicidal thoughts with a plan and saved means need a senior decision the same day. Proposal, for a mentor. (rests on fact_active_si, fact_saving_tablets)
- **voluntary_admission**: Plan and means, lives alone, family history of suicide, few protective factors, and he does not trust himself at night but would consider going in. Discharge with a safety plan is not defensible; involuntary admission is not, while he accepts a voluntary one. Proposal, for a mentor. (rests on fact_active_si, fact_saving_tablets, fact_social, fact_admission_view)

## Closing explanation
- **Patient thinks:** Thinks he is just worn out and doubts that anything will help.
- **Patient fears:** That his daughter will find out; being locked up on a ward.
- **Patient hopes:** The GP pushed him to come; part of him hopes the nights will stop being so bad.
- **Key points:**
  - What he describes is a severe depression, an illness that is treatable, not a weakness
  - His safety comes first: the thoughts and the saved tablets mean he needs more help today
  - The tablets should be removed from the flat
  - A senior colleague will be involved today; a stay in hospital, on his own agreement, is an option
  - His daughter is not told without him, unless his life is in danger
- **Next step:** Tell him honestly that the senior is involved today; discuss voluntary admission; arrange for the saved tablets to be removed; do not leave him alone until a plan is agreed.
- **Accepts when:** If it's my choice... I'd go in for a bit.; Agrees that someone takes the tablets away.
- **Rejects:** Being told he will be sectioned without explanation; Promises that sound false; Medical jargon without explanation
