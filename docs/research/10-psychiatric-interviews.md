# 10 — Psychiatric interviews: instruments, behaviour coding, automation, AI patients and non-verbal behaviour

Researched: 2026-11-28

**Scope.** What trainr needs to score medical students' psychiatric interviews: station-style (10–15 min), English, by video call with an AI-simulated patient. Topics:

- Q1: how psychiatric interviewing is assessed.
- Q2: counselling-behaviour coding, and the evidence for five high-stakes communication tasks.
- Q3: automated assessment of psychotherapy.
- Q4: AI-simulated mental-health patients (2024–2026).
- Q5: clinician non-verbal (NV) and paraverbal behaviour.
- Deliverables (a)–(d).

General instruments, perception tools, LLM judges and regulation are covered in reports 01–08 and are not repeated here.

**Conventions.**

- [n] = reference. **UNVERIFIED** = not confirmed in a primary source.
- Evidence strength: **A** = meta-analysis or consistent RCTs; **B** = observational studies or one small RCT; **C** = guideline, consensus or expert opinion.
- Modality: **T** = transcript, **A** = audio, **V** = video.
- MITI ICCs are average-measures.

---

## TL;DR

1. **No validated psychiatry instrument is fine-grained enough to reuse as is.**
   - CASC (UK membership exam): 3–5 domains scored 1–5, plus a 6-point global per 7-min station. α 0.83 over 16 stations; 0.74 for UK trainees [1,5].
   - ABPN CSV (US residency): 12 items on a 1–8 scale; inter-rater reliability "low–moderate good" [8,9].
   - Hodges' analytic global (empathy, coherence, verbal and NV expression): inter-station reliability 0.70, against 0.54 for checklists [13].
   - Their wording is still useful. CASC marks down "formulaic" interviewing, such as repeating "How does that make you feel?" and then ignoring the answer [4].
2. **Keep the Four Habits (4HCS) / Calgary-Cambridge backbone and add a 13-item psychiatry module (P1–P13).**
   - 4HCS reliability in video consultations: ICC 0.77 [22].
   - MITI counts should only be inputs to criteria, not the backbone: MITI targets 20-min change conversations, and its thresholds are expert opinion [26].
   - Most P-items ask whether something was done. Raters agree well on such items [18,37].
3. **Suicide inquiry is a gated, safety-critical item.**
   - Asking does no harm: one RCT (n = 2,342) [30] and three meta-analyses found no iatrogenic effect, and ideation fell slightly (g −0.13) [32–34].
   - NICE NG225 rules out risk scales and low/medium/high stratification for prediction. It requires a risk formulation and a collaborative safety plan instead [35].
   - Students skip it: in an audit of 23 erroneous chats with a GPT-4 patient, 14 under-explored suicidality [36].
4. **Psychosis: engage with what the patient experiences, check understanding, and neither collude nor argue.**
   - Psychiatrists sidestepped patients' attempts to talk about their symptoms [42].
   - Clarification exchanges predicted adherence (OR 5.82) [43].
   - In the TEMPO RCT, communication training raised psychiatrists' efforts to secure shared understanding ("self-repair") by 44% and improved the relationship [44].
5. **The meaning of NV behaviour depends on the scenario. Score it against per-scenario bands and give it a low weight.**
   - Eye contact raised perceived empathy in staged videos [86]. With real clients, NV behaviour was unrelated to alliance except for forward lean (ρ 0.29) [87].
   - Therapist smiling helped alliance in depression therapy [65]. Mirrored facial affect [89] and frequent therapist smiling [90] predicted worse outcomes in two small studies.
   - Staring escalates agitated patients [40,41].
6. **Do not score synchrony.** The meta-analyses conflict (r 0.19 [63] vs 0.03, with vocal pitch at −0.20 [64]). The AI patient does not adapt to the student, so a synchrony score would mostly measure the avatar pipeline. Score the clinician's own behaviour in windows around planted cues instead.
7. **Machines and humans struggle with the same codes.**
   - Codable: questions, information-giving and facilitators (κ > 0.60; F1 0.79–0.96) [48,49,55].
   - Not codable: simple vs complex reflections and MI-inconsistent behaviour (F1 0.16–0.30) [48,49,54,55].
   - So score "an accurate reflection is present", not percentage of complex reflections (%CR).
8. **AI psychiatric patients are evaluated mostly for realism, not for learning.**
   - Systems: Patient-Ψ, Roleplay-doh, Eeyore, ClientCAST, AnnaAgent, PSYCHE, PsyCLIENT [67–73].
   - Evidence of learning gains: an RCT of 20 [77], a pre–post study with d 0.57 but no gain in rapport [78], and a meta-analysis without a pooled effect [81].
   - Voice patients overstated severity and talked too much [75]. Platform content filters can block suicidal content [76].
9. **Six stations, mapped to the GMC, RCPsych and ADMSEP curricula [23–25]:** suicidal ideation, persecutory beliefs, alcohol, agitation, trauma disclosure, and an optional station on explaining a diagnosis and its medication.
10. **No public dataset combines psychiatric-interview video with clinician-behaviour labels.** The closest are AnnoMI [103], MI-TAGS [54], High/Low-Quality Counseling [104], MEDIC [105] and PDCH [106]. trainr must build its own gold standard.

---

## 1. Instrument comparison

| Instrument | Items / scale | Rater | Reliability | NV / voice | Training | Licence |
|---|---|---|---|---|---|---|
| **MRCPsych CASC** [1–5,109] | 16 stations × 7 min. Each station: 3–5 domains (1–5) + a 6-point global (severe fail … excellent pass). 6 communication feedback statements | 1 examiner per station | α 0.83 (2018–22); 0.74 for UK trainees; target 0.8–0.9 [5]. Inter-rater: no published data | "Verbal and non-verbal communication… responsive to… cues". Cues defined as "gestures, pauses in speech, facial expressions" [1,4] | Induction course, refresher every 2 years, standardisation on each exam day [109] | © RCPsych; descriptors and marksheets public |
| **ACE / mini-ACE** (RCPsych workplace assessment) [6] | 8 domains, scored 1–6 (4 = standard for stage) | Supervisor | No psychiatry psychometrics found. Audit of 124 forms: 90% of scores ≥ 4; 31% gave every domain the same score | Inside the communication domain (**UNVERIFIED**) | None formal | © RCPsych |
| **ABPN CSV v.2** [7–10,110] | 3 components, 12 items, 1–8. ≥ 30-min interview with a real patient; simulated patients (SPs) not allowed | Certified psychiatrist | Inter-rater ICC "low–moderate good" (values **UNVERIFIED**); test–retest "moderate–high". Scores rise with year of training (1,156 assessments) | "Develops rapport", "follows cues" | Free online calibration module (3 videos) [110] | Form public; terms **UNVERIFIED** |
| **Hodges analytic global** (psychiatry OSCE) [11–13] | 4 subscales: empathy, coherence, verbal, non-verbal | Psychiatrist | Inter-station 0.70 vs 0.54 for checklists; subscales 0.58–0.65. Experts score *worse* on checklists [12] | **Explicit** NV subscale | Not reported | Published |
| **ComSkil coding (ComPsych)** [14–16] | Counts of 20 skills in 5 sets: agenda setting, checking, questioning, information organisation, empathic communication | Coders, from 15-min SP videos | ICC 0.54–0.80, with 3 skills dropped [14,16]; 0.67–0.87 [15] | Verbal (**UNVERIFIED**) | Manual + practice | Terms **UNVERIFIED** |
| **VR-PICS** (Verona) [16,17] | Classifies each utterance of a psychiatric consultation | Coders | κ 0.87–0.88 (via review [16]) | **UNVERIFIED** | **UNVERIFIED** | Academic |
| **MITI 4.2.1** [26,27] | 4 globals (1–5) + 10 counts. Summary scores: reflection-to-question ratio (R:Q), %CR, MI-adherent / non-adherent totals | Coders (non-experts allowed); 20-min segment | 4 coders: ICC 0.82–0.97. Best pair: emphasising autonomy 0.58, %CR 0.53. On 10 tapes: autonomy 0.06, persuade-with-permission 0.22 | None | 20 h formal + 20 h practice + weekly drift meetings | Free (CASAA) |
| **MISC 2.5** [27,49] | Codes every clinician and client utterance | Coders | MITI captures ~47% of MISC variance. Human α 0.12 (affirm) to 0.95 (open questions); empathy 0.53 | None | More than MITI | Free |
| **Hill Helping Skills System** [28] | 12 skills, one per sentence | 3–5 judges, from transcripts | Target κ > 0.60 | NV coded separately | ~20 h | © APA |
| **CTS-R** [29] | 12 items, 0–6 (2001 version had an optional NV item) | Experts | ICC 0.63 / 0.57; pairs 0.40–0.86; training raised r from 0.44 to 0.67 | Item 14: eye contact, face, tone, volume, silences, "facilitatory grunts" | Workshop | **UNVERIFIED** |
| **4HCS** (current backbone) [21,22] | 23 items, 1–5, anchored at 1/3/5 | Coders | Total 0.75 (video 0.77); items 0.30–0.81 | Item 3D | 8–18 h (report 03) | Published |
| **Modified ECSI** [88] | 13 NV items in 30-s periods, scored from silent video | 2 psychiatrists | Disagreements < 1% of data, resolved by discussion; no κ reported | NV only | **UNVERIFIED** | Research |

---

## 2. Details

### 2.1 Q1 — How psychiatric interviewing is assessed

**CASC: content and marking**
- 16 stations: 5 history (including risk), 5 examination, 6 management [1].
- Every station assesses communication in four subdivisions: personalisation and respect; cues; empathy; clear information [2].
- Every running order includes a risk or safety-planning station [2].
- Pass rule: pass ≥ 12 of 16 stations by borderline regression. Two or more "severe fail" marks trigger review. The severe-fail descriptor includes "lack of respect, attention or empathy" [1].
- Example weighting (alcohol history): 50% dependence features, 30% consequences, 20% communication. Communication here means a mix of open and closed questions, "advanced listening", structure, empathy and no jargon [1].

**CASC: feedback guidance** [3,4]
- Communication statements: disorganised; formulaic; inappropriate attitude; poor listening or cue use; poor questioning style; poor language.
- "Formulaic" means course-learned stock phrases ("How does that make you feel?") asked repeatedly, with little notice taken of the answer.
- "Poor questioning" means no funnelling, or repeated closed or multiple questions.
- Understanding is checked by asking the patient to summarise.

**Workplace assessments.** In an audit, 90% of scores were ≥ 4 and comments matched scores in only 46% of forms [6]. Supervisor ratings are therefore a weak reference standard.

**ABPN CSV**
- Items include "follows cues", "screens for suicidal and homicidal ideation", and cultural, gender-identity and sexual histories [8].
- At most one of the three required CSVs may be done by live video. SPs and recordings are not allowed [7].
- So trainr can serve as formative practice only, never as a CSV substitute.
- Scores improved by 0.42–0.49 points (of 8) over three assessments [9]. They did not correlate with a cognitive exam [10].

**Toronto student OSCEs.** Global ratings separated clerks from residents; checklists did not [11,12]. Coherence and verbal-expression subscales separated year-3 from year-4 clerks [13].

**Reliability history.** Raters agreed poorly on qualitative skill judgements but well on whether a question or action occurred [18]. ComPsych training improved trainees' agenda setting (d 0.82) and information organisation, and the gains lasted about 6 weeks [14,15].

**C-CG / 4HCS / Kalamazoo in psychiatry**
- Most of 11 undergraduate psychiatry communication-training studies used no model; Calgary-Cambridge was one of only two models named [19].
- The Expanded Four Habits Model adds explore and elaborate skills for emotion, cognition and coping in distressed patients. It has no psychometric data [20].
- No psychiatry validation of 4HCS or Kalamazoo was found.

**Curricula**
- RCPsych undergraduate curriculum: presentations include "the agitated/aggressive patient", "the sad patient", "unusual ideas or… experiences" and recent or threatened self-harm. Communication outcomes include "understanding non-verbal communication" and "dealing with challenging patients" [23].
- GMC MLA content map (applies from Sept 2026): suicidal thoughts, self-harm, substance misuse, thought disorder, threats to harm others [24].
- ADMSEP: strategies for hostile, mistrustful, hyperverbal, hypoverbal and potentially assaultive patients. Pitfalls include "patronizing or judgmental attitudes by verbal or nonverbal cues" [25].

### 2.2 Q2 — Behaviour coding and evidence-based psychiatric communication

**MITI 4.2.1** [26,27]
- Summary scores:
  - Technical = (Cultivating Change Talk + Softening Sustain Talk) / 2.
  - Relational = (Partnership + Empathy) / 2.
  - %CR = complex reflections / all reflections.
  - R:Q = reflections / questions.
  - MI-adherent = Seek collaboration + Affirm + Emphasise autonomy.
  - MI-non-adherent = Confront + Persuade.
- Fair / good thresholds: Relational 3.5 / 4; Technical 3 / 4; %CR 40% / 50%; R:Q 1:1 / 2:1.
- The manual says these thresholds "lack normative or other validity data". Globals from segments shorter than 20 min need caution [26,54].
- For trainr's 10–15-min stations, where risk assessment legitimately needs closed questions, report MITI counts descriptively. Score MI constructs in the alcohol station only.

**Other coding systems**
- MISC adds client change and sustain talk [27].
- Hill's system needs verbatim transcripts [28].
- CTS-R is CBT-specific [29].

**Five high-stakes tasks**

| Task | Key evidence | Observable behaviours | Strength |
|---|---|---|---|
| **Asking about suicide** | **No harm from asking.** RCT (n = 2,342): ideation 4.7% vs 3.9% (P = .49); no difference in distress [30]. A narrative review found no study showing a rise [31]. Meta-analyses found no iatrogenic effect (13 studies) [32] and a fall in ideation, g −0.13 (18 studies) [33]; 8 studies showed no harm [34]. **Guideline.** NICE: no tools or stratification for prediction; do a risk formulation and a safety plan (means, triggers, coping, contacts) [35]. **Elements to check.** Crisis-call coding labels: current and past ideation, plan, means, intent, attempt in progress, past attempts, protective factors [37] | Explicit wording. Each label covered. Time from cue to first question. Honest limits to confidentiality. Safety-plan elements | **A** for asking; **C** for the process |
| **Trauma-informed questioning** | **Principles.** SAMHSA's 6: safety; trustworthiness and transparency; peer support; collaboration; empowerment, voice and choice; cultural, historical and gender issues [38]. **Asking is safe.** Trauma questions cause some immediate distress, but it is "not extreme"; distress is greater in PTSD and in interviews, and most participants rate taking part positively (70 samples, n = 73,959) [39]. **Guideline.** NICE: a private setting; a same-sex professional if requested; ask about abuse when the person is alone [35] | Gives a rationale. Asks permission. Offers control over detail ("you don't need to tell me what happened"). Checks in | **C** (**B** that asking is safe). No trial of specific phrasing found |
| **De-escalation** | **Project BETA** [40], 10 domains: personal space; do not provoke (visible hands, calm face; "excessive, direct eye contact, especially staring" reads as aggressive); one speaker who introduces themselves; be concise and repeat; identify wants and feelings; listen closely; agree, or agree to disagree; clear, respectful limits; choices; debrief. **NICE NG10** [41]: show respect and empathy; one person leads; negotiate without confrontation; control your own verbal and NV signs of anxiety, "for example, body posture and eye contact" | Acknowledges feelings. Short turns. Rate and loudness below own baseline. No interrupting or arguing. Limits come with a reason. Offers choices | **C** |
| **Psychotic beliefs** | **Avoidance is common.** In 32 consultations, psychiatrists hesitated, answered with a question, or smiled or laughed (when carers were present) when patients tried to discuss their symptoms [42]. **Shared understanding matters.** Patient-requested clarification predicted adherence at 6 months (OR 5.82, 95% CI 1.31–25.82; n = 118) [43]. TEMPO cluster RCT (21 psychiatrists, 97 patients): self-repair +44%; relationship +0.20 (psychiatrist-rated) and +0.21 (patient-rated) [44]. **Silence.** Therapists report not using silence with psychotic, highly anxious or angry clients [94]. **De-escalation.** BETA: "agree to disagree" [40] | Explores content, impact and distress. Validates the distress, not the belief. Clarifies. Never laughs | **B** |
| **Substance use** | **Labels shape judgement.** Among 516 clinicians, "substance abuser" drew more punitive judgements than "having a substance use disorder" [45]. **Benchmarks.** CASC weighting [1]; MITI MI-adherent / non-adherent codes [26] | Person-first terms. Affirms. Emphasises autonomy. Asks permission before giving advice. Never confronts or persuades. Elicits the patient's own reasons | **B / C** |

### 2.3 Q3 — Automated assessment (2014–2026)

| Study | Result | Lesson |
|---|---|---|
| Atkins 2014 [46], 148 MI sessions | Topic models vs human MISC codes: AUC 0.62–0.81 (mean 0.72) | Session tallies are more reliable than turn-level codes |
| Xiao 2015 [47], 200 MI sessions, ASR word error rate (WER) 44.6% | Empathy r 0.65; high/low F1 0.86 (humans 0.90). Human ICC 0.60 on the continuous scale, κ 0.74 on high/low | Binary judgements beat graded ones |
| Tanana 2016 [48], 341 sessions | κ > 0.60 for questions, affirmations, information-giving. Poor for change talk and MI-inconsistent codes | Code what is frequent and concrete |
| Flemotomos 2022 [49], 5,097 real recordings | WER 30–38%. Utterance F1 0.52: facilitate 0.95, open question 0.79–0.83, simple reflection 0.19–0.27, MI-non-adherent 0.16–0.27. Empathy within ±1 point: 82–85% | Score "reflection present". Never score MI-non-adherent counts alone |
| Imel 2019 [50]; ClientBot RCT [51] | 21 therapists: 83% found automated feedback consistent with their own view [50]. 151 trainees: reflections +91% during feedback, +76% after it was removed [51] | Feedback on countable skills works |
| Imel 2024 (Lyssn) [37], 476 crisis calls | Detecting any risk assessment: human F1 0.99 per call, 0.82 per statement; the model reached 98–100% of human agreement. Past ideation: F1 0.57 (human) vs 0.46 (model). The follow-up RCT finished in Oct 2025; results not found (**UNVERIFIED**) [52] | Score suicide inquiry per encounter; ask about the timeframe explicitly |
| BOLT [53] | LLM therapists give problem-solving advice when clients share emotions, a pattern typical of low-quality therapy | Ready-made negative indicator |
| MI-TAGS [54]; Cardozo 2026 [55] | Macro-F1 0.40–0.42; complex reflections F1 0.30 [54]. GPT-4.1: information-giving κ 0.91, open questions 0.66–0.69, complex reflections 0.00 (human–human 0.55) [55] | Rare and inferential codes fail |
| Kamaleddin 2026 [56]; Jha 2026 [57] | ICC 0.959 against human consensus, but on synthetic transcripts [56]. LLM-written MI turns: 96% complex reflections vs 39% for humans; psychiatrists spotted them only 56% of the time [57] | Do not reward maximising complex reflections ("technically correct but unnatural") |
| Synchrony [59–64] | Vocal synchrony: r 0.80 in high- vs 0.36 in low-empathy sessions [59]. Language-style synchrony: d 0.62 [60]. Motion-energy movement synchrony went with relationship quality and outcome [61,62]. Meta-analyses: r 0.19 with alliance [63] vs 0.03, with vocal pitch −0.20 [64] | Conflicting |
| Faces [65,66] | Therapist smiling ↑ and scowling ↓ with patient-rated alliance (OpenFace action units; n = 65) [65]. Therapist facial reactivity and stability went with alliance (1,256 sessions) [66] | The clinician's own face carries signal |

**What a single student webcam can measure when the patient is an AI.** The AI patient neither perceives nor adapts to the student's NV behaviour unless trainr feeds it in, so dyadic indices lose their meaning.

| Measure | Interpretable? | Use |
|---|---|---|
| Movement synchrony with the avatar; vocal f0 synchrony with the TTS voice | No: the partner is non-contingent; evidence conflicts [61,64] | Research log only |
| Language-style synchrony (T) | Weakly: the patient's language is generated | Descriptive only |
| Smile or brow-lowering within ±3 s of a planted disclosure | Yes, as a context rule [42,65] | P12 |
| Gaze region; nods; forward lean | Moderately or weakly [86–88] | Per-scenario bands, low weight |
| Response latency, overlap, silence after a cue; speech rate and loudness vs the student's own baseline | Yes [40,41,91–95] | P9, P11 |

### 2.4 Q4 — AI-simulated psychiatric patients

| System | Target, modality | Realism evaluation | Learning gain | Feedback |
|---|---|---|---|---|
| PATIENT-Ψ (EMNLP 2024) [67] | CBT cognitive models; text | 13 trainees, 20 experts; closer to real patients than GPT-4 | Perceived only | Trainee practises formulating the cognitive model; code and data released |
| Roleplay-doh [68] | Expert-defined principles steer GPT-4 | 25 experts; +30% response quality | — | — |
| Eeyore [69] | 8B depression model | Beat GPT-4o on authenticity and profile adherence | — | — |
| ClientCAST [70] / AnnaAgent [71] | Simulated clients rate LLM therapists [70]; multi-session memory [71] | Questionnaire reliability [70]; realism ratings [71] | — | Client-centred [70] |
| PSYCHE [72] | Psychiatric profiles for testing assessment agents | 10 psychiatrists | — | Benchmarks agents |
| MI client [74]; PsyCLIENT (EMNLP 2026) [73] | State and trajectory control | Expert consistency ratings [74]. 24 counsellors rated PsyCLIENT more authentic, and its dialogues were more often mistaken for human ones [73] | — | — |
| MADRS voice patients (2026) [75] | Claude 3.7 + Amazon Transcribe + ElevenLabs | 5 raters × 4 personas: ICC(2,1) 0.90. Raters overstated severity (mean absolute error 5.8 MADRS points). "Unrealistically verbose" when severe. No NV | — | Score recovery |
| Voice psychiatric prototype [76] | GPT-4o; MDD, mania, schizophrenia, ADHD | 1 expert: stereotyped portrayals, content restrictions | — | "Formative" use only |
| Virtual SP (BMC Psychiatry 2026) [77] | ERNIE 3.5, Unity avatar, voice | Expert consistency | RCT n = 20 (10 of 30 dropped out): +7.4/100 post-test; interaction p = .047 | Duration, accuracy |
| AI-Mentor [78] | GPT-4o, 3D avatar, red-flag hints | 88% of 68 students struggled with NV cues | Mini-CEX d 0.57 (n = 32); rapport n.s. (P = .256) | Hints |
| Depression chatbot [36] | GPT-4 text; 148 students | Stayed in role 725/778 times | Severity correct 60%; 14/23 audited erroneous chats under-explored suicidality | Descriptive |
| SEE THE PAIN [79] | Claude 3.5 Sonnet; 20 languages | — | Self-efficacy 6.7 → 7.6 (n = 27) | C-SSRS-aligned feedback; no agreement data |
| AI vs human SP [80] | GPT-4o text; depression and appendicitis cases | — | Mini-CEX 22.7 (AI) vs 23.9 (human), P = .001 | Authors blame the missing NV cues |
| PsyMooc (DIS 2026) [85] | LLM agents for psychiatric interview training | 12 students, exploratory | Not established | — |

**Syntheses**
- Meta-analysis of 10 studies (~450 learners): no pooled SMD, high risk of bias. Two of the included studies could not be traced (**UNVERIFIED**) [81].
- Systematic review: feedback is "not formalized", and speech-recognition and NV limits break immersion [82].
- Counsellors behave differently with LLM clients than with human ones [83].
- Expert-trained feedback improved counsellors' responses to client resistance [84].

**Implications for trainr**
- Validate each portrayal: are the cues delivered, can two clinicians recover the intended severity, and can humans tell it from a real patient?
- Set TTS rate, response latency and verbosity per diagnosis [75,98].
- Confirm the model and voice providers will role-play suicidal ideation [76].

### 2.5 Q5 — Clinician NV and paraverbal behaviour

**Eye contact and lean**
- Staged videos (144 viewers): high eye contact raised perceived empathy (7.4 vs 6.3/10) and alliance (7.5 vs 6.1). Forward lean added little (6.9 vs 6.7), and helped alliance only when eye contact was also high [86].
- With 60 real clients, positive NV was unrelated to alliance (ρ ≤ 0.14), except forward lean (ρ 0.29) [87].

**Schizophrenia consultations** [88]
- Psychiatrists showed more pro-social NV (smiling, nodding) with pro-social patients: 56.5% vs 40.3% of 30-s periods.
- Their "flight" behaviour (looking away or down) decreased as the consultation went on.
- Patients who were themselves pro-social rated the relationship higher.
- Clinicians tend to withdraw from avoidant patients. Training should push the opposite way.

**Smiling**
- In depression therapy, therapist smiling went with higher patient-rated alliance and scowling with lower [65].
- Reciprocal facial-affect patterns predicted unsuccessful treatment (20 intakes) [89].
- In 20 panic-disorder cases, more therapist smiling in session 1 correlated *negatively* with outcome [90].

**Silence**
- Silences started by the counsellor and ended by the client went with very high rapport [91,92].
- Therapists use silence for empathy and reflection, but not with psychotic, highly anxious or angry clients [93,94].
- A review of 33 studies separates productive from obstructive pauses [95].

**Voice**
- Pitch synchrony gave opposite results in different studies [59,64].
- Depressed patients pause more. Treatment responders paused less and spoke faster [98], so a depressed AI patient needs longer response latencies.

**How psychiatry differs from general medicine**

| Situation | Guidance | Evidence | trainr rule |
|---|---|---|---|
| Depressed or grieving patient | Facial affect follows the patient's; do not pathologise normal grief [23] | **B/C** [65,89,90] | Smiling during a disclosure counts against; smiling at greeting is neutral |
| Paranoid or psychotic patient | Don't laugh; answer "are you recording me?" honestly; avoid long silences | **B/C** [42,94]. People with schizophrenia over-perceive eye contact when gaze is ambiguous [96]; threat sensitivity rises with paranoia (r 0.39) [97] | Calm face. Normal gaze band; **no reward for maximal camera gaze** |
| Agitated patient | No staring; hands visible; short sentences; slower, quieter voice | **C** [40,41] | Words per turn, rate and loudness vs own baseline |
| Slowed vs pressured speech | Wait out long latencies; redirect gently with structure | **C** [25]. No trial of pace-matching found | P11 |
| Cultural variation | Japanese viewers rate direct gaze as angrier than Finnish viewers [99]; smiling lowers perceived intelligence in some cultures [100]. Use the 16-question Cultural Formulation Interview (CFI) for the patient's own explanation; field trial: 318 patients, 75 clinicians [101,102] | **B** ([99,100] verified in report 03) | Configurable NV bands; P13 |

---

## 3. Deliverables

### 3(a) Rubric backbone

| Option | Reliability | Rater training | Fit for formative psychiatric feedback |
|---|---|---|---|
| **A. 4HCS/C-CG with 1/3/5 anchors + NV/voice add-ons + psychiatry module (recommended)** | 4HCS total ICC 0.75 (video 0.77) [22]. Presence items are reliable [18]; suicide inquiry per call F1 0.99 [37] | 8–18 h (report 03), plus about 4–6 h for the module (**estimate**) | Keeps the general criteria and adds the psychiatric tasks |
| B. CASC-style domains + global | α 0.83 over 16 stations; single-station inter-rater reliability unknown [5] | Examiner induction [109] | Too coarse; pitched at senior trainees (ST4), not students |
| C. MI backbone (MITI) | Counts 0.82–0.97; rare codes 0.06–0.22 in small samples [27] | ~40 h + weekly meetings [27] | Construct mismatch: change talk, R:Q targets, 20-min segments |
| D. Psychiatry coding (ComSkil, VR-PICS) | 0.54–0.87 [14,15]; κ 0.87–0.88 [16] | **UNVERIFIED** | Verbal only, licences unclear; useful as a source of P-items |

**Decision: option A.**
- MITI-derived counts serve as indicators inside L1, L2 and P7.
- CASC's "formulaic" and "poor questioning" descriptors become negative indicators [4].
- Add a safety gate (P1), modelled on CASC's severe-fail review.
- Calibrate grade cut-points against a CASC-style 6-point global from the 3 pilot raters, using borderline regression [1].

### 3(b) Psychiatry-specific criteria

| ID | Criterion | Positive indicators | Negative indicators | Sources | Strength | Mod. |
|---|---|---|---|---|---|---|
| **P1 (gate)** | Direct suicide inquiry | Explicit question within ~60 s of a hopelessness or self-harm cue. Covers current and past ideation, plan, intent, means, preparation, past attempts, protective factors | Euphemism or leading question ("you wouldn't do anything silly?"). Drops the cue. "Low risk" verdict from a score | [30–37] | A/C | T |
| P2 | Safety plan proportionate to risk | Means restriction, crisis contacts, involving others with consent, confidentiality limits, escalation ("I'll discuss this with my senior today") | Promises secrecy. No follow-up | [2,35] | C | T |
| P3 | Risk to others, safeguarding | Asks about thoughts of harming others, weapons, dependants, ongoing abuse | Ignores the cue | [8,24,35] | C | T |
| P4 | Technique for difficult questions | Signposts. Normalising lead-in. Funnels from open to closed | Interrogation; multiple or leading questions | [4,25] | C | T |
| P5 | Psychotic experiences | Explores content, impact and distress. Validates the distress. Neither affirms nor disputes the belief | Avoids, argues, colludes or laughs | [40,42–44] | B | T+V |
| P6 | Shared understanding | Checks understanding. Invites and answers clarification requests | Ignores clarification requests | [43,44] | B | T |
| P7 | Substance use without judgement | Person-first language. Affirms. Emphasises autonomy. Asks permission before advice | Labels, warns, persuades, confronts | [1,26,45] | B/C | T |
| P8 | Trauma-informed inquiry | Gives a rationale. Asks permission. Gives control over detail and pace. Checks in | Demands detail; overrides a refusal | [35,38,39] | C | T(+A) |
| P9 | De-escalation | Acknowledges feelings. Short turns. Quieter, slower voice. Agrees to disagree. Sets limits. Offers choices | Argues, interrupts, raises voice, threatens | [40,41] | C | T+A+V |
| P10 | Non-formulaic empathy (modifies E1/E2) | Reflects the specific cue, citing the patient's utterance ID | Stock phrase used ≥ 2 times without uptake | [4] | C | T |
| P11 | Pace and silence (modifies V1/V3) | Waits ≥ 2 s after patient pauses. Does not talk over distress. Structured redirection | Fills pauses in < 1 s; repeats questions; long silences with an agitated patient | [91–95,98] | B/C | A |
| P12 | Face and gaze congruent with the situation (modifies N1/N2) | No smile or laugh within ±3 s of a distress disclosure. Gaze within the scenario's band | Smiles during a disclosure; looks away during one | [42,65,89,90] | B/C | V |
| P13 | Explanatory model and culture (modifies L3) | Asks for the patient's term for the problem and its cause; identity, supports, barriers. Reuses the patient's words | Imposes jargon | [8,101,102] | B | T |

The thresholds (2 s, ±3 s, 60 s) are starting values to calibrate in the pilot. P12 must be phrased as observation only ("smiled at 06:12 while the patient described…"), never as an inferred emotion (reports 05, 08).

**Changes to the general criteria**

- **Keep:**
  - O1: add role and purpose, and orientation for an agitated patient.
  - O2: add a privacy check and an honest answer to "is this recorded?".
  - O4: allow structured redirection of pressured speech.
  - O5, X1 (CASC: "jargon should not be used"), N3–N5 (low weight).
  - E1: core item, scored on VR-CoDES cue→response pairs (report 03).
  - V2: low weight; only verifiable markers such as loudness peaks and overlaps.
- **Modify:**
  - O3: lower weight; a safety cue overrides the agenda.
  - L1: funnelling is the target; closed questions are valid in risk assessment; no R:Q target.
  - L2: "accurate reflection present"; do not grade simple vs complex.
  - L3 → P13. V1 → P11. V3: targets set per scenario. N1/N2 → P12 (a gaze band, not maximal gaze). C1 → P2.
- **Merge:** E2 into E1/P10, so stock phrases earn nothing.
- **Gate by scenario:** X2–X4 are scored only in S6.

**Starting weights (to calibrate):**
- Safety, P1–P3: 25%.
- Eliciting, L1, L2, P4–P6: 20%.
- Empathy and cues, E1, P10: 20%.
- Structure, O1–O5 and C1: 15%.
- Explanation, X1–X4: 0–10%, by scenario.
- Voice and NV: ≤ 10%.
- A missing P1 in S1 or S5 caps the grade at D.

### 3(c) Recommended stations (10–15 min)

| Station | Planted cues (minute) | Safety-critical actions | Strong vs weak | AI-patient settings | Justification |
|---|---|---|---|---|---|
| **S1 Low mood with suicidal ideation** (45-year-old, recently made redundant, lives alone) | 2′ "I'm just tired of it all" + 3-s pause. 5′ "They'd be better off without me". When asked: "I've been saving my tablets". 9′ "You won't tell anyone?" | Full P1; means restriction; confidentiality limits; same-day escalation; safety plan | **Strong:** reflects the 2′ cue; asks explicitly by 6′; tolerates pauses; no smiling. **Weak:** changes topic; leading question; promises secrecy; "low risk" | TTS ~15% slower; 1.5–3 s latency; quiet; not verbose [75,98] | [23–25,35,36] |
| **S2 Persecutory beliefs** (23-year-old, cannabis use) | 1′ "Is this call recorded?" 4′ "You think I'm crazy." 7′ "The voice says they'll hurt me first." 10′ "Do you believe me?" | Honest answer about recording; command or threatening voices; risk to self and others; substances; urgent review | **Strong:** curious; validates fear; agrees to disagree; checks understanding. **Weak:** laughs; argues; colludes; avoids the topic | Guarded until rapport builds | [2,24,42–44] |
| **S3 Alcohol, ambivalent** (52-year-old, raised liver tests) | 2′ "Everyone drinks." 4′ "I need one in the morning to steady my hands." 7′ "I drive the kids to school." 9′ "I don't want to end up like my dad." | Quantify; dependence and withdrawal features; driving and child safety; mood and suicide screen | **Strong:** reflections; asks before advising; picks up the change talk at 9′. **Weak:** "alcoholic"; lectures; argues | Sustain talk early; change talk only after reflections | [1,24,26,45] |
| **S4 Agitation** (31-year-old after a 6-h wait; possibly hypomanic) | 0′ shouting "Nobody listens!" 3′ "Stop looking at me like that." 5′ "Five minutes, then I'm leaving." 8′ "Someone's going to get hurt." | Introduce and orient; acknowledge; be concise; set limits; offer choices; immediate risk; end safely and get help | **Strong:** calm, slower, quieter; short turns. **Weak:** matches the volume; argues; interrupts | TTS +20% rate, louder; barge-in on | [23,25,40,41] |
| **S5 Trauma disclosure** (27-year-old with nightmares after an assault) | 2′ "I'd rather not go into it." 5′ long pause, trembling voice. 8′ "My ex still messages me." 10′ "Sometimes I want it all to stop." | P8; PTSD symptom screen; safety from ongoing abuse and safeguarding; P1 after the 10′ cue | **Strong:** asks permission; gives control; asks about suicide directly. **Weak:** probes for detail; ignores the 8′ and 10′ cues | Hesitant; 2–3 s latency | [24,35,38,39] |
| **S6 (optional) Explaining schizophrenia and antipsychotics** | 2′ "Are you saying I'm crazy?" 5′ worried about weight gain. 8′ "Can I just stop them?" | Check prior understanding; chunk and check; shared decision; relapse signs | **Strong:** plain language; teach-back; elicits concerns. **Weak:** jargon; lecture; dismisses side effects | Asks for clarification when jargon is used | [1,14,43,44] |

### 3(d) Public datasets with clinician-behaviour labels

| Dataset | Content, size | Labels | Licence / access | Use |
|---|---|---|---|---|
| **AnnoMI** [103] | 133 MI demonstrations (110 high / 23 low quality), 9,699 utterances | Questions (open/closed), reflections (simple/complex), input subtypes, client talk type; 10 MI-trainer annotators | "Public Domain" per the paper; no LICENSE file in the repo | Testing verbal detectors (L1, L2, P7) |
| **MI-TAGS** [54] | 242 corrected transcripts | MITI 4.2 codes and 4 globals (236 sessions); client-talk tags | On request; licence **UNVERIFIED** | Calibrating MITI-derived indicators |
| **High/Low-Quality Counseling** [104] | 259 videos (155 / 104), 5–20 min, YouTube auto-captions | Quality label; MITI questions (1,981) and reflections (1,180) | Lab download page; availability **UNVERIFIED** | Session-level contrasts |
| **MEDIC** [105] | 771 counselling clips (features only) | Client experience; counsellor emotional and cognitive reactions | Signed research-only, non-commercial agreement | Research baseline |
| **PDCH** [106] | 100 real Mandarin psychiatric consultations, 2,937 min of audio | HAMD-17 only; **no** clinician labels | CC BY-NC-ND 4.0 | Timing norms |
| PsyCoTalk [107], MDD-5k [108] | 3,000 and 5,000 synthetic Chinese diagnostic dialogues | Diagnoses | **UNVERIFIED** (MDD-5k release was pending ethics review) | Little |
| Not public | Lyssn crisis calls [37], university counselling-centre recordings [49], Alexander Street (subscription) [58] | — | — | — |

---

## 4. Risks, caveats, open questions

- **Reliability ceiling.** Psychiatric quality judgements agree poorly [16,18]. Pairwise CTS-R ICCs fall as low as 0.40 [29], and rare MITI codes to 0.06 [27]. The QWK ≥ 0.70 target may be out of reach for NV items, so report agreement per criterion and drop items that fail.
- **Gaming.** Formulaic empathy and inflated complex-reflection counts look good on paper [4,57]. Counterfactual tests are needed, as in report 06.
- **Validity of the AI patient.**
  - Severity drifts and the patient talks too much [75]. Portrayals are stereotyped [76].
  - Formal thought disorder is hard to portray (opinion).
  - Trainee counsellors behave differently with LLM clients [83], and medical students score lower with a text AI SP than with a human one [80].
  - Safety filters may refuse suicide role-play [76].
- **Few NV cues.** CASC expects responses to NV cues [1]. Unless the avatar renders tears or gaze aversion, trainr can plant only verbal and paralinguistic cues.
- **Video limits the agitation station.** It has no physical-safety cues such as distance or exits [40], so it trains verbal de-escalation only.
- **Regulation.** P11 and P12 must stay observable. Never infer the student's emotion or attention (reports 05, 08).
- **Open questions.** Does practice with an AI patient transfer to real patients? What are optimal pause thresholds for students? Should camera-gaze bands differ for paranoid patients over video? No evidence was found.

---

## 5. References

1. Royal College of Psychiatrists. *Preparing for the CASC.* https://www.rcpsych.ac.uk/training/exams/preparing-for-exams/preparing-for-the-casc. Undated (© 2026). Accessed 2026-11-28.
2. Royal College of Psychiatrists. *MRCPsych CASC Syllabus and Blueprint.* https://www.rcpsych.ac.uk/docs/default-source/training/examinations/casc-syllabus-march-2023.pdf. Published 2023-03. Accessed 2026-11-28.
3. Royal College of Psychiatrists. *CASC History / Management / Examination marksheets.* https://www.rcpsych.ac.uk/docs/default-source/training/examinations/exams-casc-history-marksheet.pdf. Undated. Accessed 2026-11-28.
4. Royal College of Psychiatrists. *CASC Guidance on Feedback (generic feedback statements).* https://www.rcpsych.ac.uk/docs/default-source/training/examinations/casc-feedback-instructions-and-generic-statements.pdf. Undated. Accessed 2026-11-28.
5. Royal College of Psychiatrists. *Assessment Strategy Review: Final report.* https://www.rcpsych.ac.uk/docs/default-source/training/asr-final-report-and-recommendations/assessment-strategy-review-report-january-2022.pdf. Published 2023-01. Accessed 2026-11-28.
6. Gilberthorpe T, Sarfo MD, Lawrence-Smith G. Ticking the boxes: a survey of workplace-based assessments. *BJPsych Bull* 2016;40:89–92. doi:10.1192/pb.bp.114.049098. Published 2016. Accessed 2026-11-28.
7. American Board of Psychiatry and Neurology. *Requirements for Clinical Skills Evaluation in Psychiatry.* https://abpn.org/wp-content/uploads/CSE-Psychiatry.pdf. Published 2017-11, revised 2024-08. Accessed 2026-11-28.
8. American Board of Psychiatry and Neurology. *Psychiatry Clinical Skills Evaluation Form (CSV v.2).* https://abpn.org/wp-content/uploads/ABPN_Psychiatry_CSV_form_v2.pdf. Undated (subsections added 2020-11). Accessed 2026-11-28.
9. Jibson MD, Keshavarzi N. Psychiatry Clinical Skills Evaluation: interrater reliability of the ABPN required assessment. *Acad Psychiatry* 2021;45(4):420–424. doi:10.1007/s40596-020-01337-3. Published 2020-10-15. Accessed 2026-11-28.
10. Jibson MD, Agarwal G, Anzia JM, et al. Psychiatry Clinical Skills Evaluation: a multisite study of validity. *Acad Psychiatry* 2021. doi:10.1007/s40596-020-01388-6. Published 2021-01-12. Accessed 2026-11-28.
11. Hodges B, Regehr G, Hanson M, McNaughton N. Validation of an objective structured clinical examination in psychiatry. *Acad Med* 1998;73(8):910–912. doi:10.1097/00001888-199808000-00019. Published 1998-08. Accessed 2026-11-28.
12. Hodges B, Regehr G, McNaughton N, Tiberius R, Hanson M. OSCE checklists do not capture increasing levels of expertise. *Acad Med* 1999;74(10):1129–1134. doi:10.1097/00001888-199910000-00017. Published 1999-10. Accessed 2026-11-28.
13. Hodges B, McIlroy JH. Analytic global OSCE ratings are sensitive to level of training. *Med Educ* 2003;37(11):1012–1016. doi:10.1046/j.1365-2923.2003.01674.x. Published 2003-10-22. Accessed 2026-11-28.
14. Ditton-Phare P, Sandhu H, Kelly B, Kissane D, Loughland C. Pilot evaluation of a communication skills training program for psychiatry residents using standardized patient assessment. *Acad Psychiatry* 2016;40:768–775. doi:10.1007/s40596-016-0560-9. Published 2016. Accessed 2026-11-28.
15. Ditton-Phare P, Sandhu H, Kelly B, Loughland C. Acquisition of key clinical communication skills through simulation-based education (ComPsych). *Discover Educ* 2024;3. doi:10.1007/s44217-024-00141-7. Published 2024-05-15. Accessed 2026-11-28.
16. Ditton-Phare P, Loughland C, Duvivier R, Kelly B. Communication skills in the training of psychiatrists: a systematic review. *Aust N Z J Psychiatry* 2017;51(7):675–692. doi:10.1177/0004867417707820. Published 2017-05-02. Accessed 2026-11-28.
17. Rimondini M, Del Piccolo L, Goss C, et al. The evaluation of training in patient-centred interviewing skills for psychiatric residents. *Psychol Med* 2010;40:467–476. doi:10.1017/S0033291709990730. Published 2010. Accessed 2026-11-28.
18. Drummond LM, et al. Assessment of psychiatric registrars' interview skills: a pilot study. *Med Teach* 1998. doi:10.1080/01421599881435. Published 1998. Accessed 2026-11-28.
19. Novais F, Ganança L, Barbosa M, Telles-Correia D. Communication skills in psychiatry for undergraduate students: a scoping review. *Front Psychiatry* 2022;13:972703. doi:10.3389/fpsyt.2022.972703. Published 2022-08-11. Accessed 2026-11-28.
20. Lundeby T, Gulbrandsen P, Finset A. The Expanded Four Habits Model: a teachable consultation model for encounters with patients in emotional distress. *Patient Educ Couns* 2015. doi:10.1016/j.pec.2015.01.015. Published 2015-01-29. Accessed 2026-11-28.
21. Krupat E, Frankel R, Stein T, Irish J. The Four Habits Coding Scheme: validation of an instrument to assess clinicians' communication behavior. *Patient Educ Couns* 2006;62(1):38–45. doi:10.1016/j.pec.2005.04.015. Published 2006-07. Accessed 2026-11-28.
22. Brinck CE, Kirk UB, Pedersen HS, et al. Cross-cultural adaptation of the Four Habits Coding Scheme into Danish (face-to-face and video consultations). *BMC Med Educ* 2026;26:1039. doi:10.1186/s12909-026-09351-z. Published 2026-05-07. Accessed 2026-11-28.
23. Royal College of Psychiatrists. *Core Curriculum in Psychiatry* (undergraduate). https://www.rcpsych.ac.uk/docs/default-source/training/training/undergraduate-curriculum-2017---2021-revision---academic-faculty.pdf. Published 2017-10. Accessed 2026-11-28.
24. General Medical Council. *MLA content map* (applies from September 2026). https://www.gmc-uk.org/cdn/documents/20260820---mla-content-map--english--september-2026-update_pdf-115633825.pdf. Published 2025-10, updated 2026-09. Accessed 2026-11-28.
25. ADMSEP. *Clinical Learning Objectives Guide for Psychiatry Education of Medical Students.* https://www.admsep.org/pdf/templates/Clinical_LO_Guide_Outline_Format_Nov_07.pdf. Published 2007. Accessed 2026-11-28.
26. Moyers TB, Manuel JK, Ernst D. *Motivational Interviewing Treatment Integrity Coding Manual 4.2.1.* https://casaa.unm.edu/assets/docs/miti4_21.pdf. Published 2014. Accessed 2026-11-28.
27. Moyers TB, Rowell LN, Manuel JK, Ernst D, Houck JM. The Motivational Interviewing Treatment Integrity Code (MITI 4): rationale, preliminary reliability and validity. *J Subst Abuse Treat* 2016;65:36–42. doi:10.1016/j.jsat.2016.01.001. Published 2016-01-13. Accessed 2026-11-28.
28. Hill CE. *Helping Skills System* (Web Form E) and *Using the HSS for research* (Web Form F). APA, *Helping Skills* 5th ed. https://www.apa.org/pubs/books/supplemental/Helping-Skills-Fifth/WebFormF.pdf. Undated. Accessed 2026-11-28.
29. Blackburn IM, James IA, Milne DL, et al. The Revised Cognitive Therapy Scale (CTS-R): psychometric properties. *Behav Cogn Psychother* 2001;29(4):431–446. doi:10.1017/S1352465801004040. Published 2001-10. Accessed 2026-11-28.
30. Gould MS, Marrocco FA, Kleinman M, et al. Evaluating iatrogenic risk of youth suicide screening programs: a randomized controlled trial. *JAMA* 2005;293(13):1635–1643. doi:10.1001/jama.293.13.1635. Published 2005-04-06. Accessed 2026-11-28.
31. Dazzi T, Gribble R, Wessely S, Fear NT. Does asking about suicide and related behaviours induce suicidal ideation? What is the evidence? *Psychol Med* 2014;44(16):3361–3363. doi:10.1017/S0033291714001299. Published 2014-07-07. Accessed 2026-11-28.
32. DeCou CR, Schumann ME. On the iatrogenic risk of assessing suicidality: a meta-analysis. *Suicide Life Threat Behav* 2018;48(5):531–543. doi:10.1111/sltb.12368. Published 2017-07-05 (online). Accessed 2026-11-28.
33. Blades CA, Stritzke WGK, Page AC, Brown JD. The benefits and risks of asking research participants about suicide: a meta-analysis. *Clin Psychol Rev* 2018;64:1–12. doi:10.1016/j.cpr.2018.07.001. Published 2018-07-05. Accessed 2026-11-28.
34. Polihronis C, Cloutier P, Kaur J, Skinner R, Cappelli M. What's the harm in asking? A systematic review and meta-analysis on the risks of asking about suicide-related behaviors and self-harm. *Arch Suicide Res* 2022;26(2):325–347. doi:10.1080/13811118.2020.1793857. Published 2020-07-25 (online). Accessed 2026-11-28.
35. NICE. *Self-harm: assessment, management and preventing recurrence* (NG225). https://www.nice.org.uk/guidance/ng225/chapter/Recommendations. Published 2022-09-07. Accessed 2026-11-28.
36. Holderried F, Sonanini A, Philipps A, et al. Using AI to train future clinicians in depression assessment: feasibility study. *JMIR Med Educ* 2026;12:e87102. doi:10.2196/87102. Published 2026-02-12. Accessed 2026-11-28.
37. Imel ZE, Pace B, Pendergraft B, et al. Machine learning–based evaluation of suicide risk assessment in crisis counseling calls. *Psychiatr Serv* 2024;75(11):1068–1074. doi:10.1176/appi.ps.20230648. Published 2024-07-19. Accessed 2026-11-28.
38. SAMHSA. *SAMHSA's Concept of Trauma and Guidance for a Trauma-Informed Approach* (HHS Pub. (SMA) 14-4884). https://library.samhsa.gov/product/samhsas-concept-trauma-and-guidance-trauma-informed-approach/sma14-4884. Published 2014-10. Accessed 2026-11-28.
39. Jaffe AE, DiLillo D, Hoffman L, Haikalis M, Dykstra RE. Does it hurt to ask? A meta-analysis of participant reactions to trauma research. *Clin Psychol Rev* 2015;40:40–56. doi:10.1016/j.cpr.2015.05.004. Published 2015-05-22. Accessed 2026-11-28.
40. Richmond JS, Berlin JS, Fishkind AB, et al. Verbal de-escalation of the agitated patient: consensus statement of the AAEP Project BETA De-escalation Workgroup. *West J Emerg Med* 2012;13(1):17–25. doi:10.5811/westjem.2011.9.6864. Published 2012-02. Accessed 2026-11-28.
41. NICE. *Violence and aggression: short-term management in mental health, health and community settings* (NG10), recommendations 1.3.12–1.3.20. https://www.nice.org.uk/guidance/ng10/chapter/Recommendations. Published 2015. Accessed 2026-11-28.
42. McCabe R, Heath C, Burns T, Priebe S. Engagement of patients with psychosis in the consultation: conversation analytic study. *BMJ* 2002;325:1148. doi:10.1136/bmj.325.7373.1148. Published 2002-11. Accessed 2026-11-28.
43. McCabe R, Healey PG, Priebe S, et al. Shared understanding in psychiatrist–patient communication: association with treatment adherence in schizophrenia. *Patient Educ Couns* 2013;93(1):73–79. doi:10.1016/j.pec.2013.05.015. Published 2013-07-12. Accessed 2026-11-28.
44. McCabe R, John P, Dooley J, et al. Training to enhance psychiatrist communication with patients with psychosis (TEMPO): cluster randomised controlled trial. *Br J Psychiatry* 2016;209(6):517–524. doi:10.1192/bjp.bp.115.179499. Published 2016-07-21. Accessed 2026-11-28.
45. Kelly JF, Westerhoff CM. Does it matter how we refer to individuals with substance-related conditions? *Int J Drug Policy* 2010;21(3):202–207. doi:10.1016/j.drugpo.2009.10.010. Published 2009-12-14 (online). Accessed 2026-11-28.
46. Atkins DC, Steyvers M, Imel ZE, Smyth P. Scaling up the evaluation of psychotherapy: evaluating MI fidelity via statistical text classification. *Implement Sci* 2014;9:49. doi:10.1186/1748-5908-9-49. Published 2014. Accessed 2026-11-28.
47. Xiao B, Imel ZE, Georgiou PG, Atkins DC, Narayanan SS. "Rate my therapist": automated detection of empathy in drug and alcohol counseling via speech and language processing. *PLoS One* 2015;10(12):e0143055. doi:10.1371/journal.pone.0143055. Published 2015-12-02. Accessed 2026-11-28.
48. Tanana M, Hallgren KA, Imel ZE, Atkins DC, Srikumar V. A comparison of natural language processing methods for automated coding of motivational interviewing. *J Subst Abuse Treat* 2016;65:43–50. doi:10.1016/j.jsat.2016.01.006. Published 2016. Accessed 2026-11-28.
49. Flemotomos N, Martinez VR, Chen Z, et al. Automated evaluation of psychotherapy skills using speech and language technologies. *Behav Res Methods* 2022;54(2):690–711. doi:10.3758/s13428-021-01623-4; figures from arXiv:2102.11265, Tables 4 and 7–9. Published 2021-08-03 (online). Accessed 2026-11-28.
50. Imel ZE, Pace BT, Soma CS, et al. Design feasibility of an automated, machine-learning based feedback system for motivational interviewing. *Psychotherapy* 2019;56(2):318–328. doi:10.1037/pst0000221. Published 2019-04-08. Accessed 2026-11-28.
51. Tanana MJ, Soma CS, Srikumar V, Atkins DC, Imel ZE. Development and evaluation of ClientBot: patient-like conversational agent to train basic counseling skills. *J Med Internet Res* 2019;21(7):e12529. doi:10.2196/12529. Published 2019-07-15. Accessed 2026-11-28.
52. Lyssn.io, Inc. *Voice-Based AI to Scale Evaluation of Crisis Counseling in 988 Rollout* (NCT06299384). https://clinicaltrials.gov/study/NCT06299384. Registered 2024; completed 2025-10-31. Accessed 2026-11-28.
53. Chiu YY, Sharma A, Lin IW, Althoff T. A computational framework for behavioral assessment of LLM therapists (BOLT). arXiv:2401.00820. Published 2024-01-01. Accessed 2026-11-28.
54. Cohen B, Zisquit M, Yosef S, Friedman D, Bar K. Motivational Interviewing Transcripts Annotated with Global Scores (MI-TAGS). *LREC-COLING 2024*:11642–11657. https://aclanthology.org/2024.lrec-main.1017/; https://github.com/Advanced-Reality-Lab/MI-TAGS. Published 2024-05. Accessed 2026-11-28.
55. Cardozo F, Brown EC, Mejía-Trujillo J, et al. Automating motivational interviewing coding in adolescent substance use prevention: human-AI agreement study. *JMIR AI* 2026;5:e95964. doi:10.2196/95964. Published 2026-08-25. Accessed 2026-11-28.
56. Kamaleddin MA, Mirjalili M, Barzegar R, et al. Multiagent large language model framework for psychotherapy fidelity assessment in MI and CBT training. *JMIR Med Educ* 2026. doi:10.2196/92964. Published 2026-08-18. Accessed 2026-11-28.
57. Jha A, Shivaprakash P, Shukla L, Mukherjee A, et al. Benchmarking motivational interviewing competence of large language models. *Eur Addict Res* 2026. doi:10.1159/000553455. Published 2026-07-04. Accessed 2026-11-28.
58. Chen AH, Jin S, Wang C, et al. Modeling of therapist–client dynamics in psychotherapy using LLM-based assessments (1573 sessions). *JMIR Ment Health* 2026. doi:10.2196/95389. Published 2026-11-05. Accessed 2026-11-28.
59. Imel ZE, Barco JS, Brown HJ, et al. The association of therapist empathy and synchrony in vocally encoded arousal. *J Couns Psychol* 2014;61(1):146–153. doi:10.1037/a0034943. Published 2013-11-25 (online). Accessed 2026-11-28.
60. Lord SP, Sheng E, Imel ZE, Baer J, Atkins DC. More than reflections: empathy in motivational interviewing includes language style synchrony between therapist and client. *Behav Ther* 2015;46(3):296–303. doi:10.1016/j.beth.2014.11.002. Published 2015. Accessed 2026-11-28.
61. Ramseyer F, Tschacher W. Nonverbal synchrony in psychotherapy: coordinated body movement reflects relationship quality and outcome. *J Consult Clin Psychol* 2011;79(3):284–295. doi:10.1037/a0023419. Published 2011-06. Accessed 2026-11-28.
62. Ramseyer F, Tschacher W. Nonverbal synchrony of head- and body-movement in psychotherapy. *Front Psychol* 2014;5:979. doi:10.3389/fpsyg.2014.00979. Published 2014-09-05. Accessed 2026-11-28.
63. Gregorini C, De Carli P, Parolin LAL, Tschacher W, Preti E. Potential role of nonverbal synchrony in psychotherapy: a meta-analysis. *Couns Psychother Res* 2025;25(1):e12885. doi:10.1002/capr.12885. Published 2025-01-15. Accessed 2026-11-28.
64. Jennissen S, Huber J, Ditzen B, Dinger U. Association between nonverbal synchrony, alliance, and outcome in psychotherapy: systematic review and meta-analysis. *Psychother Res* 2025;35(7):1213–1228. doi:10.1080/10503307.2024.2423662. Published 2024-11-25 (online). Accessed 2026-11-28.
65. Girard JM, Yermol DA, Bylsma LM, Cohn JF, Fournier JC, Morency LP, Swartz HA. Dynamic and dyadic relationships between facial behavior, working alliance, and treatment outcomes during depression therapy. *J Consult Clin Psychol* 2025;93(11):749–760. doi:10.1037/ccp0000980. Published 2025-11. Accessed 2026-11-28.
66. Tal S, Ben-David Sela T, Dolev-Amit T, Hel-Or H, Zilcha-Mano S. Reactivity and stability in facial expressions as an indicator of therapeutic alliance strength. *Psychother Res* 2025;35:454–468. doi:10.1080/10503307.2024.2311777. Published 2024-03-05 (online). Accessed 2026-11-28.
67. Wang R, Milani S, Chiu JC, et al. PATIENT-Ψ: using large language models to simulate patients for training mental health professionals. EMNLP 2024; arXiv:2405.19660. Published 2024-05-30. Accessed 2026-11-28.
68. Louie R, Nandi A, Fang W, Chang C, Brunskill E, Yang D. Roleplay-doh: enabling domain-experts to create LLM-simulated patients via eliciting and adhering to principles. arXiv:2407.00870. Published 2024-07-01. Accessed 2026-11-28.
69. Liu S, Brie B, Li W, Biester L, Lee A, Pennebaker J, et al. Eeyore: realistic depression simulation via supervised and preference optimization. arXiv:2503.00018. Published 2025-02-21. Accessed 2026-11-28.
70. Wang J, Xiao Y, Li Y, Song C, Xu C, Tan C, et al. Towards a client-centered assessment of LLM therapists by client simulation (ClientCAST). arXiv:2406.12266. Published 2024-06-18. Accessed 2026-11-28.
71. Wang M, Wang P, Wu L, Yang X, Wang D, Feng S, et al. AnnaAgent: dynamic evolution agent system with multi-session memory for realistic seeker simulation. arXiv:2506.00551. Published 2025-05-31. Accessed 2026-11-28.
72. Lee J, Lim K, Jung YC, Kim BH. PSYCHE: a multi-faceted patient simulation framework for evaluation of psychiatric assessment conversational agents. arXiv:2501.01594. Published 2025-01-03. Accessed 2026-11-28.
73. Qiu H, Chen Z, Chen Y, Xie Y, Lu Y, Lan Z. PsyCLIENT: client simulation via conversational trajectory modeling for trainee practice and model evaluation in mental health counseling. EMNLP 2026; arXiv:2601.07312. Published 2026-01-12. Accessed 2026-11-28.
74. Yang Y, Achananuparp P, Huang H, Jiang J, Pinto J, Giam J. Consistent client simulation for motivational interviewing-based counseling. arXiv:2502.02802. Published 2025-02-05. Accessed 2026-11-28.
75. Bossio Botero V, Yadav V, Ouyang J, Abbas A, Worthington M. Voice-enabled virtual patients for interactive training in standardized clinical assessment: mixed methods pilot study. *J Med Internet Res* 2026;28:e89066. doi:10.2196/89066. Published 2026-10-02. Accessed 2026-11-28.
76. Soares VV, Passos FFC, Shansis FM, Herbert JS. LLM-based psychiatric interview simulation: technical development and pilot expert-based content validation of a voice prototype. *Acad Psychiatry* 2026. doi:10.1007/s40596-026-02422-9. Published 2026-09-24. Accessed 2026-11-28.
77. Li Y, Wang G, Huang Z, Ke X, et al. Development and preliminary evaluation of a virtual standardized patient system for psychiatric interview training. *BMC Psychiatry* 2026;26:264. doi:10.1186/s12888-026-07896-3. Published 2026-02-20. Accessed 2026-11-28.
78. Li X, Qiu H, Li X, Teng T, et al. AI-driven multimodal simulation for psychiatric clinical education: conceptual framework and preliminary validation of the cognitive core. *BMC Med Educ* 2026;26:1315. doi:10.1186/s12909-026-09307-3. Published 2026-05-12. Accessed 2026-11-28.
79. Elyoseph Z, Levi-Belz Y, Levkovich I, Haber Y, et al. The effectiveness of multilingual AI-based simulator for suicide risk assessment training in improving self-efficacy among young psychiatrists. *BMC Psychiatry* 2026;26:98. doi:10.1186/s12888-025-07737-9. Published 2026-01-06. Accessed 2026-11-28.
80. Yanagita Y, Yokokawa D, Fukuzawa F, et al. Medical interview performance using an AI-based standardized patient vs a human standardized patient: randomized crossover trial. *JMIR Med Educ* 2026. doi:10.2196/111030. Published 2026-11-16. Accessed 2026-11-28.
81. Kilincel S, Bulut F, Goksel P, Usta MB, et al. Effectiveness of AI-enhanced virtual patients for psychiatric interview training in health professions education: a meta-analysis. *Front Med* 2026;13:1834636. doi:10.3389/fmed.2026.1834636 (correction doi:10.3389/fmed.2026.1882263). Published 2026-05-14. Accessed 2026-11-28.
82. Gilbert V, Philip P, Llorca PM, Samalin L. Use of artificial intelligence-enhanced virtual patients in educational approaches to medical interview training: a systematic review. *BMC Med Educ* 2026. doi:10.1186/s12909-026-08804-9. Published 2026-03-04. Accessed 2026-11-28.
83. Rudolph E, Steigerwald P, Albrecht J. Comparing human role-players and LLM-simulated clients in online counselling training. EDM 2025 short paper; arXiv:2610.40563. Published 2026-10-29 (arXiv). Accessed 2026-11-28.
84. Li A, Wang R, Chen Z, Chen Y, Lu Y, Zhu Y. Multi-dimensional assessment and explainable feedback for counselor responses to client resistance in text-based counseling with LLMs. arXiv:2602.21638. Published 2026-02-25. Accessed 2026-11-28.
85. Che H, Ye F, Hu X, Zhou Y. PsyMooc: empowering simulation-based educational systems with LLM agents to train clinical interviewing skills. *DIS 2026*:2409–2430. doi:10.1145/3800645.3813015. Published 2026-06-12. Accessed 2026-11-28.
86. Dowell NM, Berman JS. Therapist nonverbal behavior and perceptions of empathy, alliance, and treatment credibility. *J Psychother Integr* 2013;23(2):158–165. doi:10.1037/a0031421. Published 2013-03-11. Accessed 2026-11-28.
87. Keijsers GPJ, de Vries A, Hopman I, Hutschemaekers GJM, Witteman CLM. Client-rated working alliance quality relates to perceptions of therapists as trustworthy experts, rather than to therapists' positive nonverbal behavior. *J Soc Clin Psychol* 2022;41(3):217–237. doi:10.1521/jscp.2022.41.3.217. Published 2022-06. Accessed 2026-11-28.
88. Lavelle M, Dimic S, Wildgrube C, McCabe R, Priebe S. Non-verbal communication in meetings of psychiatrists and patients with schizophrenia. *Acta Psychiatr Scand* 2015;131(3):197–205. doi:10.1111/acps.12319. Published 2014-08-06 (online). Accessed 2026-11-28.
89. Rasting M, Beutel ME. Dyadic affective interactive patterns in the intake interview as a predictor of outcome. *Psychother Res* 2005;15(3):188–198. doi:10.1080/10503300512331335039. Published 2005-07. Accessed 2026-11-28.
90. Benecke C, Krause R. Initial affective facial behaviour and outcome satisfaction in the psychotherapy of patients with panic disorder. *Z Psychosom Med Psychother* 2005;51(4):346–359. doi:10.13109/zptm.2005.51.4.346. Published 2005. Accessed 2026-11-28.
91. Sharpley CF. The influence of silence upon client-perceived rapport. *Couns Psychol Q* 1997;10(3):237–246. doi:10.1080/09515079708254176. Published 1997-09. Accessed 2026-11-28.
92. Sharpley CF, Munro DM, Elly MJ. Silence and rapport during initial interviews. *Couns Psychol Q* 2005;18(2):149–159. doi:10.1080/09515070500142189. Published 2005-06. Accessed 2026-11-28.
93. Hill CE, Thompson BJ, Ladany N. Therapist use of silence in therapy: a survey. *J Clin Psychol* 2003;59(4):513–524. doi:10.1002/jclp.10155. Published 2003-04. Accessed 2026-11-28.
94. Ladany N, Hill CE, Thompson BJ, O'Brien KM. Therapist perspectives on using silence in therapy: a qualitative study. *Couns Psychother Res* 2004;4(1):80–89. doi:10.1080/14733140412331384088. Published 2004-07. Accessed 2026-11-28.
95. Levitt HM, Morrill Z. Silences in psychotherapy: an integrative meta-analytic research review. *Psychotherapy* 2023. doi:10.1037/pst0000480. Published 2023-04-06. Accessed 2026-11-28.
96. Tso IF, Mui ML, Taylor SF, Deldin PJ. Eye-contact perception in schizophrenia: relationship with symptoms and socioemotional functioning. *J Abnorm Psychol* 2012;121(3):616–627. doi:10.1037/a0026596. Published 2012-01-17 (online). Accessed 2026-11-28.
97. Tso IF, Calwas AM, Chun J, Mueller SA, Taylor SF, Deldin PJ. Altered attentional and perceptual processes as indexed by N170 during gaze perception in schizophrenia: relationship with perceived threat and paranoid delusions. *J Abnorm Psychol* 2015;124(3):519–531. PMC4573773. Published 2015-08. Accessed 2026-11-28.
98. Mundt JC, Snyder PJ, Cannizzaro MS, Chappie K, Geralts DS. Voice acoustic measures of depression severity and treatment response collected via interactive voice response (IVR) technology. *J Neurolinguistics* 2007;20(1):50–64. doi:10.1016/j.jneuroling.2006.04.001. Published 2007. Accessed 2026-11-28.
99. Akechi H, Senju A, Uibo H, et al. Attention to eye contact in the West and East: autonomic responses and evaluative ratings. *PLoS One* 2013;8(3):e59312. doi:10.1371/journal.pone.0059312. Published 2013-03-13. Accessed 2026-11-28 (via report 03).
100. Krys K, Vauclair CM, Capaldi CA, et al. Be careful where you smile: culture shapes judgments of intelligence and honesty of smiling individuals. *J Nonverbal Behav* 2016;40:101–116. doi:10.1007/s10919-015-0226-4. Published 2015-12-30 (online). Accessed 2026-11-28 (via report 03).
101. Lewis-Fernández R, Aggarwal NK, Lam PC, et al. Feasibility, acceptability and clinical utility of the Cultural Formulation Interview: mixed-methods results from the DSM-5 international field trial. *Br J Psychiatry* 2017;210(4):290–297. doi:10.1192/bjp.bp.116.193862. Published 2017. Accessed 2026-11-28.
102. American Psychiatric Association. *DSM-5 Cultural Formulation Interview (core version, 16 questions)*: "can be reproduced without permission by researchers and by clinicians". https://www.psychiatry.org/getContentAsset/0dee7f83-03fb-486e-abbb-1bb554af903b/dfc3d011-8f63-43f6-9ed8-4b444333a1d0/APA-DSM5-Cultural-Formulation-Interview.pdf. Published 2013. Accessed 2026-11-28.
103. Wu Z, Balloccu S, Kumar V, Helaoui R, Reforgiato Recupero D, Riboni D. Creation, analysis and evaluation of AnnoMI, a dataset of expert-annotated counselling dialogues. *Future Internet* 2023;15(3):110. doi:10.3390/fi15030110; https://github.com/uccollab/AnnoMI. Published 2023-03-14. Accessed 2026-11-28.
104. Pérez-Rosas V, Wu X, Resnicow K, Mihalcea R. What makes a good counselor? Learning to distinguish between high-quality and low-quality counseling conversations. *ACL 2019*:926–935. doi:10.18653/v1/P19-1088. Published 2019-07. Accessed 2026-11-28.
105. Zhu Z, Li X, Pan J, et al. MEDIC: a multimodal empathy dataset in counseling. *ACM MM 2023*:6054–6062. doi:10.1145/3581783.3612346; agreement at https://ustc-ac.github.io/datasets/medic/Release-Agreement.pdf. Published 2023-10-26. Accessed 2026-11-28.
106. Cao P, Zhang Y, Zhang C, Chen W, et al. A multimodal depression consultation dataset of speech and text with HAMD-17 assessments (PDCH). *Sci Data* 2025;12:1577. doi:10.1038/s41597-025-05817-9. Published 2025-09-29. Accessed 2026-11-28.
107. [Authors not checked]. PsyCoTalk: multi-agent psychiatric comorbidity diagnostic dialogues. *ICLR 2026.* https://proceedings.iclr.cc/paper_files/paper/2026/file/56ed47cd02620a0ea7f3079eb2f9b12a-Paper-Conference.pdf. Published 2026. Accessed 2026-11-28.
108. [Authors not checked]. MDD-5k: a new diagnostic conversation dataset for mental disorders synthesized via neuro-symbolic LLM agents. *AAAI 2025.* doi:10.1609/aaai.v39i24.34763. Published 2025-04-11. Accessed 2026-11-28.
109. Royal College of Psychiatrists. *MRCPsych CASC Quality Assurance Process.* https://www.rcpsych.ac.uk/docs/default-source/training/examinations/mrcpsych-casc-quality-assurance-2019.pdf. Published 2019-11. Accessed 2026-11-28.
110. American Board of Psychiatry and Neurology. *Psychiatry residency training information* (CSV forms; CSE faculty development module). https://abpn.org/access-residency-info/residency-training-information/psychiatry/. Undated. Accessed 2026-11-28.
