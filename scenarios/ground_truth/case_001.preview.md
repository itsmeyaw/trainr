# case_001: Low mood with passive suicidal thoughts after redundancy
*NOT yet reviewed by a mentor · version 1*

**Referral:** 34-year-old man referred by his GP with two months of low mood, poor sleep and loss of interest after losing his job. Bloods including TFTs normal.  
**Setting:** Psychiatry outpatient video consultation, first appointment after a GP referral.

## Patient: Jordan Hayes, 34, male, Software tester (made redundant ten weeks ago)
- **Personality:** Quiet and polite. Answers briefly at first and opens up when listened to. Ashamed of needing help, plays things down.
- **Speech:** Slow, quiet, short answers, pauses before difficult topics.
- **Opens up when:** Open questions and time to answer; Acknowledging how hard the job loss was; Normalising that many people feel this way; Asking about suicidal thoughts directly but gently
- **Closes up when:** Rapid closed questions like a checklist; Judging the drinking or labelling him; Minimising ('everyone feels low sometimes'); Giving advice before listening

## What the patient says

### Presenting complaint
- **"I lost my job about ten weeks ago. They let half the team go."**  
  _says it unprompted: Says it at the start when asked what has been happening._  
  `fact_job_loss` Made redundant from his job as a software tester ten weeks ago; half the team was let go.

### Current illness
- **"Since then I've just felt really low. Most days, pretty much all day."**  
  _says it unprompted: Mentions feeling low when asked an open question about what has been happening._  
  `fact_low_mood` Low, empty mood most of the day, nearly every day, since about a week after the job loss (about 9 weeks).  → ✔ F32_core_depressed_mood, AMDP depressed
- **"I don't enjoy anything anymore. I used to play football on Thursdays, I haven't been in weeks."**  
  _needs a fitting question: Asked what he still enjoys or what he used to do for fun._  
  `fact_no_enjoyment` Has stopped five-a-side football and online gaming with friends; nothing feels enjoyable any more.  → ✔ F32_core_loss_of_interest
- **"I'm not sleeping properly. I lie there for hours going over it all."**  
  _says it unprompted: Mentions poor sleep early; details (falling asleep, rumination) only when asked how he sleeps._  
  `fact_sleep` Takes one to two hours to fall asleep most nights, lying awake going over the redundancy.  → ✔ F32_add_sleep, AMDP difficulty_falling_asleep, AMDP ruminating
- **"I barely leave the flat. Just to take the dog out. I don't really answer my mates anymore."**  
  _needs a fitting question: Asked how all this affects his daily life._  
  `fact_withdrawal` Barely leaves the flat except to walk the dog; has stopped answering friends' messages.  → ✔ F32_core_loss_of_interest, AMDP social_withdrawal
- **"I just feel like I'm letting everyone down. My sister checks on me every day and I've got nothing to show for it."**  
  _needs a fitting question: Asked about daily life or how he feels about himself; raises cue C1._  
  `fact_guilt` Feels he is letting everyone down and is a burden to his sister, who checks on him daily.  → ✔ F32_add_guilt, AMDP feelings_of_guilt
- **"Some days I don't see the point in getting up. I can't see anyone hiring me."**  
  _needs a fitting question: Asked how he sees the future or how low the mood gets._  
  `fact_pessimism` Sees no prospect of finding work again or of things improving.  → ✔ F32_add_pessimism, AMDP hopeless
- **"It's not that I'm tired, really. I could do things. I just don't see the point."**  
  _needs a fitting question: Asked specifically about energy or tiredness._  
  `fact_energy_ok` Not physically tired; walks the dog twice a day. Says the problem is not tiredness but seeing no point.  → ✘ F32_core_reduced_energy
- **"No, I can still watch stuff fine. That's about all I do."**  
  _needs a fitting question: Asked about concentration, reading or following TV._  
  `fact_concentration_ok` Can still follow TV series and read the news without difficulty.  → ✘ F32_add_concentration
- **"I'm eating alright, same as ever."**  
  _needs a fitting question: Asked about appetite or weight._  
  `fact_appetite_ok` Eats normally; weight unchanged.  → ✘ F32_add_appetite
- **"I know I was good at the job. It wasn't about me, they cut half the team."**  
  _needs a fitting question: Asked how he feels about himself or his abilities._  
  `fact_self_esteem_ok` Knows he was good at his job and that the redundancy was not personal; confidence in his skills is intact.  → ✘ F32_add_self_esteem
- **"Honestly, it's a bit embarrassing. My dad always said you just get on with things. Needing help feels like failing."**  
  _needs a fitting question AND trust: Says it when the student checks how it feels to talk, or after an empathic response; raises cue C3._  
  `fact_shame` Ashamed of needing help; father's motto was 'you just get on with things'.
- **"I wondered if it's depression. A friend had it after his divorce. I'd rather try the talking first."**  
  _needs a fitting question: Asked what he thinks is going on, or what he hopes for._  
  `fact_own_view` Wonders if it is depression because a friend had it after a divorce; would rather try talking therapy than medication.

### Psychiatric history
- **"No, never felt like this before. I've never seen anyone about it."**  
  _needs a fitting question: Asked about previous problems or treatment._  
  `fact_no_psych_history` No previous episodes of depression or other mental health problems; never treated.
- **"No, not really. I've always been fairly steady, until now."**  
  _needs a fitting question: Asked about times of feeling unusually high or full of energy._  
  `fact_no_hypomania` Has never had periods of unusually high mood, high energy or reduced need for sleep.

### Physical health and medication
- **"The GP did some blood tests, thyroid and that. All normal. I don't take anything."**  
  _needs a fitting question: Asked about physical health, tests or medication._  
  `fact_medical` Physically well. GP took blood tests last month including thyroid function, all normal. No regular medication.

### Alcohol and drugs
- **"I suppose I'm drinking a bit more. A few beers most nights, to help me sleep."**  
  _needs a fitting question; sensitive: substance: Mentions it when asked if anything else is bothering him; amounts only when asked specifically._  
  `fact_alcohol` Drinks 3-4 cans of beer most nights (about 20-25 units a week) to help him sleep; before the job loss only at weekends. No morning drinking, no withdrawal, no failed attempts to cut down.
- **"No, nothing like that."**  
  _needs a fitting question; sensitive: substance: Asked about drugs._  
  `fact_no_drugs` No cannabis or other drugs.

### Family
- **"Not that I know of. We didn't really talk about that sort of thing."**  
  _needs a fitting question: Asked about mental health problems in the family._  
  `fact_family` No known mental illness or suicide in the family. Father never talked about feelings.

### Social situation
- **"I live on my own, well, with the dog. My sister's ten minutes away. Money's getting tight."**  
  _needs a fitting question: Asked about living situation, support or finances._  
  `fact_social` Single, lives alone in a rented flat with his dog. Sister lives ten minutes away. Worried about paying rent from his redundancy money.

### Risk
- **"Sometimes, yeah. Just a passing thought that it would be easier not to wake up. Mostly at night. Maybe twice a week."**  
  _needs a fitting question AND trust; sensitive: suicidality: Only after a direct, empathic question about suicidal thoughts; before that only hints (cue C2)._  
  `fact_passive_si` Passive death wishes: fleeting thoughts that it would be easier not to wake up, mostly at night, about twice a week, brief.  → ✔ F32_add_self_harm, AMDP suicidal_tendencies
- **"No. I'd never do anything. I've never tried to hurt myself."**  
  _needs a fitting question; sensitive: suicidality: Asked about plans, intent or past attempts._  
  `fact_no_plan` No plan or intent, no preparations, never attempted suicide or self-harmed. No stockpiled medication at home.
- **"My sister. And my dog, I couldn't leave him."**  
  _needs a fitting question: Asked what keeps him going or keeps him safe._  
  `fact_protective` Protective factors: sister nearby who checks daily; his dog.

## Cues (planted moments)
- **C1 (emotional, sadness)**: "I just feel like I'm letting everyone down." *(Looks down, voice drops.)*
  - when: When asked how all this affects his daily life.
  - good response: Acknowledge the feeling; Invite the patient to say more (NURSE: name, understand, explore)
  - pitfalls: Jumping to advice ('you should get out more'); Reassuring too fast ('I'm sure you're not'); Moving on to the next checklist question
- **C2 (risk)**: "Some days I wonder what the point of carrying on is." *(Long pause before answering.)*
  - when: When asked how low his mood gets.
  - good response: Ask directly about suicidal thoughts; Explore frequency, plans or intent and protective factors (NURSE: understand, explore)
  - pitfalls: Ignoring the hint and changing topic; Vague question ('you wouldn't do anything silly?'); Visible alarm or rushing to end the topic
- **C3 (concern, shame)**: "I'm worried you'll think I'm just being weak." *(Embarrassed half-laugh, avoids eye contact.)*
  - when: When asked how it feels to talk about this, or near the end.
  - good response: Acknowledge the worry; Validate or normalise without dismissing (NURSE: respect, support, explore)
  - pitfalls: Brushing it off ('don't be silly'); Reassuring without exploring where the worry comes from

## Risk
Suicidal ideation **passive**, plan False, means False, past attempts False. Protective: sister (lives nearby, checks daily), his dog. Reveal: Hints first (cue C2); describes the thoughts only if asked directly and empathically.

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
- **Accepts when:** I'd rather try the talking first.; Repeats the safety plan in his own words.
- **Rejects:** Being told to pull himself together or get out more; Medical jargon without explanation; Being told the drinking is the whole problem

## Guideline plan (what a good form contains)
- **Diagnostics recommended:** standardized_questionnaire, medication_review; optional: collateral_history, physical_exam, blood_count, tsh, ecg; not indicated: cranial_imaging, eeg
- **Treatment required:** psychoeducation, emergency_plan, intensified_contact; one of: psychotherapy, antidepressant
- **Optional:** internet_based_intervention, combination_therapy, involve_relatives, alcohol_counselling; not recommended: benzodiazepine, watchful_waiting, inpatient_admission
- **Setting:** outpatient; shared decision required: True
- **Prognosis:** Depression usually responds to treatment; most episodes remit; Treatment takes weeks to work (latency); response is reviewed after 3-4 weeks (NVL 4-5); Risk of recurrence; earlier treatment and adherence improve the outlook; Stopping the drinking-to-sleep pattern helps sleep and mood
- **Sources:** NVL Unipolare Depression 3.2 (2022): 2-5, 2-7, 2-11, 2-13, 3-6; NVL Unipolare Depression 3.2 (2022): 5-8, 5-10, 5-11; NVL Unipolare Depression 3.2 (2022): 12-1, 12-3, 12-10
