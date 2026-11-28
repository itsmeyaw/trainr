# The problem: what medical students cannot practise

Status: written on 2026-11-28 from desk research (published studies, university and vendor pages). No clinician or Avelios mentor has reviewed it. Nothing here changes an ADR. Section 5 says where a point touches trainr.

The Avelios brief describes the problem as a shortage of actors: students get only a few sessions with simulated-patient actors, so they cannot practise on demand. This note asks a different question: **which skills do students arrive at their first job without, and which of those could a virtual Patient teach?** It follows `GLOSSARY.md`: the **Patient** is the AI-simulated person and the **Student** is the medical student. "SP" means a human simulated-patient actor, called *Simulationsperson* in German faculties.

## Summary

- **New doctors say they can talk to patients but cannot yet decide.** They feel prepared for history-taking and examination. They feel unprepared for prescribing, acute care, treatment planning and handover. Making a diagnosis is a smaller gap than deciding what to do next.
- **Clinical reasoning is rarely taught explicitly.** In an international survey, 28% of educators reported a longitudinal clinical-reasoning curriculum and 85% said one was needed.
- **SP sessions teach how to talk to a patient and gather information.** They are scarce and cannot show physical findings. They end when the conversation ends, so the Student never sees what their decisions lead to.
- **The most useful virtual Patient changes with the Student's decisions over time.** In general medicine the best first scenario is a night on call. In psychiatry it is a suicide risk assessment followed by the decision on where the patient goes next.
- **Less useful:** another history-taking chatbot, which SPs and several German faculty pilots already cover; diagnosis quizzes, which multiple-choice exam prep already drills; and teaching facts, where virtual patients have not beaten traditional teaching.
- **For trainr:** depression with suicide risk, already proposed as the first disorder on `docs/live-patient-direction`, is the Case best supported by this evidence. The Interview could end with a decision the Student states, and the Report could give feedback on the risk formulation. That would take trainr from scoring communication into the main gap.

## 1. Where graduates feel unprepared

| Study | Who and where | Prepared for | Not prepared for |
|---|---|---|---|
| Monrouxe et al. 2017, rapid review [1] | UK graduates, literature 2009–2014 | History-taking, physical examination, some clinical skills | Prescribing, clinical reasoning and diagnosis, emergency management, team-working, handover |
| Tallentire et al., systematic review [2] | UK graduates | — | Acute care and prescribing were the weakest areas |
| Ochsmann et al. 2011 [3] | 637 junior doctors first registered in Bavaria in 2005, surveyed in 2006 | — | About 60% felt poorly prepared overall. Three self-reported gaps were independently linked to that feeling: ECG interpretation (aOR 4.39), **treatment and therapy planning (aOR 3.42)** and intubation (aOR 2.10) |
| Pearlman et al. 2017 [4] | Program directors rating 204 of 328 PGY-1 residents at one US health system, about 6 months in | At least 70% ready: history and physical (EPA 1), **differential diagnosis (EPA 2)**, choosing and reading tests (EPA 3), recognising a patient who needs urgent care (EPA 10) | Under 70% ready: **orders and prescriptions (EPA 4)**, forming clinical questions (EPA 7), **handovers (EPA 8, 68%)**, consent (EPA 11), patient safety (EPA 13, 38%) |

What follows:

- **The gap is in deciding and acting, not in talking or naming the disease.** Three countries point the same way:
  - the US residents could produce a differential diagnosis but were not ready to write orders;
  - the German doctors named therapy planning;
  - the UK reviews named prescribing and acute care.
- **Clinical reasoning is left to happen on its own.** In the DID-ACT survey (data collected in 2018), 28% reported a longitudinal clinical-reasoning curriculum, 85% said one was needed, and the main barrier was that reasoning is not taught explicitly [5]. In a follow-up study, students and teachers rated case-based learning and simulation the most useful ways to teach it [6].
- **German exams reward recognising the answer, not producing it.** The written Staatsexamen (M1 and M2) is 320 single-best-answer questions with five options each [7]. Real patients come with no options. The ÄApprO reform would add OSCE-type station exams, but it had still not been adopted in November 2026. The draft's target start of 1 October 2027 depends on funding that Bund and Länder have not agreed [8][9].

Limits: all four studies measure how prepared doctors felt, or how prepared supervisors judged them. None measures performance directly. The German data are from 2006, the US data come from one health system, and the UK reviews cover literature up to 2014. I found no recent national German survey.

## 2. What SP sessions teach, and what they cannot

Every German faculty runs SP sessions through its skills lab. At TUM, for example, a programme of about 25 actors has run since 2008. Its SPs appear in Medical Interviewing 1 (history basics), a ward-management module and Medical Interviewing 3 (emotionally complex conversations, breaking bad news). They are trained to give feedback from the patient's point of view [10].

**What Students learn there:**

- **Running a consultation:** structure (Calgary-Cambridge), open-then-closed questions, summarising, not interrupting.
- **Empathy:** noticing an emotion and naming it.
- **Explaining:** plain language, and checking the patient understood.
- **Hard conversations:** breaking bad news, disclosing an error, angry patients or relatives, non-adherence, working through an interpreter.
- **Hypothesis-driven history-taking:** students move from working through a checklist to asking the questions that separate one diagnosis from another.
- **Examination manners:** explaining before touching, asking consent, keeping the patient covered.
- **Seeing yourself:** SPs say what real patients will not ("you sounded cold when you asked that"). Video shows students habits they did not know they had.
- **Failing safely:** a Student can stop mid-conversation (a time-out) and try again.

**Evidence.** A systematic review of 60 studies found that SP training improves communication as rated by observers. Only two studies measured outcomes for real patients, so whether the skills carry over into real care is largely unknown [11].

**Limits:**

- **Scarce.** Actors are paid by the hour, so each Student gets a few sessions a term. This is the point the brief makes.
- **No physical findings.** An actor cannot produce a murmur, a mass or a rash.
- **One encounter, no consequences.** The session ends with the conversation, so it trains communication and information-gathering. It does not train what to do with the information, which is the gap in section 1.
- **Psychiatry is hard to act.** Actors find psychosis, mania and catatonia difficult to portray consistently, and playing them is draining.

## 3. Where a virtual Patient helps most (general medicine)

**Principle: the Patient's state changes with the Student's decisions over time.** SPs and multiple-choice questions both stop before the consequence. A virtual Patient need not.

The priorities below are ranked by how directly they hit the gaps in section 1.

1. **A night on call.** At 2 a.m. a nurse phones: "Bed 12 has a temperature of 39 and a blood pressure of 90/60." The Student has to:
   - ask the nurse the right questions over the phone;
   - decide whether to go now;
   - choose tests and treatment;
   - decide when to call the senior;
   - handle a second call from another ward;
   - hand over in the morning.

   The patient worsens if antibiotics come 30 minutes late. One scenario covers acute care, prescribing, prioritising, escalating and handing over.
2. **Orders and prescriptions with consequences.** The Student writes drug, dose, route and frequency rather than picking from options, and has to account for kidney function, allergies and interactions. A pharmacist or nurse questions a doubtful dose. A mistake shows up later, for example high potassium two days after an ACE inhibitor was combined with a potassium supplement. Treatment planning was the German doctors' gap and orders were the US residents' gap.
3. **A patient followed over several days.** The admitting diagnosis may be wrong. If day 2 brings no improvement, the Student has to reconsider it rather than stay anchored to it, and then plan the discharge. Some Cases should have "watch and reassess" as the right answer, so that Students practise living with uncertainty.
4. **An AI senior to report to.** The Student hands over to the night doctor and reports to the attending (SBAR). The senior probes: "What else could it be? What result would change your mind?" German M3 asks the Student to present a patient to examiners, so this is also exam practice. It fills the gap PJ students describe when they say supervisors have no time to explain.

**Lower priority:**

- **History-taking alone.** SPs already teach it well. German faculties are also piloting AI patients for it:
  - TUM: Gemini-based, 7 general-practice cases, in regular teaching since winter 2025/26 [12];
  - Tübingen: GPT-4 depression study with 148 students [13];
  - Halle: ViPaTalk [14].
- **Diagnosis quizzes.** Multiple-choice exam prep already drills these, and the US data show differential diagnosis was one of the stronger skills.
- **Teaching facts.** In a meta-analysis, virtual patients matched traditional teaching on knowledge (SMD 0.11, not significant) [15]. In a review of undergraduate clinical reasoning, 11 of 19 studies found a positive effect, and data-gathering improved most consistently [16]. Virtual patients earn their place by making Students use what they know.

**The idea is not new, but it has not been tested.** Würzburg's KIPS (reported February 2026) already runs patients over several visits, gives therapy decisions simulated consequences, and positions itself as a complement to SPs. No outcome data have been published [17]. TUM plans to add diagnostics and therapy decisions [12].

**Design principles:**

1. **No options.** Tests, orders and judgements are produced by the Student, spoken or typed.
2. **Decisions change the Patient.** Time passes, and late or wrong decisions cost something.
3. **Feedback on the process, not the label.** It should say:
   - where the Student committed too early;
   - whether the diagnoses that must not be missed were ruled out;
   - which tests were unnecessary;
   - which route an expert would have taken.
4. **Ask for confidence.** At each decision ask "how sure are you?" and later show the Student whether they tend to be overconfident.
5. **Contrast cases.** Run the same complaint with different causes back to back, for example five chest pains with five diagnoses, so the pattern for each disease (its illness script) forms.
6. **The Patient and senior do not think for the Student.** They ask instead of answering. The AAMC names deskilling and "never-skilling" as risks of AI in medical education [18].

## 4. Psychiatry

**Psychiatry is different because the conversation is the examination and part of the treatment.** Mental-state findings are observed while the patient talks, through speech, pauses, affect and movement. How real the conversation feels therefore matters more here than in internal medicine.

**Why students miss practice:** psychiatry placements are short and students mostly watch. Nobody can practise difficult questions on a vulnerable patient, and acutely ill patients cannot be practice partners. The situations that matter most are the ones students practise least.

1. **Suicide risk assessment, and the decision after it.** Every doctor meets this, in the emergency department, on medical wards and in general practice.

   > Emergency department. A patient whose medical treatment after an overdose is finished says: "I'm fine now. I want to go home."

   - **Ask directly.** Asking about suicide does not raise risk (research/10, [30]–[34]). Students still avoid the question: in an audit of 23 erroneous chats with a GPT-4 patient, 14 under-explored suicidality ([36]).
   - **Cover the elements:** ideation, plan, means, intent, preparation, past attempts, protective factors, and what family or friends report.
   - **Vary the Patient:**
     - one who denies at first and drops hints later;
     - one with chronic suicidal thoughts, where admission may not help.
   - **Decide and see the result.** The Student chooses: discharge with a safety plan, voluntary admission, involuntary admission, or calling the senior. A follow-up shows what happened. NICE advises a risk formulation and a safety plan rather than prediction scores (research/10, [35]).
2. **Recognising and naming psychopathology.** German psychiatry records findings with the AMDP system. Students learn the terms but cannot tell, for example, thought blocking (*Gedankenabreißen*) from flight of ideas (*Ideenflucht*) when they meet them. A Patient can show a finding reliably, including rare ones such as catatonia or Capgras delusion. The Student then describes what they observed and gets feedback.
3. **Acute situations on call:**
   - **De-escalation:** words, distance and posture make an agitated patient calmer or worse, and the effect is immediate.
   - **Telling causes apart:** a confused patient on a surgical ward at night may have delirium, psychosis, intoxication or withdrawal. Delirium is common and often missed.
   - **Capacity and involuntary admission:** in Germany these fall under the state mental-health laws (*PsychKG*) and guardianship law (*Betreuungsrecht*). A 5- or 7-point restraint expected to last more than about 30 minutes needs a judge's approval (Federal Constitutional Court, 24 July 2018). A junior doctor may face these decisions alone at night, so the scenario should include calling the senior and documenting.
4. **Building an alliance with a patient who lacks insight or distrusts the doctor.** Examples: a patient with schizophrenia who refuses medication, a paranoid patient, a manic patient who talks over everyone. The relationship should carry across sessions: confrontation or empathy in one session changes adherence and relapse in the next. This is practice for motivational interviewing.
5. **Psychiatric drugs with time compressed.** Effects and side effects take weeks to show, longer than a placement. Examples:
   - agitation two weeks after starting an SSRI;
   - lithium toxicity after an NSAID or dehydration;
   - metabolic side effects and QT prolongation from antipsychotics;
   - blood monitoring on clozapine;
   - benzodiazepines for alcohol withdrawal.

   Doctors outside psychiatry need most of this too.

**What psychiatry requires of the design:**

- **Non-verbal behaviour is clinical data.** Tone, silence, speech rate and movement are findings, so text alone is not enough. This supports the voice and avatar signals proposed on `docs/live-patient-direction`.
- **No caricatures.** A Patient built on stereotypes, such as "schizophrenia means violence", does harm. Germany's EX-IN programme trains people with lived experience of mental illness as peer workers. They could help write Cases and review how Patients behave.
- **No single right answer.** Feedback should cover what was asked, how risk was formulated, the reasons given for the decision, and whether the relationship held. A "correct disposition" score is not enough.
- **The Student's own reactions are part of the lesson.** Practising with a suicidal or aggressive Patient is hard. What the Student felt (countertransference) is a formal topic in psychiatry, so every session needs a debrief.

## 5. What this means for trainr

These are suggestions. None has been decided. The team's choices from section 4, and priorities 2 and 3 of section 3 applied to the psychiatric Cases, are in [psychiatry-priorities.md](psychiatry-priorities.md). That note also gives their order and what each item needs.

- **The brief's problem is real but small.** Actor scarcity sits in the area students are already best prepared for: talking and history-taking. The larger gap is deciding and acting.
- **trainr already aims at the highest-stakes psychiatric conversation.** Its safety gate caps the grade at D when a risk inquiry is missed. The steps below build on that, most valuable first:
  1. **Make depression with suicide risk the first Case.** This agrees with proposal 8 on `docs/live-patient-direction`.
  2. **End the Interview with a disposition decision the Student states:** discharge with a safety plan, voluntary admission, involuntary admission, or calling the senior. The Report should give feedback on the risk formulation and reasons, not only on whether risk was asked about. This probably needs new Expected actions and a new Criterion.
  3. **Make the Patient's disclosures depend on how the Student asks.** The plan comes out after a direct, non-leading question, and the Patient withdraws after a leading one ("you wouldn't do anything silly?"). The reveal classes on the `ground-truth` branch (`when_asked`, `when_trust`) already express this.
  4. **Choose the avatar signals as psychopathology findings,** in line with point 10 on `docs/live-patient-direction`.
  5. **After the hackathon:** Cases that run over several sessions or days and have consequences. That is where the evidence points, and no German pilot has published outcomes for it.

## Caveats

- Section 1 rests on self-reports and supervisor ratings. The German study is from 2006 and the US study covers one health system.
- The ranked priorities in sections 3 and 4 are judgements drawn from these sources. No trial has compared them.
- The German legal points in section 4 summarise the law for teaching purposes. A mentor or clinician should check them before they go into a Case.

## References

1. Monrouxe LV et al. How prepared are UK medical graduates for practice? A rapid review of the literature 2009–2014. BMJ Open 2017. <https://pmc.ncbi.nlm.nih.gov/articles/PMC5253586>
2. Tallentire VR et al. The preparedness of UK graduates in acute care: a systematic literature review. <https://discovery.dundee.ac.uk/en/publications/the-preparedness-of-uk-graduates-in-acute-care-a-systematic-liter/>
3. Ochsmann EB et al. Well prepared for work? Junior doctors' self-assessment after medical education. BMC Med Educ 2011;11:99. <https://bmcmededuc.biomedcentral.com/articles/10.1186/1472-6920-11-99>
4. Pearlman et al. Program director perceptions of proficiency in the Core Entrustable Professional Activities. J Grad Med Educ 2017. <https://pmc.ncbi.nlm.nih.gov/articles/PMC5646915>
5. Kononowicz AA et al. The need for longitudinal clinical reasoning teaching and assessment: results of an international survey. Med Teach 2020. <https://pubmed.ncbi.nlm.nih.gov/32017640/>
6. Wagner et al. DID-ACT mixed-methods study of students' and teachers' needs for clinical-reasoning teaching. BMC Med Educ 2024. <https://pmc.ncbi.nlm.nih.gov/articles/PMC11151606/>
7. IMPP, Prüfungen Medizin. <https://www.impp.de/pruefungen/medizin.html>
8. BMG, revised draft ÄApprO (Referentenentwurf). <https://www.bundesgesundheitsministerium.de/fileadmin/Dateien/3_Downloads/Gesetze_und_Verordnungen/GuV/A/AEApprO_RefE_ueberarbeitet.pdf>
9. Deutsches Ärzteblatt, 13 May 2026: Medizinstudierende hoffen auf Reform des Studiums. <https://www.aerzteblatt.de/news/medizinstudierende-hoffen-auf-reform-des-studiums-cfa4e7c1-ca9c-4ddb-b0fe-228882feaa1a>
10. TUM Medical Training Center, Simulation Person Program. <https://www.mh.tum.de/en/mh/academic-programs/human-medicine/medical-training-center/simulation-person-program/>
11. Kaplonyi J et al. Understanding the impact of simulated patients on health care learners' communication skills: a systematic review. Med Educ 2017;51(12):1209–1219. <https://pubmed.ncbi.nlm.nih.gov/28833360/>
12. TUM Institut für Allgemeinmedizin, KI in der Lehre. <https://am.mh.tum.de/de/ki-der-lehre>
13. Universität Tübingen, Medizinische Fakultät: Chatbots als virtuelle Patienten. <https://www.medizin.uni-tuebingen.de/de/blog/post/chatbots-als-virtuelle-patienten-1135>
14. Universitätsmedizin Halle, ViPaTalk. <https://www.medizin.uni-halle.de/lehre/dorothea-erxleben-lernzentrum-halle-delh/leistungsspektrum/digital-healthcare-hub/vipatalk>
15. Kononowicz AA et al. Virtual patient simulations in health professions education: systematic review and meta-analysis. J Med Internet Res 2019. <https://jmir.org/2019/7/e14676/PDF>
16. Systematic review of virtual patients and undergraduate clinical reasoning. BMC Med Educ 2022. <https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9098350/>
17. zm-online, 25 February 2026: Hier trainieren die Studierenden Arzt-Patienten-Gespräche mit KI (Würzburg KIPS). <https://www.zm-online.de/news/detail/hier-trainieren-die-studierenden-arzt-patienten-gespraeche-mit-ki>
18. AAMC, AI Competencies Across the Learning Continuum (October 2026). <https://www.aamc.org/about-us/medical-education/cbme/publication/ai-competencies-across-learning-continuum>

Bracketed numbers prefixed "research/10" refer to the reference list of `docs/research/10-psychiatric-interviews.md`.
