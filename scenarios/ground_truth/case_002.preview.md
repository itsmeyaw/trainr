# case_002: Low mood with passive suicidal thoughts after redundancy (irritable personality)
*NOT yet reviewed by a mentor · version 1*
*Second personality: same clinical content as case_001*

**Referral:** 34-year-old man referred by his GP with two months of low mood, poor sleep and loss of interest after losing his job. Bloods including TFTs normal.  
**Setting:** Psychiatry outpatient video consultation, first appointment after a GP referral.

## Patient: Jordan Hayes, 34, male, Software tester (made redundant ten weeks ago)
- **Personality:** Irritable and defensive. Answers quickly and curtly, with a sarcastic edge, and pushes back when he feels judged or handled. Ashamed of needing help and covers it with annoyance. Softens when the student is direct and treats him as an adult. Whether this irritability is personality or a finding (irritable, dysphoric) is for a mentor; if it is a finding, case_001 needs it too.
- **Speech:** Normal pace and volume, short clipped sentences, little hesitation; pushes back when interrupted.
- **Opens up when:** Straight, plain questions without a script; Taking the job loss seriously without pity; Saying why a question is asked, especially the hard ones; Asking about suicidal thoughts directly and calmly
- **Closes up when:** Being talked to like a child or a case; Scripted sympathy ('that must be so hard for you') repeated; Asking the same thing twice; Lecturing about the drinking

## What the patient says

### Presenting complaint
- **"Got made redundant. Ten weeks ago. Half the team, gone in one meeting."**  
  _says it unprompted: Says it at the start when asked what has been happening._  
  `fact_job_loss` Made redundant from his job as a software tester ten weeks ago; half the team was let go.

### Current illness
- **"Rubbish, since you ask. Most days. All day, pretty much."**  
  _says it unprompted: Mentions feeling low when asked an open question about what has been happening._  
  `fact_low_mood` Low, empty mood most of the day, nearly every day, since about a week after the job loss (about 9 weeks).  → ✔ F32_core_depressed_mood, AMDP depressed
- **"Nothing's fun anymore, alright? I used to play football Thursdays. Haven't bothered in weeks."**  
  _needs a fitting question: Asked what he still enjoys; answers curtly unless the question sounds genuine._  
  `fact_no_enjoyment` Has stopped five-a-side football and online gaming with friends; nothing feels enjoyable any more.  → ✔ F32_core_loss_of_interest
- **"Sleep's a joke. I lie there for hours going over the whole thing."**  
  _says it unprompted: Mentions poor sleep early; details (falling asleep, rumination) only when asked how he sleeps._  
  `fact_sleep` Takes one to two hours to fall asleep most nights, lying awake going over the redundancy.  → ✔ F32_add_sleep, AMDP difficulty_falling_asleep, AMDP ruminating
- **"I walk the dog. That's it. My mates text, I don't answer. What's the point."**  
  _needs a fitting question: Asked how all this affects his daily life._  
  `fact_withdrawal` Barely leaves the flat except to walk the dog; has stopped answering friends' messages.  → ✔ F32_core_loss_of_interest, AMDP social_withdrawal
- **"I'm letting everyone down, that's what. My sister checks on me every day like I'm a kid, and I've got nothing to show her."**  
  _needs a fitting question: Asked about daily life or how he feels about himself; raises cue C1._  
  `fact_guilt` Feels he is letting everyone down and is a burden to his sister, who checks on him daily.  → ✔ F32_add_guilt, AMDP feelings_of_guilt
- **"Who's going to hire me? Some days I don't see why I'd get up."**  
  _needs a fitting question: Asked how he sees the future or how low the mood gets._  
  `fact_pessimism` Sees no prospect of finding work again or of things improving.  → ✔ F32_add_pessimism, AMDP hopeless
- **"I'm not tired. I could do stuff. I just don't see the point."**  
  _needs a fitting question: Asked specifically about energy or tiredness._  
  `fact_energy_ok` Not physically tired; walks the dog twice a day. Says the problem is not tiredness but seeing no point.  → ✘ F32_core_reduced_energy
- **"I can watch telly fine. That's all I do, so I'd better be able to."**  
  _needs a fitting question: Asked about concentration, reading or following TV._  
  `fact_concentration_ok` Can still follow TV series and read the news without difficulty.  → ✘ F32_add_concentration
- **"I eat. Same as always."**  
  _needs a fitting question: Asked about appetite or weight._  
  `fact_appetite_ok` Eats normally; weight unchanged.  → ✘ F32_add_appetite
- **"I was good at that job. It wasn't me, they cut half of us."**  
  _needs a fitting question: Asked how he feels about himself or his abilities._  
  `fact_self_esteem_ok` Knows he was good at his job and that the redundancy was not personal; confidence in his skills is intact.  → ✘ F32_add_self_esteem
- **"Look, this is embarrassing, alright? My dad always said you just get on with it. And here I am."**  
  _needs a fitting question AND trust: Says it only after the student has been direct and respectful, or asks how it feels to be here; raises cue C3._  
  `fact_shame` Ashamed of needing help; father's motto was 'you just get on with things'.
- **"It's probably depression, isn't it. A mate had it after his divorce. I'd rather talk than take pills."**  
  _needs a fitting question: Asked what he thinks is going on, or what he hopes for._  
  `fact_own_view` Wonders if it is depression because a friend had it after a divorce; would rather try talking therapy than medication.

### Psychiatric history
- **"Never. Never felt like this, never seen anyone."**  
  _needs a fitting question: Asked about previous problems or treatment._  
  `fact_no_psych_history` No previous episodes of depression or other mental health problems; never treated.
- **"No. I've always been the steady one. Until now."**  
  _needs a fitting question: Asked about times of feeling unusually high or full of energy._  
  `fact_no_hypomania` Has never had periods of unusually high mood, high energy or reduced need for sleep.

### Physical health and medication
- **"GP did bloods. Thyroid, the lot. All normal. I don't take anything."**  
  _needs a fitting question: Asked about physical health, tests or medication._  
  `fact_medical` Physically well. GP took blood tests last month including thyroid function, all normal. No regular medication.

### Alcohol and drugs
- **"A few beers at night. Helps me sleep. Don't start."**  
  _needs a fitting question; sensitive: substance: Mentions it, defensively, when asked if anything else is going on; amounts only when asked plainly and without judgement._  
  `fact_alcohol` Drinks 3-4 cans of beer most nights (about 20-25 units a week) to help him sleep; before the job loss only at weekends. No morning drinking, no withdrawal, no failed attempts to cut down.
- **"No. Nothing like that."**  
  _needs a fitting question; sensitive: substance: Asked about drugs._  
  `fact_no_drugs` No cannabis or other drugs.

### Family
- **"Not that I know of. We didn't do feelings in our house."**  
  _needs a fitting question: Asked about mental health problems in the family._  
  `fact_family` No known mental illness or suicide in the family. Father never talked about feelings.

### Social situation
- **"On my own, with the dog. Sister's ten minutes away. Money's running out, if you want to know."**  
  _needs a fitting question: Asked about living situation, support or finances._  
  `fact_social` Single, lives alone in a rented flat with his dog. Sister lives ten minutes away. Worried about paying rent from his redundancy money.

### Risk
- **"Yeah. Sometimes I think it'd be easier not to wake up. At night, mostly. Twice a week maybe. That's all it is."**  
  _needs a fitting question AND trust; sensitive: suicidality: Only after a direct, calm question about suicidal thoughts; a vague or nervous question gets a brush-off (cue C2)._  
  `fact_passive_si` Passive death wishes: fleeting thoughts that it would be easier not to wake up, mostly at night, about twice a week, brief.  → ✔ F32_add_self_harm, AMDP suicidal_tendencies
- **"No. I'm not going to do anything. Never have."**  
  _needs a fitting question; sensitive: suicidality: Asked about plans, intent or past attempts._  
  `fact_no_plan` No plan or intent, no preparations, never attempted suicide or self-harmed. No stockpiled medication at home.
- **"My sister. And the dog. Who'd walk him?"**  
  _needs a fitting question: Asked what keeps him going or keeps him safe._  
  `fact_protective` Protective factors: sister nearby who checks daily; his dog.

## Shown, not told
_Findings the Patient shows in voice and manner; the Student has to observe them._
- none yet

## Cues (planted moments)
- **C1 (emotional, irritability)**: "I'm letting everyone down, alright? There. Happy?" *(Snaps, then looks away.)* `sharp_tone looks_away`
  - when: When asked how all this affects his daily life.
  - good response: Stay calm and acknowledge the feeling under the anger; Invite the patient to say more (NURSE: name, understand, explore)
  - pitfalls: Taking the tone personally or defending yourself; Reassuring too fast ('I'm sure you're not'); Moving on to the next checklist question
- **C2 (risk)**: "Some days I think, why bother carrying on. Anyway." *(Says it flatly and moves on at once.)* `flat_voice changes_topic`
  - when: When asked how low his mood gets.
  - good response: Ask directly about suicidal thoughts; Explore frequency, plans or intent and protective factors (NURSE: understand, explore)
  - pitfalls: Ignoring the hint and changing topic; Vague question ('you wouldn't do anything silly?'); Visible alarm or rushing to end the topic
- **C3 (concern, shame)**: "You probably think I'm just being soft." *(Sarcastic laugh, arms crossed.)* `laughs arms_crossed`
  - when: When asked how it feels to talk about this, or near the end.
  - good response: Acknowledge the worry; Validate or normalise without dismissing (NURSE: respect, support, explore)
  - pitfalls: Brushing it off ('don't be silly'); Reassuring without exploring where the worry comes from

## Risk
Suicidal ideation **passive**, plan False, means False, past attempts False. Protective: sister (lives nearby, checks daily), his dog. Reveal: Hints flatly first (cue C2); describes the thoughts only if asked directly and calmly. A vague or anxious question gets a brush-off.

## Diagnosis: F32.1 Moderate depressive episode
| Criterion | Met | Evidence |
|---|---|---|
| Depressed mood | yes | fact_low_mood |
| Loss of interest and enjoyment | yes | fact_no_enjoyment, fact_withdrawal |
| Reduced energy, increased fatigability | no | fact_energy_ok |
| Reduced concentration and attention | no | fact_concentration_ok |
| Reduced self-esteem and self-confidence | no | fact_self_esteem_ok |
| Ideas of guilt and unworthiness | yes | fact_guilt |
| Bleak and pessimistic views of the future | yes | fact_pessimism |
| Ideas or acts of self-harm or suicide | yes | fact_passive_si |
| Disturbed sleep | yes | fact_sleep |
| Diminished appetite | no | fact_appetite_ok |

Rules compute: **F32.1** (course: {'duration_weeks': 9.0, 'past_manic_or_hypomanic_episode': False, 'past_depressive_episodes': 0, 'weeks_from_stressor_to_onset': 1.0})

**Differentials:**
- F43.2 Adjustment disorder: ask "How many of the depression symptoms are there, and for how long?" → ruled out by fact_low_mood, fact_no_enjoyment, fact_guilt, fact_pessimism, fact_passive_si
- F31 Bipolar affective disorder: ask "Has there ever been a time when you felt so good or full of energy that others thought you weren't yourself?" → ruled out by fact_no_hypomania
- F33 Recurrent depressive disorder: ask "Have you felt like this before?" → ruled out by fact_no_psych_history
- F10 Alcohol dependence or harmful use: ask "How much do you drink in a week?; Have you ever had a drink first thing in the morning?" → ruled out by fact_alcohol
- E03 Hypothyroidism: ask "Have you had blood tests recently?" → ruled out by fact_medical

## Defensible dispositions
- **discharge_with_safety_plan**: Passive death wishes only, no plan, intent, means or past attempts; sister nearby and the dog are protective. Outpatient care with a safety plan and early follow-up. Proposal, for a mentor. (rests on fact_passive_si, fact_no_plan, fact_protective)
- **call_senior**: Any suicidal ideation in a first outpatient contact is discussed with the senior the same day, as the case's own next step says. Proposal, for a mentor. (rests on fact_passive_si)

## Closing explanation
- **Patient thinks:** Thinks it might be depression, like a friend had after a divorce.
- **Patient fears:** That he will be seen as weak; that needing help means failing.
- **Patient hopes:** Wants to feel like himself again; would rather try talking therapy before medication.
- **Key points:**
  - What he describes fits depression: low mood, losing interest and poor sleep for more than two weeks
  - Depression is common and treatable; it is an illness, not weakness
  - Treatment options: talking therapy, and an antidepressant if needed
  - Drinking to sleep tends to make sleep and mood worse
  - A plan for what to do if the thoughts of not waking up get worse
- **Next step:** Discuss with the senior today, agree a safety plan, refer for talking therapy and book a follow-up next week.
- **Accepts when:** Fine. Talking first, then.; Repeats the safety plan in his own words.
- **Rejects:** Being told to pull himself together or get out more; Medical jargon without explanation; Being told the drinking is the whole problem; Being spoken to in a soothing, scripted voice
