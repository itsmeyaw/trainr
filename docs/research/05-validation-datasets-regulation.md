# 05 — Validation methods, datasets & regulation for trainr

**Researched:** 2026-11-28 · **Lane:** validation methods, datasets, regulation (sibling reports 01–04 and 06 cover detectors, paralinguistics, rubric frameworks, AWS and LLM-judge techniques) · **Not legal advice:** items marked ⚖️ need review by qualified EU/US counsel.

**Scope.** How to define and prove that trainr's per-criterion 1–5 grades and timestamped reasons are "accurate"; what real and synthetic data exist to validate on; which legal rules change the design (EU AI Act incl. the 2026 Digital Omnibus, GDPR/EDPB, selected US laws). I read primary sources wherever possible. Anything confirmed only from a secondary source is marked **UNVERIFIED**.

---

## TL;DR

1. **Define "accurate" as a pre-registered validity argument, not one number.** Use automated-scoring practice per criterion: quadratic-weighted kappa (QWK) against expert consensus ≥ 0.70; no more than 0.10 below human–human QWK; |standardised mean difference (SMD)| ≤ 0.15 overall and ≤ 0.10 per subgroup [21–24]. Add checks that cited evidence exists, that runs repeat, and that the judge abstains when unsure.
2. **Human agreement is the ceiling, and it is modest for global ratings.** Communication rating instruments range from ICC 0.22 to 0.89 [42][43]. Within one communication OSCE, ICC was 0.41–0.76 depending on the examiner pair [41]. OSCE α across stations is 0.66, and interpersonal skills are the least stable across cases [38]. Coding *observable* behaviours (gaze, nods, smiles, talk time, speech rate) reaches r/ICC 0.76–0.97 [48–50]. That supports scoring observable behaviour.
3. **Sample size: about 150–200 recordings, each rated independently by ≥ 2 trained raters.** Bonett: ICC 0.70 ± 0.10 needs 104 recordings with 2 raters, or 68 with 3 [31]. My simulation: at n = 100 the 95% QWK range is 0.16–0.22 wide, and showing "degradation ≤ 0.10" needs n ≈ 100–200 (§1.3).
4. **Treat reasons as citations and verify them mechanically; do not trust chain-of-thought.** Reasoning models disclosed a hint they demonstrably used only 25–39% of the time [55]. LLM judges disagree with themselves across identical runs (Krippendorff α 0.27–0.79) [56], and temperature 0 still swings accuracy by up to 15% [57]. Pin model versions, aggregate several runs, and abstain with a calibrated threshold [58].
5. **No public dataset has doctor webcam video + communication ratings + a commercial licence.** trainr must build its own gold standard. Partly usable: CANDOR (~860 h of video calls; commercial use allowed with restrictions) [72], PriMock57 (CC BY 4.0 tele-consult audio) [59], Fareez OSCE audio (CC0/CC BY) [60], AnnoMI (public domain) [65]. NoXi, MPIIGroupInteraction, UDIVA and Seamless are non-commercial, and so is RECOLA's free licence (a paid commercial one exists). NoXi's EULA explicitly bans "testing commercial systems" [68–71][73].
6. **Synthetic video is for unit, regression and fairness tests only.** Avatars now run long: Synthesia "arbitrary length"; HeyGen up to 30 min (reported). They offer coarse gesture, expression and gaze control, and Tavus Phoenix-4.x generates real-time listening nods. None gives frame-accurate control over planted behaviours [75–84]. Sora 2 was shut down (app 26 Apr 2026, API 24 Sep 2026) [76].
7. **EU AI Act Art. 5(1)(f): no emotion inference from biometric data in workplaces or education institutions.** It has applied since 2 Feb 2025, with fines up to €35 m or 7% of turnover [1]. The Commission's examples: "The observation that a person is smiling is not emotion recognition", but inferring that someone is unhappy or angry "from body gestures, a frown or the lack of a smile" is. Inferring students' "interest and attention" is also banned, and calling an emotion an "attitude" does not escape the ban [5]. trainr may count and time behaviours, never attribute emotions, intentions or attitudes to the doctor.
8. **The AI Omnibus (Reg. (EU) 2026/1744, in force 27 Jul 2026) left Art. 3(39), Art. 5(1)(f) and Annex III untouched.** It moved Annex III high-risk obligations to **2 Dec 2027** and softened the AI-literacy duty (Art. 4) [2–4].
9. **Use decides high-risk status ⚖️.** Summative evaluation in education/vocational training (Annex III 3(b)) or employer performance evaluation (4(b)) is high-risk. Scoring performance is likely "profiling", which bars the Art. 6(3) exemption [1][6]. The Commission's *draft* guidelines (May 2026; still draft on 25 Nov 2026) exclude formative feedback and learner-only feedback from high-risk [6]. Civil society contests this [7].
10. **GDPR / US.** Face and voice metrics are personal data. They are not Art. 9 biometric data unless used to identify someone [8][9], so do not identify. Scores that drive progression decisions trigger Art. 22 (*SCHUFA*) [11], and employer-requested consent is rarely valid [10]. US: BIPA and CUBI regulate face-geometry and voiceprint capture [13][15]. Colorado SB 26-189 and California's ADMT rules apply from 1 Jan 2027, only to consequential/significant decisions [16][18].

---

## 1. Proposed acceptance metrics & targets

"Accurate" = five claims: **(A)** scores match qualified humans; **(B)** each reason cites real evidence that supports the score; **(C)** results are repeatable; **(D)** the system abstains instead of guessing; **(E)** no inference of the doctor's inner state. Compute everything **per criterion** on a **held-out** test set never used for prompt tuning. Report 95% CIs (bootstrap over recordings).

### 1.1 Acceptance criteria ("opinion" = my proposal, not from a standard)

| ID | Claim | Metric | Proposed target |
|---|---|---|---|
| A1 | Agrees with expert consensus | QWK(AI, adjudicated consensus); ICC(A,1): two-way model, absolute agreement, single measure | QWK ≥ 0.70 [21][22]. If human–human QWK < 0.70, accept ≥ 0.60 for formative-only use (opinion; ETS approved 0.68 vs human–human 0.71 [22]) |
| A2 | Not worse than a second human | Degradation = QWK(H1,H2) − QWK(AI,H) | ≤ 0.10 at the one-sided 95% upper bound [21][22] |
| A3 | No systematic bias | SMD (pooled SD); SD ratio | \|SMD\| ≤ 0.15 overall [22][24]; ≤ 0.10 per subgroup (gender, first language/accent, skin tone, age band, camera/network quality) [23]; SD ratio 0.67–1.5 [24] |
| A4 | Few gross errors | Exact agreement, ±1 agreement, rate of ≥ 2-point gaps | Exact agreement ≥ human–human minus 5 points [23][24]; ≥ 2-point gaps ≤ 5% (opinion) |
| A5 | Robust on skewed criteria | Krippendorff α (ordinal) and Gwet AC2 alongside κ | α ≥ 0.667 minimum; ≥ 0.80 before any summative use [33] |
| B1 | Cited evidence exists | Evidence precision: share of cited (timestamp, behaviour/quote) items confirmed by a blinded auditor or by transcript/annotation match | ≥ 95%; invented events ≤ 2% (opinion; adapted from ALCE [54]) |
| B2 | Key evidence is found | Event-level recall/F1 against double-coded events. Onset tolerance ±0.5 s non-verbal, ±1 s verbal; offset tolerance max(tolerance, 50% of duration) [36] | F1 ≥ 0.80 and ≥ human–human F1 − 0.05 (opinion) |
| B3 | Continuous measures agree | Bland–Altman bias and limits of agreement (LoA) for speech rate, talk ratio, gaze %, pauses [35] | LoA fixed in advance, e.g. gaze ± 10 percentage points, speech rate ± 10 wpm (opinion) |
| B4 | Reasons drive the score | Counterfactual tests [53]. *Directional:* remove/insert cited evidence → score moves as expected. *Invariance:* change background, lighting or actor with the same script → score unchanged | Directional ≥ 90% pass; invariance ≥ 95% pass (opinion) |
| C1 | Repeatable | Krippendorff α (ordinal) across 5 runs; % identical | α ≥ 0.90; ≥ 90% identical; no ≥ 2-point swings (opinion; cf. [56][57]) |
| C2 | Changes controlled | Frozen regression suite after any model/prompt/detector change | \|ΔQWK\| ≤ 0.03 and \|ΔSMD\| ≤ 0.05, or full re-validation (opinion) |
| D1 | Abstains when unsure | Coverage and risk on scored items at a calibrated threshold [58]; triggers: low signal quality, run disagreement | A1–A3 met on covered items at ≥ 90% coverage (opinion) |
| E1 | No emotion inference | % outputs attributing emotion/intention/attitude to the doctor (lexicon + classifier + manual audit) | 0 on the audit set [1][5] |

### 1.2 Human–human baselines behind the targets

| Context | Metric | Value | Source |
|---|---|---|---|
| OSCE scores (39 studies, 188 α values) | α across stations / within station | 0.66 / 0.78; interpersonal skills less reliable across stations | [38] |
| Simulation-based assessment (45 studies) | Inter-rater, global rating / checklist; inter-station | 0.78 / 0.81; 0.80 / 0.69 | [39] |
| Communication OSCE, 4-item 5-point global scale (169 paired ratings) | ICC | 0.41 (mixed-gender examiner pair) to 0.76 (same gender); 0.57–0.72 by profession; examiner training had no effect | [41] |
| Gap-Kalamazoo form (GKCSAF), 118 simulated conversations | ICC | 0.83 faculty; 0.89 peers | [42] |
| GKCSAF, occupational-therapy transcripts | ICC total / weighted κ by domain | 0.22 / 0.08–0.30 | [43] |
| Calgary-Cambridge Guide, short form | Test–retest r | 0.75; authors report inter-rater "deficiencies" | [44] |
| RECOLA video-call social ratings (6 raters) | Weighted κ | 0.17 (rapport) to 0.31 | [70] |
| Physician non-verbal coding (NAAS) | r | 0.81–0.96 (smiling 0.93, nodding 0.85, eye contact 0.89, speech rate 0.96) | [48] |
| Thin-slice coding | r | Gaze 0.97, gestures 0.83, nods 0.79, smiles 0.76 | [49] |
| Primary-care physician non-verbal durations | ICC | 0.83–0.95 | [50] |
| Text empathy (EPITOME) / MI codes (MITI) | κ / ICC | 0.69 / 0.94–0.96 | [67][66] |
| *AI vs human reference points* | — | GPT on GKCSAF: ICC 0.00–0.35 [45]; ChatGPT-4 on OSCE: ICC ≤ 0.36 [46]; behaviour detection in transcripts: binary F1 0.94 [47] | |

Takeaway: holistic ratings reproduce poorly even between humans, and most OSCE communication scales have only intermediate psychometric quality [40]. Countable behaviours reproduce well. Validate detection and evidence first, then the rubric mapping.

### 1.3 Study design & sample size

- **Gold standard.** ≥ 2 (ideally 3) trained expert raters per recording, blinded to the AI, with adjudicated consensus. Measure human–human agreement *first*. If it is below about 0.70, fix the anchors before blaming the AI [22]. Watch rater-pair effects [41] and range restriction: include poor performances, or ICC and κ collapse [45].
- **ICC precision.** Bonett's exact n for a 95% CI of width 0.20 [31]:

  | Planned ICC | 2 raters | 3 raters |
  |---|---|---|
  | 0.6 | 160 | 100 |
  | 0.7 | 104 | 68 |
  | 0.8 | 55 | 37 |

  Zou adds "assurance", i.e. the probability of actually achieving that width [32].
- **QWK precision (my Monte Carlo: 1–5 scale, 3,000 simulated studies per cell).**

  | Population QWK | 95% range at n = 100 | at n = 200 |
  |---|---|---|
  | ≈ 0.67 | [0.55, 0.76] | [0.59, 0.74] |
  | ≈ 0.77 | [0.68, 0.84] | [0.70, 0.82] |

  For the degradation statistic when the true degradation is 0, the 90% range is ±0.12 at n = 50, ±0.08 at n = 100 and ±0.06 at n = 200. Below about 100 recordings, an AI that is exactly as good as a human can appear "0.10 worse".
- **Sets.**
  - Dev/calibration: ≥ 50 recordings.
  - Frozen test: **≥ 150–200 recordings**, stratified by scenario, performance level and demographics.
  - Events: ≥ 100 per behaviour class. Recall of 0.85 on 100 events has a 95% CI of about ±0.07.
- **Generalisability study** [37]. Facets: recording, scenario, rater and AI run. A follow-up decision study tells you how many scenarios are needed before saying anything about the *doctor* rather than the *recording*. Expect many, given case specificity [38].

---

## 2. Dataset table

| Dataset | Content | Size | Labels | Licence / access | Fit for trainr |
|---|---|---|---|---|---|
| **PriMock57** (2022) [59] | Mock GP consults over telemedicine software; separate doctor/patient audio; notes | 57 consults, 8 h 38 min, 7 clinicians | Transcripts; no communication ratings | CC BY 4.0 (licence file checked) | **Medium.** Audio, ASR and paralinguistic pipeline; we add ratings. No video |
| **Fareez OSCE** (2022) [60] | Simulated OSCE history-taking recorded on MS Teams (audio only released) | 272 cases, ~55 h | Transcripts | Article CC BY 4.0; data file CC0 | **Medium.** Content/language dev set once rated |
| **ACI-Bench** (2023) [61] | Role-played visits plus notes | 207, text | Notes | CC BY 4.0 | Low |
| **MedQA-CS** (2024/26) [62] | USMLE Step 2 CS-style cases; LLM student/examiner | 44 cases, 1,667 items | Expert annotations | CC BY-NC 4.0 | Low. Judge-design ideas |
| **Korean OSCE VSP** (NeurIPS 2026) [63] | Students vs GPT-4o simulated patient, text | 49 sessions, 27 scenarios | Automated scores | CC BY-NC-SA 4.0 | Low. AI-patient reference |
| **AI-SP corpus** (arXiv Sep 2026) [64] | Student–AI-patient chats | 207 sessions, 3 expert raters | Turn intents, OSCE ratings | "Upon acceptance": not yet available | Watch |
| **Observer** (UPenn 2025) [74] | Real primary-care visits; 360° and egocentric video, EHR, surveys | 110 visits | Surveys, metadata | Credentialed (MIMIC-like); faces blurred, voices masked; commercial terms **UNVERIFIED** | Low for non-verbal; possible for content |
| **AnnoMI** (2022/23) [65] | MI demo transcripts (videos on YouTube/Vimeo) | 133 dialogues, ~9.7k utterances | Expert codes: open/closed questions, simple/complex reflections, input, client talk | "Public Domain License" (paper) | **Medium.** Verbal-behaviour detectors |
| **High/Low-quality counselling** (2019) [66] | MI role-play videos, auto-captions | 259 videos | Quality label; MITI questions/reflections | **UNVERIFIED** licence/availability | Low–medium |
| **EPITOME** (2020) [67] | Peer-support post/response pairs | 10,143 (3,081 Reddit) | Empathy-expression levels + rationale spans | Reddit part on GitHub (**UNVERIFIED** licence); TalkLife part non-commercial | Medium for testing text-empathy *expression* and rationale grounding |
| **NoXi / NoXi+J** (2017/2025) [68][69] | **Screen-mediated** dyads, 9 languages | 84 sessions, 87 people, 25 h 18 min (+NoXi+J) | Nods, smiles, gaze direction, gestures; engagement | Non-commercial EULA; bans "testing commercial systems" | Closest domain, but legally unusable for the product |
| **MPIIGroupInteraction + BBSI** [69] | In-person groups | 22 groups, 78 people; 26 h BBSI | Backchannels, eye contact, speaking status, 15 bodily behaviours | Non-commercial | Methodology only |
| **RECOLA** (2013) [70] | Dyads **over video conference** | 46 people, 9.5 h (3.8 h annotated) | Arousal/valence; 7-point social ratings, κ 0.17–0.31 | Academic EULA; paid commercial licence | Cautionary baseline; emotion labels conflict with design |
| **UDIVA v0.5** (2021) [71] | In-person dyads | 145 sessions, 134 people | Transcripts, landmarks/gaze, personality | Non-commercial; erase after use | Low |
| **CANDOR** (2023; v1.1 Nov 2026) [72] | Stranger conversations **over video call** | 1,656 conversations, 1,460 people, ~860 h | Transcripts, turns, backchannel cues, frame features, post-call surveys | Licence v2.2 allows **commercial use**; no redistribution, biometric templates or synthetic likenesses | **High** for video-call robustness (turn-taking, backchannels, gaze/nods); not medical |
| **Seamless Interaction** (Meta 2025) [73] | In-person dyads, 1080p | 4,065 h, 4,284 people | ~5.1k third-party visual-behaviour descriptions + internal states; ~10% timestamp errors | CC BY-NC 4.0 | Research only; models trainr's descriptive-reason style |
| **MultiMediate 2021–26** [69] | Shared tasks on the above | — | Eye contact, backchannel (accuracy), bodily behaviour (macro-AP), engagement (CCC; 2025 best combined ≈ 0.70) | Inherits EULAs | Evaluation protocols. "Engagement" is an inferred state trainr must not output |

**Gap:** trainr's own consented, expert-rated recordings are the only route to an acceptance claim.

---

## 3. Details

### 3.1 Agreement & reliability metrics

- **ICC.** Use ICC(A,1): two-way, **absolute agreement**, **single** measure [30].
  - Absolute agreement, because a constant +0.5 offset matters to trainees and a consistency ICC hides it.
  - Single measure, because trainr issues one rating, not an average.
  - Report model, type, definition and software. Interpret the 95% CI: < 0.5 poor; 0.5–0.75 moderate; 0.75–0.9 good; > 0.9 excellent [29].
- **QWK** is the automated-scoring standard for ordinal rubrics [21][22]. ETS treats exact/adjacent agreement only as "conveniences for laypersons", because both depend on scale length and base rates [22].
- **Krippendorff α (ordinal).** Handles many raters, missing data and ordinal distances. Convention: ≥ .800, or ≥ .667 for "tentative conclusions". Krippendorff says there are "no magical numbers" and the bar should rise when decisions about people depend on it [33].
- **Gwet AC1/AC2.** AC1 avoids the paradox of high agreement but low κ when one category dominates [34]. Use weighted AC2 (Gwet's handbook; not re-checked) where nearly everyone scores 4–5.
- **Bland–Altman** [35] for continuous metrics; set limits of agreement in advance.
- **Event detection.** Event-based precision/recall/F1 with an onset collar and an offset tolerance of max(collar, 50% duration). Literature collars: 100–250 ms for sound events; ±250 ms for speaker diarisation [36]. Widen for slower behaviours (opinion: ±0.5–1 s). Also report the ICC of per-minute rates, since rubric anchors are rates.
- **G-theory** [37] separates variance from recording, scenario, rater and run.

### 3.2 Validity frameworks & automated-scoring practice

Kane's argument [25], in its medical-education form [26], has four inferences:

| Inference | trainr claim | Evidence |
|---|---|---|
| Scoring | Observed behaviour → correct score and evidence | §1.1 A–E; rater training; detector accuracy |
| Generalisation | One recording → other raters, runs, scenario variants | G-study; test–retest |
| Extrapolation | Score → real-world communication | Correlation with faculty OSCE and SP ratings (later phase) |
| Implications | Use is beneficial and fair | Subgroup SMD; improvement studies; misuse monitoring |

- **Messick** [27] adds two concerns: construct-irrelevant variance and consequences. For trainr the threats are accent, camera, lighting, compression, OS gaze correction (§3.5), and cultural or neurodivergent gaze/nod norms. The AI Act itself cites cultural variability of expression (Recital 44) [1].
- **AERA/APA/NCME Standards: the 2014 edition is current.** A revision committee has been in place since 2024 [28]; a public-comment draft was expected in autumn 2026 (**UNVERIFIED**).
- **ETS** [21][22] thresholds:
  - QWK and Pearson ≥ 0.70; degradation ≤ 0.10; SMD ≤ 0.15.
  - Applied per task and to aggregated scores. For trainr, a "task" is one criterion × scenario.
  - Smarter Balanced/CTB tightened overall SMD to 0.12 and flag a drop in exact agreement > 0.05 [23]. ACT adds an SD-ratio criterion [24].

### 3.3 Explanation quality, stability, calibration

- **Reasons as citations.** ALCE separates *citation recall* (the statement is fully supported by what it cites) from *citation precision* (no irrelevant citations). Its NLI-based checker agreed with humans at κ 0.70 and 0.53 respectively, and strong LLMs fully supported only about half their statements on hard sets [54].
  - trainr's evidence is largely **deterministic to check**: does the timestamp fall in a doctor turn, does the quote match the ASR text, does a detected or gold event overlap the cited window?
  - Only "does this evidence justify the anchor?" needs human audit, or an LLM/NLI checker whose agreement with humans has been measured.
- **Faithfulness.** Chain-of-thought often omits what actually drove the answer (hint disclosed in 25% of cases for Claude 3.7 Sonnet, 39% for DeepSeek R1) [55]. Prove causality with counterfactual edits instead [53].
- **Stability.** Over 3 identical runs, LLM judges reached Krippendorff α of 0.33–0.79 on SummaC and 0.27–0.56 on MT-Bench. The best model gave the same verdict on all 3 runs for only 61.3% of MT-Bench items [56]. Fixed-seed, temperature-0 runs still varied by up to 15% in accuracy [57].
  - Pin model versions.
  - Take the median of 3–5 runs; abstain if runs differ by ≥ 2 points.
  - Re-validate after every change.
- **Calibration and abstention.** Standard LLM confidence is over-confident. *Selective evaluation* calibrates an abstention threshold on human labels and provably bounds disagreement with humans. Example: > 80% human agreement at ~80% coverage, where GPT-4 alone rarely reached 80% [58]. Map the abstain output to "insufficient evidence"; also abstain on poor signal.

### 3.4 Dataset notes

- **Licences.** NoXi, MPII, UDIVA, RECOLA-academic and Seamless (CC BY-NC) exclude product validation; NoXi even restricts derived models [68]. RECOLA sells a commercial licence [70]. CANDOR permits commercial use with no redistribution, no biometric templates, no synthetic likenesses, and 30-day deletion of removed items [72].
- **Domain.** Only NoXi, RECOLA and CANDOR are screen-mediated, and none is clinical. Seamless notes that remote talk differs from in-person talk in turn-taking and gaze [73].
- **Evidence gaps.** Only 10–11% of 146 studies of health-professions communication assessment report response-process or consequence evidence [51]. trainr's study should report both.

### 3.5 Synthetic validation data

**Scripted role-plays with planted behaviours** are the most valid synthetic route.
- Precedent: scripted videotapes at three performance levels established construct validity of the mini-CEX (and showed wide rater spread) [52].
- trainr's AI patient can trigger the moments (bad news, a patient cue) at which actors perform scripted behaviours: pause, nod, empathic statement, interruption, jargon, looking away.
- Design: script × actor × behaviour (present/absent/intensity) × nuisance (lighting, background, angle, gaze correction, compression). This gives CheckList-style minimum-functionality, invariance and directional tests [53].
- Actors deviate from scripts. **Annotate the rendered videos independently**; the script is not ground truth.

**AI-generated video (Nov 2026):**

| Tool | Length | Behaviour control | Notes |
|---|---|---|---|
| Veo 3.1 [75] | 4/6/8 s; extend 7 s × 20 → ≤ 148 s (720p) | Prompt only | GA on Vertex 17 Nov 2025 |
| Sora 2 [76] | — | — | Discontinued: app 26 Apr 2026, API 24 Sep 2026 |
| Kling 3.0 / AI Avatar 2.0 [77] | 3–15 s; avatar ≤ 5 min | Prompt; avatar gestures | Feb 2026 |
| Runway Act-Two [78] | ≤ 30 s | **Transfers a real actor's expressions and gestures** to another identity | Good for appearance-invariance (fairness) tests |
| HeyGen Avatar IV / V / 6 [79] | ≤ 30 min (**UNVERIFIED**) | `motion_prompt`, expressiveness levels; Avatar V presets for Expression, Gesture, **Gaze** | Avatar 6: 17 Nov 2026 (reported) |
| Synthesia Express-2 (-3 rolling out) [80] | Arbitrary, 1080p30 | Seed, motion diversity, intensity, framing | Presenter style |
| Tavus Phoenix-4 / 4.5 [81] | Real-time | Explicit emotion state; generated listening nods/backchannels | Could act as a synthetic "doctor" against the AI patient; timing is model-chosen |
| Hedra Character-3 [82] | ≤ 10 min (**UNVERIFIED**) | Text steering; over-dramatic gestures noted | — |
| OmniHuman 1.5 / v2 [83] | ~30 s / ≤ 300 s (**UNVERIFIED**) | Prompt | Closed |
| Wan2.2-S2V (Apache-2.0), InfiniteTalk (Apache-2.0), LongCat-Avatar 1.5 (MIT, reported) [84] | Follows audio; InfiniteTalk image→video drifts after ~1 min | Wan accepts a pose video | Self-hostable on AWS (Wan: 80 GB GPU) |

**Caveats.**
1. The prompt is not the label; re-annotate what was actually generated.
2. Presenter-trained avatars (constant camera gaze, beat gestures, disfluency-free TTS) shift behaviour distributions.
3. Artefacts (lip-sync, blinking, colour/identity drift) invite shortcut learning.
4. Likeness consent, C2PA provenance and the AI Act Art. 50 deep-fake disclosure apply if clips are shown to users.
5. **Real call software alters the signal.** Windows Studio Effects "Eye contact" (Standard/Teleprompter) and NVIDIA Maxine/Broadcast "Eye Contact" (within ~20°) redirect gaze to the camera; auto-framing and voice focus alter framing and audio [85]. Log or disable them, and include them as invariance factors.

### 3.6 Regulation details

**EU AI Act** [1] (as amended [2])
- **Definitions.**
  - Art. 3(39): emotion recognition = identifying or inferring "emotions or intentions of natural persons on the basis of their biometric data".
  - Recital 18 excludes physical states (pain, fatigue) and "the mere detection of readily apparent expressions, gestures or movements, unless they are used for identifying or inferring emotions": a frown, a smile, head or hand movement, a raised voice, whispering.
  - Unlike the GDPR, the AI Act's biometric-data definition has **no identification element** ([5] fn 160). trainr's face and voice features count as biometric data under the AI Act.
- **The ban.** Art. 5(1)(f) prohibits emotion inference "in the areas of workplace and education institutions", except for medical or safety reasons. It applies from 2 Feb 2025 (Art. 113(a); the Omnibus only adds later dates for new points (ba)/(bb)) [2].
- **Commission Guidelines** C(2025) 5052 (29 Jul 2025, non-binding) [5]:
  - ¶245: the ban covers identifying *and* inferring.
  - ¶248: "attitudes" do not escape it.
  - ¶249: smile counting is fine; concluding someone is happy, unhappy or angry is not.
  - ¶251: inference from text is out of scope.
  - ¶254: "workplace" includes trainees and candidates. Training use is allowed only if results are not shared with HR and cannot affect assessment.
  - ¶255: education includes vocational and continuing training. Inferring "interest and attention" is banned. Role-play training is allowed only if results "cannot impact the evaluation or certification". Gaze tracking without emotion inference is allowed.
  - ¶257: the medical exception means CE-marked therapeutic devices, not wellbeing or stress monitoring.
- **High-risk.**
  - Annex III areas: 1(c) emotion recognition; 3(a) admission; 3(b) "evaluate learning outcomes… in educational and vocational training institutions at all levels"; 4(a) recruitment; 4(b) "monitor and evaluate the performance and behaviour" of workers.
  - Art. 6(3) exemption, except that systems doing profiling are "always" high-risk. Art. 6(4) requires a documented assessment, plus Art. 49(2) registration, if claiming the exemption.
  - Art. 27 fundamental-rights impact assessment for public-body and public-service deployers. Art. 86 right to an explanation.
  - Applies from 2 Dec 2027 (Annex III) / 2 Aug 2028 (Annex I). Omnibus timeline: EP plenary 16 Jun 2026, Council 29 Jun, OJ 24 Jul, in force 27 Jul 2026 [2–4]. Fines for Art. 5 breaches: Art. 99(3).
- **Draft classification guidelines** (19 May 2026; consultation closed 23 Jul; still draft) [6]:
  - ¶¶210–213: point 3 covers formal, non-formal and continuing education.
  - ¶214: tools aimed at staff training fall under point 4.
  - ¶215: point-3 systems "will often perform profiling" and should be high-risk regardless of Art. 6(3).
  - ¶¶222–224: only *summative* evaluation is 3(b); formative feedback and tutoring are not.
  - ¶225: voluntary use with no credential is not high-risk.
  - ¶278: tools flagging issues "only to the worker" are not 4(b).
  - CDT: "no basis in the AI Act for distinguishing between formative and summative" [7]. ⚖️
- **Other Omnibus changes.** Art. 4 now requires measures "to support" AI literacy, with no guaranteed level. New Art. 4a allows processing special-category data for bias detection under strict safeguards [2]. Use self-reported demographics for fairness audits; Art. 5(1)(g) bans biometric inference of race.

**GDPR** [8]
- Biometric data (Art. 4(14)) requires that processing "allow or confirm the unique identification". Art. 9(1) covers biometric data "for the purpose of uniquely identifying". EDPB: video is not Art. 9 data unless processed to identify, and classification without identification falls outside Art. 9 ([9] ¶¶74–76, 80).
- Art. 22: *SCHUFA* treats a score that a third party "draws strongly on" as a decision [11]. Art. 35(3)(a): a DPIA is required for systematic evaluation that decisions rest on.
- EDPB: employees can consent only "in exceptional circumstances" ([10] ¶¶21–22).
- The GDPR Omnibus is still a proposal: Council mandate 21 Oct 2026; Parliament position expected Q1 2027 [12].

**US**
- **Illinois BIPA:** "voiceprint" and "scan of hand or face geometry"; $1,000/$5,000 per violation. SB 2979 (2 Aug 2024): one recovery per person per collection method; e-signatures count [13]. The 7th Circuit applied the change retroactively (law-firm report, **UNVERIFIED**) [14]. Whether non-identifying landmark analysis is "face geometry" is unsettled ⚖️.
- **Texas CUBI:** "record of hand or face geometry" and voiceprints; notice and consent before capture; up to $25,000 per violation. TRAIGA (1 Jan 2026) exempts AI training and evaluation unless used to identify [15].
- **Colorado SB 26-189** (effective 1 Jan 2027): applies to automated tools "used to materially influence" consequential decisions in education or employment. Requires developer documentation, notices and human review. AG rules adopted 19 Nov 2026; enforcement paused under a federal stipulated order [16][17].
- **California CPPA:** ADMT duties apply from 1 Jan 2027 for "significant decisions" (credentials, employment). Risk assessments are required for automated inference of an employee's or student's ability or performance (per law-firm summary, **UNVERIFIED** in rule text) [18][19].
- **Illinois AI Video Interview Act:** applies only if trainr evaluates job applicants. Requires notice, explanation and consent, and deletion within 30 days on request [20].

---

## 4. Regulatory constraints — must avoid / must document

**Must avoid**
- Any output or intermediate label attributing **emotion, intention or attitude** to the doctor from face, voice or body. Banned words include "anxious", "irritated", "bored", "uninterested", "inattentive", "disengaged", "seemed confident". Describe what is observable instead: "smiled at 02:14"; "looked off-screen for 38% of patient speech"; "182 wpm while explaining" [1][5]. Multimodal LLMs volunteer emotion words, so filter outputs.
- Relying on the "medical reasons" exception or on an institutional "training-only" emotion mode [5].
- Face recognition or speaker verification of the doctor, unless deliberately handled as biometric identification under GDPR Art. 9, BIPA and CUBI (explicit consent, written release, retention policy) [8][13][15].
- Scores as the sole basis for progression, certification or hiring decisions [11][16][18].
- Relying on employee consent [10].
- Automatically inferring race or ethnicity [1].

**Must document**
- **Intended purpose** (formative self-practice vs summative/employer use) and the contractual limits on use. This drives the Annex III classification [1][6].
- Either the Art. 6(3)/(4) "not high-risk" assessment and registration, or a high-risk compliance plan by 2 Dec 2027 [1][2].
- An **emotion-recognition exclusion file**: features used, why each is a "readily apparent" signal, the output filter, red-team results (E1).
- **GDPR file:** DPIA, lawful basis, Art. 13/14 notices, retention (prefer derived features over raw video), Art. 22 safeguards (human review, contestation), processor terms with AWS and model vendors.
- The **validation report** (§1) with subgroup results. It doubles as AI Act accuracy evidence and Colorado/California documentation [16][18].
- AI-literacy measures [2]; BIPA retention schedule and release records [13].

---

## 5. Risks, caveats, open questions

- **Ceiling.** If experts agree only at ICC ≈ 0.5 on a criterion, no AI can demonstrate more. Fix the anchors or drop the criterion.
- **One recording ≠ competence** (case specificity) [38]. Do not present a per-recording grade as a stable trait.
- **Grey zones ⚖️.**
  - Is a "warm/calm tone of voice" anchor an emotion inference, given that the guidelines read "emotion" widely [5]?
  - Are residents workers (4(b)), learners (3(b)) or both?
  - Will the formative carve-out survive the final guidelines [6][7]?
  - How far does BIPA's "face geometry" reach?
- **Moving targets.** Final high-risk guidelines, harmonised standards, the GDPR Omnibus, Colorado litigation [6][12][17].
- **Vendor drift.** Models and avatar tools change or vanish (Sora 2). Pin versions and budget for re-validation.
- **Fairness.** Gaze and nod norms vary by culture and neurotype, and gaze-correction features vary by device. Subgroups need ≥ ~30 recordings each (opinion).

---

## 6. Recommendations for trainr (my opinion)

1. **Pre-register §1.1 and report per criterion, including failures.** This turns "accurately" into falsifiable tests using established thresholds [21][22].
2. **Split each criterion into observable, timestamped behaviours plus a transparent mapping to 1–5. Reasons = an evidence list, not free chain-of-thought.** Behaviour coding reproduces far better than holistic rating (§1.2), evidence can be machine-checked [54], and this matches Recital 18 [1].
3. **Build the gold set in two waves.**
   - (a) A 50-recording pilot with real trainees and faculty: consented, EU-hosted, triple-rated, about 30% scripted planted-behaviour sessions to fill both ends of the scale.
   - (b) A frozen 150–200-recording test set, with non-verbal events double-coded on ≥ 30%.
   - Why: §1.3 sample-size maths; range restriction [45].
4. **Make "no emotion inference" an engineering invariant:** a behaviour-vocabulary allow-list, an output classifier and audit logs. The Art. 5 fine tier makes this cheaper than arguing later [1][5].
5. **Launch formative and learner-only:** results go to the doctor only, and contracts bar summative use. Open a high-risk track only if institutions ask for summative use. This fits the draft carve-outs (¶¶222–225, 278) but should not be relied on long-term [6][7]. ⚖️
6. **Stability by design:** pinned model IDs; median of 3–5 runs; abstain on disagreement or poor signal; regression-test every change [56–58].
7. **Use only licence-compatible public data:** CANDOR, PriMock57, Fareez, AnnoMI. Keep NoXi, MPII, UDIVA, RECOLA and Seamless out of product validation [68][70][71][73].
8. **Synthetic data for tests, real recordings for claims.** Use performance transfer and avatars for invariance/directional and fairness probes, and log the gaze-correction state (§3.5).
9. **Get legal review:** EU counsel before launch (classification, tone/empathy anchors, DPIA) and US counsel before US launch (BIPA/CUBI consent flows).

---

## 7. References (all accessed 2026-11-28)

1. Regulation (EU) 2024/1689 (AI Act) — EP & Council — https://eur-lex.europa.eu/eli/reg/2024/1689/oj — 13 Jun 2024 (Arts 3, 4, 5, 6, 27, 49, 50, 86, 99, 113; Recitals 18, 44, 56; Annex III).
2. Regulation (EU) 2026/1744 (Digital Omnibus on AI) — EP & Council — https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng — 8 Jul 2026 (OJ 24 Jul 2026).
3. "Digital Omnibus on AI", Legislative Train — European Parliament — https://www.europarl.europa.eu/legislative-train/spotlight-Simplification%202024-2029/file-digital-omnibus-on-ai — 2026.
4. "AI Omnibus enters into force" — European Commission — https://digital-strategy.ec.europa.eu/en/news/ai-omnibus-enters-force — 27 Jul 2026.
5. Commission Guidelines on prohibited AI practices, C(2025) 5052 final — European Commission — https://ai-act-service-desk.ec.europa.eu/sites/default/files/2025-08/guidelines_on_prohibited_artificial_intelligence_practices_established_by_regulation_eu_20241689_ai_act_english_ied3r5nwo50xggpcfmwckm3nuc_112367-1.PDF — 29 Jul 2025 (first published 4 Feb 2025: https://digital-strategy.ec.europa.eu/en/library/commission-publishes-guidelines-prohibited-artificial-intelligence-ai-practices-defined-ai-act).
6. Draft Commission guidelines on the classification of high-risk AI systems — European Commission — https://digital-strategy.ec.europa.eu/en/library/draft-commission-guidelines-classification-high-risk-ai-systems — 19 May 2026; PDF read: https://euaipolicy.org/downloads/sources/b1df0ffb30310e126c7e060e03c9b5aab97c0a2ab61a2f3e3e00ede3655e2792.pdf; status page https://digital-strategy.ec.europa.eu/en/policies/guidelines-ai-high-risk-systems (25 Nov 2026).
7. Consultation submission on draft high-risk guidelines — Center for Democracy & Technology — https://cdt.org/wp-content/uploads/2026/07/High-risk-AI-systems-guidelines-consultation-submission.pdf — 23 Jul 2026.
8. Regulation (EU) 2016/679 (GDPR) — https://eur-lex.europa.eu/eli/reg/2016/679/oj — 27 Apr 2016.
9. Guidelines 3/2019 on video devices, v2.0 — EDPB — https://www.edpb.europa.eu/sites/default/files/files/file1/edpb_guidelines_201903_video_devices_en_0.pdf — 29 Jan 2020.
10. Guidelines 05/2020 on consent, v1.1 — EDPB — https://www.edpb.europa.eu/system/files/documents/files/file1/edpb_guidelines_202005_consent_en.pdf — 4 May 2020.
11. C-634/21 *SCHUFA Holding (Scoring)* — CJEU — https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex%3A62021CJ0634 — 7 Dec 2023.
12. Council press release on Digital Omnibus mandate — Council of the EU — https://www.consilium.europa.eu/en/press/press-releases/2026/10/21/digital-rulebook-council-agrees-position-to-simplify-data-protection-privacy-and-cyber-reporting-rules/ — 21 Oct 2026; IAPP — https://iapp.org/news/a/mcgrath-unpacks-european-commissions-stance-on-digital-rulebook-updates — 19 Nov 2026.
13. Public Act 103-0769 (SB 2979) amending BIPA (740 ILCS 14) — Illinois GA — https://www.ilga.gov/documents/legislation/publicacts/103/103-0769.htm — 2 Aug 2024.
14. BIPA retroactivity update — Davis Wright Tremaine (secondary) — https://www.dwt.com/blogs/privacy--security-law-blog/2024/08/illinois-bipa-biometrics-law-amended-for-damages — updated 20 Apr 2026.
15. Tex. Bus. & Com. Code §503.001 — https://statutes.capitol.texas.gov/getstatute.aspx?Code=BC&Value=503.001 ; HB 149 (TRAIGA) — https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm — eff. 1 Jan 2026.
16. SB26-189 — Colorado GA — https://leg.colorado.gov/bills/sb26-189 — 14 May 2026; Colorado AG rulemaking — https://coag.gov/ai/ — Nov 2026.
17. Colorado enforcement order coverage — PPC Land (secondary) — https://ppc.land/court-blocks-colorado-ai-law-enforcement-until-14-days-after-xai-ruling/ — 22 Nov 2026.
18. CCPA updates / ADMT regulations — California Privacy Protection Agency — https://www.cppa.ca.gov/regulations/ccpa_updates.html ; text https://www.cppa.ca.gov/regulations/pdf/ccpa_statute_eff_20260101.pdf — eff. 1 Jan 2026.
19. CCPA regulations summary — Greenberg Traurig (secondary) — https://www.gtlaw.com/en/insights/2025/9/revised-and-new-ccpa-regulations-set-to-take-effect-on-jan-1-2026-summary-of-near-term-action-items — Sep 2025.
20. Artificial Intelligence Video Interview Act, 820 ILCS 42 — https://law.justia.com/codes/illinois/chapter-820/act-820-ilcs-42/ — eff. 1 Jan 2020 (amended 2022).
21. Williamson DM, Xi X, Breyer FJ. "A Framework for Evaluation and Use of Automated Scoring." *EM:IP* 31(1) — https://onlinelibrary.wiley.com/doi/10.1111/j.1745-3992.2011.00223.x — Mar 2012.
22. Ramineni C et al. "Evaluation of the e-rater® Scoring Engine for the GRE® Issue and Argument Prompts." ETS RR-12-02 — https://doi.org/10.1002/j.2333-8504.2012.tb02284.x — Jun 2012.
23. "Pilot Test Automated Scoring Research Studies" — Smarter Balanced/CTB — https://www.smarterapp.org/documents/PilotTest_AutomatedScoringResearchStudies.pdf — n.d.
24. "Establishing Standards of Best Practice in Automated Scoring" — ACT — https://www.act.org/content/dam/act/unsecured/documents/R2100-auto-scoring-standards-2021-07.pdf — Jul 2021.
25. Kane MT. "Validating the interpretations and uses of test scores." *J Educ Meas* 50(1):1–73 — https://doi.org/10.1111/jedm.12000 — 2013 (bibliographic; via [26]).
26. Cook DA et al. "A contemporary approach to validity arguments: a practical guide to Kane's framework." *Med Educ* 49 — https://doi.org/10.1111/medu.12678 — 2015.
27. Messick S. "Validity of psychological assessment." *Am Psychol* 50(9) — https://doi.org/10.1037/0003-066X.50.9.741 — 1995 (bibliographic).
28. Standards for Educational and Psychological Testing & revision news — AERA/APA/NCME — https://www.apa.org/science/programs/testing/standards — accessed 2026-11-28.
29. Koo TK, Li MY. ICC selection and reporting guideline. *J Chiropr Med* — https://doi.org/10.1016/j.jcm.2016.02.012 — 2016.
30. McGraw KO, Wong SP. *Psychol Methods* 1:30–46 (1996); Shrout PE, Fleiss JL. *Psychol Bull* 86:420–428 (1979) — bibliographic.
31. Bonett DG. "Sample size requirements for estimating intraclass correlations with desired precision." *Stat Med* 21 — https://doi.org/10.1002/sim.1108 — 2002.
32. Zou GY. "Sample size formulas for estimating ICCs with precision and assurance." *Stat Med* — https://doi.org/10.1002/sim.5466 — 2012.
33. Krippendorff K. "Reliability in content analysis." *Hum Commun Res* 30(3) — https://doi.org/10.1093/hcr/30.3.411 — 2004.
34. Gwet KL. "Computing inter-rater reliability and its variance in the presence of high agreement." *BJMSP* — https://doi.org/10.1348/000711006X126600 — 2008.
35. Bland JM, Altman DG. *Lancet* 1:307–310 — https://doi.org/10.1016/S0140-6736(86)90837-8 — 1986 (bibliographic).
36. Mesaros A, Heittola T, Virtanen T. "Metrics for Polyphonic Sound Event Detection." *Appl Sci* 6(6):162 — https://doi.org/10.3390/app6060162 — 2016.
37. Crossley J et al. "Generalisability: a key to unlock professional assessment." *Med Educ* 36 — https://doi.org/10.1046/j.1365-2923.2002.01320.x — 2002 (bibliographic).
38. Brannick MT et al. "A systematic review of the reliability of OSCE scores." *Med Educ* 45 — https://doi.org/10.1111/j.1365-2923.2011.04075.x — 2011.
39. Ilgen JS et al. "Checklists versus global rating scales in simulation-based assessment." *Med Educ* 49 — https://doi.org/10.1111/medu.12621 — 2015.
40. Cömert M et al. "Assessing communication skills of medical students in OSCEs — systematic review of rating scales." *PLoS One* — https://doi.org/10.1371/journal.pone.0152717 — 2016.
41. Mortsiefer A et al. "Examiner characteristics and interrater reliability in a communication OSCE." *Patient Educ Couns* — https://doi.org/10.1016/j.pec.2017.01.013 — 2017.
42. Peterson EB, Calhoun AW, Rider EA. Modified Kalamazoo checklist reliability. *Patient Educ Couns* — https://doi.org/10.1016/j.pec.2014.07.013 — 2014.
43. GKCSAF inter/intrarater reliability in OT interns. *Am J Occup Ther* — https://doi.org/10.5014/ajot.2024.050386 — 2024.
44. Simmenroth-Nayda A et al. Calgary-Cambridge guides psychometrics. *Int J Med Educ* — https://doi.org/10.5116/ijme.5454.c665 — 2014.
45. Ju YJ et al. GPT-based rater using GKCSAF. *Med Teach* — https://doi.org/10.1080/0142159X.2025.2532783 — 2026.
46. "Validity of Generative AI in Evaluating Medical Students in OSCE." *JMIR Form Res* 9:e79465 — https://formative.jmir.org/2025/1/e79465 — Dec 2025.
47. "Automated Scoring of Communication Skills in Physician-Patient Interaction." BEA 2025 (NBME) — https://doi.org/10.18653/v1/2025.bea-1.66 — 2025.
48. D'Agostino TA, Bylund CL. NAAS. *Patient Educ Couns* — https://doi.org/10.1016/j.pec.2010.07.043 — 2011.
49. Murphy NA et al. "Reliability and validity of nonverbal thin slices." *PSPB* — https://doi.org/10.1177/0146167214559902 — 2015.
50. Stepanikova I et al. PCP–older patient non-verbal communication. *JGIM* — https://doi.org/10.1007/s11606-011-1934-z — 2012.
51. Dorrestein L et al. Validity evidence for communication skills assessment: scoping review. *BMJ Open* — https://doi.org/10.1136/bmjopen-2024-096799 — 2025.
52. Holmboe ES et al. "Construct validity of the miniCEX." *Acad Med* 78 — https://doi.org/10.1097/00001888-200308000-00018 — 2003.
53. Ribeiro MT et al. "Beyond Accuracy: Behavioral Testing of NLP Models with CheckList." ACL 2020 — https://aclanthology.org/2020.acl-main.442/ — 2020.
54. Gao T et al. "Enabling LLMs to Generate Text with Citations" (ALCE). EMNLP 2023 — https://aclanthology.org/2023.emnlp-main.398/ — 2023.
55. Chen Y et al. (Anthropic). "Reasoning Models Don't Always Say What They Think." — https://arxiv.org/abs/2505.05410 — May 2025.
56. Haldar R, Hockenmaier J. "Rating Roulette." Findings of EMNLP 2025 — https://aclanthology.org/2025.findings-emnlp.1361/ — Nov 2025.
57. Atil B et al. "Non-Determinism of 'Deterministic' LLM Settings." — https://arxiv.org/abs/2408.04667 — Apr 2025 (v).
58. Jung J, Brahman F, Choi Y. "Trust or Escalate." ICLR 2025 — https://arxiv.org/abs/2407.18370 — 2025.
59. PriMock57 — Babylon Health — https://github.com/babylonhealth/primock57 ; https://aclanthology.org/2022.acl-short.65/ — 2022.
60. Fareez F et al. Simulated patient–physician interviews. *Sci Data* 9:313 — https://www.nature.com/articles/s41597-022-01423-1 — Jun 2022.
61. Yim W et al. Aci-bench. *Sci Data* — https://www.nature.com/articles/s41597-023-02487-3 ; https://github.com/wyim/aci-bench — Sep 2023.
62. Yao Z et al. MedQA-CS. EACL 2026 — https://aclanthology.org/2026.eacl-long.292/ — Mar 2026.
63. OSCE-SimBench / Korean OSCE dialogues — https://arxiv.org/abs/2610.29312 ; https://huggingface.co/datasets/nwirandx/Korean-OSCE-history-taking-dialogues — Oct 2026.
64. Multi-agent AI-SP training system & corpus — https://arxiv.org/abs/2609.10939 — Sep 2026.
65. AnnoMI — https://github.com/uccollab/AnnoMI ; Wu Z et al. *Future Internet* 15(3):110 — https://www.mdpi.com/1999-5903/15/3/110 — Mar 2023.
66. Pérez-Rosas V et al. "What Makes a Good Counselor?" ACL 2019 — https://aclanthology.org/P19-1088/ — 2019.
67. Sharma A et al. EPITOME. EMNLP 2020 — https://aclanthology.org/2020.emnlp-main.425/ ; https://github.com/behavioral-data/Empathy-Mental-Health — 2020.
68. Cafaro A et al. NoXi. ICMI 2017 — https://nottingham-repository.worktribe.com/OutputFile/894711 ; EULA https://multimediate-challenge.org/assets/pdf/EULA-NoXi.pdf — 2017.
69. MultiMediate — https://www.multimediate-challenge.org/Description/ ; https://www.multimediate-challenge.org/Dataset/ ; https://multimediate-challenge.org/datasets/Dataset_MPII/ ; https://www.multimediate-challenge.org/leaderboards/leaderboard_engagement — 2021–2026.
70. Ringeval F et al. RECOLA. FG 2013 — https://recola.human-ist.ch/data/emoSPACE13_RECOLA_Database.pdf ; https://recola.human-ist.ch/download.html — 2013/2025.
71. UDIVA — https://chalearnlap.cvc.uab.cat/dataset/41/description/ ; licence https://data.chalearnlap.cvc.uab.es/UDIVA_ICCV2021/webpage/UDIVA_v0.5_license.pdf — 2021.
72. CANDOR corpus, licence v2.2 — BetterUp — https://huggingface.co/datasets/betterup/candor-tabular — Nov 2026.
73. Seamless Interaction — Meta — https://huggingface.co/datasets/facebook/seamless-interaction ; https://arxiv.org/abs/2506.22554 — Jun 2025.
74. Observer dataset. *JAMIA* 33(2) — https://pmc.ncbi.nlm.nih.gov/articles/PMC12844583/ ; https://observer.med.upenn.edu/ — Oct 2025.
75. Veo 3.1 — Google — https://ai.google.dev/gemini-api/docs/video ; https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/veo/3-1-generate — 2025–2026.
76. Sora 2 API reference (shutdown notice) — OpenAI — https://developers.openai.com/api/reference/resources/videos/methods/create ; https://openai.com/index/creating-with-sora-safely/ — 2026.
77. Kling 3.0 guide — https://kling.ai/quickstart/klingai-video-3-model-user-guide (Feb 2026); Kling AI Avatar 2.0 — https://kling.ai/release-note/release-notes/9bbqv0a76z.
78. Runway Act-Two — https://help.runwayml.com/hc/en-us/articles/42311337895827-Performance-Capture-with-Act-Two — 2025–2026.
79. HeyGen — https://developers.heygen.com/avatar-iv ; https://help.heygen.com/en/articles/12805098-fine-tune-avatar-gestures-and-movements-with-custom-motion-prompts-avatar-iv-v ; secondary: https://clipversus.com/compare/heygen-avatar-6-vs-avatar-iv/ — Nov 2026.
80. Synthesia Express-2 — https://synthesiaresearch.github.io/express-video/ ; Express-3 help — https://help.synthesia.io/en/articles/6341418-what-stock-avatars-are-available-in-synthesia — 2025–2026.
81. Tavus Phoenix-4 — https://www.tavus.io/blog/phoenix-4-real-time-human-rendering-with-emotional-intelligence (18 Feb 2026); docs https://docs.tavus.io/sections/conversational-video-interface/quickstart/emotional-expression ; Phoenix-4.5 https://www.tavus.io/phoenix (Sep 2026).
82. Hedra review (secondary) — https://gengrades.com/hedra — Nov 2026.
83. Avatar model roundup incl. OmniHuman v2 (secondary) — https://www.teamday.ai/blog/best-ai-avatar-models-2026 — Nov 2026.
84. InfiniteTalk — https://github.com/MeiGen-AI/InfiniteTalk ; Wan2.2-S2V — https://huggingface.co/Wan-AI/Wan2.2-S2V-14B — 2025–2026.
85. Windows Studio Effects — https://support.microsoft.com/en-us/windows/ai/ai-features/windows-studio-effects ; NVIDIA Maxine Eye Contact — https://developer.nvidia.com/blog/improve-human-connection-in-video-conferences-with-nvidia-maxine-eye-contact/ — 2023–2026.
