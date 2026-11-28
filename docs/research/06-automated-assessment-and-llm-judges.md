# 06: Automated assessment of clinical communication and LLM-as-a-judge techniques

**Researched:** 2026-11-28

**Scope:** What 2023–2026 research and practice (plus a few older anchor studies) show about automatically scoring clinical communication from transcripts, audio and video. It covers which LLM-as-a-judge techniques give the highest agreement with expert raters, how to feed non-verbal signals to an LLM judge, and how to keep the judge's reasons faithful. It ends with a recommended judge design for trainr. Perception tools (01, 02), communication frameworks (03), AWS details (04) and validation and regulation (05) belong to sibling reports and are only touched on where a design decision depends on them. Numbers come from the primary papers' abstracts or full texts. Anything I could not confirm is marked **UNVERIFIED**.

---

## TL;DR

1. **Agreement depends on how observable the item is.** Transcript-based LLM scoring reaches κ ≈ 0.83–0.88 on concrete checklist or binary items, such as history-taking coverage and "summarised the history" [1,7]. It falls on interpersonal items:
   - communication-domain ICC 0.29, against 0.54 for information gathering [5];
   - holistic empathy ICC 0.146, with scores compressed together [8];
   - MI complex reflections κ = 0.00 [14];
   - anchored 1–5 MIRS items: exact agreement only 0.27–0.44, but within-one-point agreement 0.67–0.87 [2].

   → Break every criterion into low-inference, observable indicators, and promise agreement "within one point", not exact agreement.
2. **Scoring non-verbal behaviour by feeding video straight to an LLM is not credible yet.** In the only clinical test I found, Gemini 1.5 Pro scored the MIRS non-verbal items and systematically disagreed with human raters (Krippendorff's α = −0.47) [2]. Video-LLMs score 20–30% on non-verbal reasoning, against 86% for humans [42]. HireVue dropped visual analysis (2020) and vocal-tone analysis (2021), saying they added little predictive value [30–32]. BR24 showed that glasses, a background bookshelf or a brightness change shifted Retorio's scores [33].

   → Measure non-verbal behaviour with dedicated detectors, give the LLM timestamped events, keep non-verbal criteria separate, and describe behaviour, never emotion (EU AI Act Art. 5(1)(f) and Recital 18) [37].
3. **Checklist-based, evidence-first judging is the best-supported pattern.** On HealthBench, GPT-4.1 grading binary rubric criteria matched physicians (macro-F1 0.709; above the average physician in 5 of 7 themes) [24]. Checklists raise agreement both between judge and humans and between judges [54,55]. Locking in the evidence before choosing a score reduces after-the-fact rationalisation [87].
4. **Give the judge the whole conversation, not retrieved chunks.** Scoring with the full transcript reached κ 0.88, against 0.56 with retrieved chunks [1]. A 20-minute consultation plus its features fits well below the ~32k-token range where long-context accuracy drops sharply [79].
5. **No prompting technique wins everywhere.** Chain-of-thought (CoT, step-by-step reasoning before the answer), few-shot and multi-step prompting did not beat zero-shot on MIRS [2]. Yet few-shot + CoT was the best setup for rubric-scored clinical summaries [20]. A reasoning model graded slightly worse than a non-reasoning one on HealthBench (o3 0.681 vs GPT-4.1 0.709) [24]. → Treat CoT, extended thinking and few-shot examples as settings to choose per criterion on held-out human ratings.
6. **Combine many judgments, and use disagreement to abstain.**
   - Take the mean of several sampled scores; it beats the single greedy answer [67].
   - Juries of different model families beat single judges [58]. In MedHELM a jury reached ICC 0.47 with clinicians, against 0.43 between clinicians [25].
   - When four models agreed, κ rose from 0.88 to 0.95 on the 86% of cases they agreed on [1].
   - Agreement between judges does not prove agreement with humans [74].
7. **Expect lenient scores and rewards for surface markers, then calibrate.** LLM judges over-score weak performances, under-score excellent ones and reward formulaic empathy phrases [8]. They tend to be lenient [60] and are swayed by order, length and stated authorship [51,59,85]. Each criterion needs calibrating against human scores; in LLM-Rubric, calibration halved the error [63]. Counterfactual tests are also needed: change one input and check the score moves only when it should.
8. **Check the reasons; don't take them on trust.** CoT often hides what drove a decision: models revealed a hint they used often <20% of the time [84], and judges almost never mentioned cues that flipped their verdict [85]. Guardrails:
   - stable evidence IDs;
   - programmatic quote and timestamp checks;
   - schema-constrained JSON output (Bedrock structured outputs), noting that Claude Citations cannot be combined with structured outputs [91,92];
   - where possible, compute the score in code from verified checklist items [86].
9. **The human reference is noisy too.** Differences between faculty raters explained 37% of the leftover score variance [5]. A single instructor's ICC(2,1) was 0.38 [6]. A single expert's ICC was 0.54, against 0.85 for the mean of 5 experts [9]. Use ≥2–3 trained raters per calibration encounter: about 70–100 multi-rated encounters are needed to estimate an ICC near 0.7 to ±0.1 [81]. Authors of the larger agreement studies recommend formative use only [5,8], and the scoping review found mostly feasibility-stage evidence [12].

---

## 1. Prior automated-assessment studies

| Study | Task / construct | Data | Model & method | Agreement with humans | Failure modes / notes |
|---|---|---|---|---|---|
| Shakur et al. 2024 [1] | OSCE item "summarised the patient's history?" (binary) | 2,027 OSCE videos (2019–22), Whisper-v3 | GPT-4, Claude 3.5 Sonnet/Opus, Llama-3-70B; zero-shot CoT, retrieval (RAG), ensembles | κ 0.88 (GPT-4), 0.86 (Sonnet 3.5), 0.83 (Llama-3-70B) in 2021–22; κ 0.36–0.61 in 2019–20; RAG on chunks κ 0.56; 4 models unanimous: κ 0.95 on 86% of cases | The 2021 jump is attributed to a change in *human* grading. Agreement lower when the grade is 0; varies by station |
| Geathers et al. 2025 [2] | Master Interview Rating Scale (MIRS), 28 items, anchored 1–5 | 10 OSCE cases, 174 expert-consensus scores | GPT-4o, Claude 3.5, Llama 3.1, Gemini 1.5 Pro; zero-shot / CoT / few-shot / multi-step | Exact 0.27–0.44; ±1 0.67–0.87; pass/fail threshold 0.75–0.88; α 0.98 within-rater at T = 0. Video (Gemini) on 2 non-verbal items: α −0.47 | No added technique beat zero-shot. Few-shot made models copy example wording; multi-step missed transcript content |
| Hicke et al. 2026, MedSimAI [3] | MIRS proficiency thresholds | 410 students, 1,024 encounters, 3 schools | LLM patient + LLM assessor | 87% accuracy at proficiency thresholds | Differences by institution and case |
| Mutluer et al. 2026 [4] | Calgary-Cambridge, 8 elements, phrase-level | 200 OSCEs (160 test), Whisper | Claude 3.5 Sonnet + retrieved human examples; no surrounding dialogue | micro-F1 0.77 (0.62 closure to 0.89 information gathering) | Over-labels: precision < recall for every element. "Builds a relationship" excluded because it needs vocal and visual cues |
| Gao et al. 2026 [5] | History-taking + communication (0–100) | 92 students, 15-min voice virtual patient, 10 faculty | DeepSeek-V3, calibrated prompt | ICC(2,1) 0.51 total; 0.54 information gathering; **0.29 communication**; mean absolute error 3.1 | Proportional bias (the AI–faculty gap changes with score level), ceiling effects; authors say formative use only |
| Takahashi et al. 2026 [6] | MIRS 25 items (0–125) | 7 transcripts × 5 instructors | GPT-o1 Pro, GPT-5 Pro, 5 seeds | r 0.90, concordance (CCC) 0.88; AI ICC(3,1) 0.77–0.82, against instructors' ICC(2,1) 0.38 | Very small sample |
| Holderried et al. 2024 [7] | History-taking feedback, 45 categories | 106 conversations, 1,894 question–answer pairs | GPT-4 simulated patient + feedback | κ 0.832 | κ < 0.6 in 8 of 45 categories (overly specific) |
| Drouot & Percivalle 2026, ATENA [8] | Clinical empathy (ECCS) when disclosing a diagnosis | 129 simulations | GPT-3.5-Turbo | **ICC 0.146**; bias +0.80; limits of agreement −1.57 to +3.16 | 76% of scores in 4.2–4.3. Over-scores weak and under-scores excellent work; reacts to formal empathy phrases |
| Iqbal et al. 2026 [9] | Informed consent (AETCOM), 19 items | 33 interns, 5 experts | LLM rater chatbot | Bias −0.53 vs expert mean; AI test–retest ICC 0.90 | Single expert ICC 0.54; mean of 5 experts 0.85 |
| Brace et al. 2026 [10] | Weight-sensitivity checklist, 11 items (SimConverse) | 41 development + 30 student transcripts | Commercial LLM grader, iterative prompt tuning | Gwet AC1 ≥ 0.71 on 7 items; one item 0.56 → 0.89 after tuning | Items needing broader context stayed at 0.42–0.66 |
| Cardozo et al. 2026 [14] | MI techniques (OARS) + 21-item adherence checklist | 72 facilitator messages | GPT-4.1 | κ 0.66–0.91 on simple codes; adherence AI–human κ 0.67, against human–human 0.53 | Complex reflections κ 0.00 |
| Chen et al. 2026 [15] | Therapist empathy, rapport | 1,573 psychotherapy sessions | 6 LLMs compared | ICC 0.60–0.75 (empathy); 0.81 (rapport) | — |
| Pellemans et al. 2024 [16] | MI behaviour codes in chat | 253 sessions, 23,982 coded messages | Fine-tuned BERTje | κ 0.69 (counsellor codes) | Needs a large labelled corpus |
| Han et al. 2026 [18] | MI codes from raw audio | 5 sessions | Audio-language model; 4 prompts × 3 samples, majority vote | macro-F1 0.46, better than single-pass | Tiny dataset; low absolute accuracy |
| Tu et al. 2025, AMIE [19] | Consultation quality (PACES, PCCBP, GMCPQ) | 159 scenarios, text-based OSCEs | Auto-evaluator using its own step-by-step reasoning | "Good alignment… comparable to inter-specialist agreement" on 4 PACES axes; numbers **UNVERIFIED** (not extracted) | Used to develop the model, not to grade learners |
| Zhang W et al. 2026, AMTES [23] | Practice-platform score vs a real OSCE station | 473 students | LLM virtual-patient trainer | Spearman ρ 0.39 with the independently scored OSCE | Only modest evidence that platform scores predict exam performance |
| Arora et al. 2025, HealthBench [24] | Physician-written rubric criteria, met / not met | 60,896 graded examples | GPT-4.1 grader | macro-F1 0.709 (o3 0.681); above the average physician in 5 of 7 themes | Prompts were tuned on GPT-4.1 |
| Bedi et al. 2025, MedHELM [25] | Outputs of clinical tasks | 56 validation instances | Jury of 3 LLMs | ICC 0.47, against 0.43 between clinicians | Small validation subset |
| Pakull et al. 2026 [26] | German clinical texts | 4 datasets | 6 open-weight judges × 3 judging formats | Swapping experts for LLM judges changed 57.2% of absolute-score categories, flipped 41.7% of pairwise winners and missed 10.2% of errors | All judges showed position and identity bias |

---

## 2. Judge techniques and their measured effect

| Technique | Measured effect on agreement with humans | Cost | Sources |
|---|---|---|---|
| One criterion at a time, behaviourally anchored scales (BARS) | No head-to-head comparison found for clinical communication. Indirect evidence: a single holistic empathy score had ICC 0.146 [8]; per-item MIRS reached ±1 agreement of 0.67–0.87 [2]; AI interview ratings track BARS-based human ratings better than less structured ones [41]; judging several attributes in one prompt causes anchoring [65] | 1 call per criterion | [2,8,41,65] |
| Checklist decomposition (yes/no sub-items) | CheckEval: +0.45 agreement between judge models, strong correlation with humans [54]. TICK: exact agreement with humans 46.4% → 52.2% [55]. HealthBench binary criteria: macro-F1 0.709, about physician level [24]. RocketEval: r 0.965 with a 2B judge, but this is a ranking of *systems* [56]. Clinical binary items: κ 0.83–0.88 [1,7] | Low; effort goes into writing checklists | [1,7,24,54–56] |
| Evidence first (extract → verify → score) | "Proof-before-preference" clearly makes judges less swayed by irrelevant cues [87]. AMIE's evaluator analysed the dialogue before rating [19]. Asking the judge to explain improves correlation [53] | +1 call | [19,53,87] |
| Full transcript vs retrieved chunks | κ 0.88 full transcript vs 0.56 retrieved chunks [1] | More input tokens | [1] |
| Chain-of-thought before the score | Mixed results. No gain, or a drop, on MIRS [2]. Best option (with few-shot) for clinical summaries [20]. +13% accuracy only when paired with a rubric [66]. CoT narrows the spread of the score distribution and can hurt [67] | ~1.5–3× tokens | [2,20,66,67] |
| Reasoning ("thinking") models as judges | Mixed results. GPT-4.1 0.709 vs o3 0.681 and o4-mini 0.692 [24]. Thinking added ~10 points of accuracy for small Qwen3 models at under 2× cost [72]. Reasoning models are more accurate but still biased (position, reasoning-like phrasing) [71,73]. A reasoning-distilled model was *more* inconsistent [68] | 2–10× tokens and latency | [24,68,71–73] |
| Scoring from the distribution (G-Eval probability weighting, mean of samples) | G-Eval reached Spearman 0.514, estimating probabilities from 20 samples because GPT-4 exposed no token probabilities [52]. Mean beat mode in every setting [67]. TrustJudge cut score-comparison inconsistency from 23.3% to 14.9% [68] | ×k calls | [52,67,68] |
| Few-shot anchor examples | Mixed results. +12.6% accuracy [66]. Few-shot + CoT best (AC1 0.77–0.85) [20]. Hurt on MIRS, because models copied the examples' wording [2]. Small prompt-format changes moved κ by up to ±0.07 [58] | Longer prompts | [2,20,58,66] |
| Repeated sampling / self-consistency | A majority vote over 12 reasoning paths beat single-pass audio MI coding [18]. Pairwise verdicts flip 13.6% between identical runs; ~11 runs are needed to recover a stable majority 95% of the time [70]. T = 0 gives α 0.98 within-rater [2], but being reliable is not the same as being right | ×k calls | [2,18,70] |
| Panel of judges from different model families | PoLL beat a single GPT-4, with less same-model bias, at about 7× lower cost [58]. MedHELM jury ICC 0.47 vs 0.43 between clinicians [25]. Unanimity of 4 models: κ 0.95 on 86% of cases [1]. Rewriting the rubric without human labels raised agreement between judges by +0.069 α, but did *not* raise agreement with humans [74] | ×J calls | [1,25,58,74] |
| Selective evaluation (abstain or escalate to a human) | Guarantees a target level of human agreement in exchange for coverage [62]; see the unanimity filter above [1] | Human review of escalated cases | [1,62] |
| Pairwise vs absolute (pointwise) scoring | Pairwise preferences flipped in ~35% of cases with distracting features, vs 9% for absolute scores [69]; 13.6% flips between identical runs [70] | Pairwise needs reference outputs | [69,70] |
| Fine-tuned open judges (e.g., Prometheus 2) | Pearson +0.2 over other open evaluators [57], but 40–52% inconsistent when the answer order is swapped [77] | Training data and hosting | [57,77] |
| Post-hoc calibration on human labels | LLM-Rubric: error (RMSE) < 0.5 on a 1–4 scale, 2× better than uncalibrated [63]. Prediction-powered inference: up to +50% effective human sample size for group-level estimates [80] | Needs a labelled set | [63,80] |
| Order and position bias mitigation | Reordering answers let Vicuna-13B "beat" ChatGPT on 66/80 queries; balanced-position and multiple-evidence calibration reduce this [59]. Prompting and in-context learning cut reasoning models' biases by up to 19–27% [71] | Small | [59,71] |
| Long-context management | NoLiMa: at 32K tokens, 11 of 13 models fell below 50% of their short-context score (GPT-4o 99.3% → 69.7%) [79]. Information in the middle of long inputs is used worst [78] | — | [78,79] |

---

## 3. Details

### 3.1 LLM scoring of clinical communication from transcripts

**Recurring patterns across studies.**

- **Concrete behaviours with clear wording agree best.** These are questions, signposting, explicit empathy statements and giving information. Calgary-Cambridge F1 was 0.83–0.89 for gathering information, structure and verbal empathy, against 0.62–0.70 for closure, sharing information and the patient's perspective [4]. In MI coding, "giving information" reached κ 0.91 while complex reflections reached κ 0 [14]. Checklist items about specific content could be tuned to AC1 0.89, while items that depend on context stayed ≤ 0.66 [10].
- **Holistic and interpersonal judgements are where LLMs fail.** Typical problems are compressed scores and leniency [8], and low ICC for "communication" [5] and for subjective teaching dimensions [27].
- **Agreement is limited by the human reference.** Shakur's κ rose from 0.36–0.61 in 2019–20 to 0.87–0.88 after human grading practice changed in 2021 [1]. Differences between faculty raters explained 37% of the leftover score variance [5]. Single-rater ICCs were 0.38–0.54 [6,9]. Mutluer could not measure agreement between human coders, so there is no human ceiling to compare against [4].
- **Repeatable is not the same as valid.** Claude was effectively deterministic (ICC ≥ 0.99) [20], within-rater α was 0.98 at T = 0 [2] and AI test–retest ICC was 0.89–0.90 [9,22]. Yet agreement with humans was much lower in several of the same studies.
- **Reviewing disagreements can favour the model.** In a written clinical-record rubric task, experts reading Claude's reasoning judged 63.8% of the disagreements to be model hits [21]. This helps with adjudication, but it is also an automation-bias risk.

**Simulated-patient platforms with automated feedback (2024–2026).**

| Platform | Type | How it scores | Evidence |
|---|---|---|---|
| SimConverse | Commercial, voice | Faculty-written rubric items roll up to section pass thresholds, with mandatory sections [11] | One independent agreement study [10] |
| MedSimAI | Cornell/Yale/UCSF | Aligned to MIRS | 87% threshold accuracy [3] |
| SOPHIE | Rochester | Automated feedback | RCT, n = 51: serious-illness communication improved vs reading material, β = 0.09 [13] (measures training effect, not scoring accuracy) |
| AI Patient Actor | Dartmouth, open-source | Immediate feedback | [29] |
| GPT-4 virtual patient (SimInsights/Hyperskill) | Academic build on a commercial authoring tool | A feedback agent rates empathy and SPIKES adherence | [28] |
| ATENA | Nice, France | Automated empathy scoring | [8] |
| AMTES | China | Practice scores | [23] |

A 2026 scoping review found 21 studies of 20 systems, 71% published since 2024. Checklist coverage was the most common scoring method, and agreement with humans was mixed, including score inflation [12]. Most platforms score transcripts only. None of those I found had validated non-verbal scoring.

**Rubrics used for medical dialogue agents.**

- **AMIE** was evaluated with:
  - PACES, the Royal College of Physicians' clinical examination marking scheme;
  - PCCBP, consensus best practices for patient-centred communication;
  - GMCPQ, the UK General Medical Council patient questionnaire.

  Patient actors rated the PACES components "Managing Patient Concerns" and "Maintaining Patient Welfare", plus a PCCBP checklist for "Fostering the Relationship". An LLM auto-evaluator that analysed each dialogue before rating it was validated on 4 PACES axes [19].
- **HealthBench** uses 48,562 conversation-specific criteria written by physicians, each graded as met or not met [24].

The field is moving toward conversation-specific binary criteria. That fits trainr's scenario scripts with planted cues and expected actions well.

### 3.2 Multimodal (audio and video) assessment and its controversies

**Gains from non-verbal channels are real but modest, and come mostly from audio.**

- Combining text and audio improved therapist-empathy F1 by 2–3 points (6–12 points over single modalities), reaching F1 0.68–0.72 [39].
- Language plus client facial features detected change talk best (F1 0.65) [40].
- MIT's interview study predicted interview-trait ratings at r ≥ 0.75 from prosody, language and face [38]. Its targets were human *impressions*, though, which carry raters' preferences: the model's advice included "smile more".
- HireVue's internal research said visual analysis "no longer significantly added value" once language analysis improved. Its chief data scientist told Fortune that non-verbal data added "about 0.25%" of predictive power. These are company statements, not independently verified [30,31]. HireVue also stopped analysing vocal tone in 2021 [32].
- Text alone is not enough for some constructs. OSCE coders left "builds a relationship" out of transcript coding because it is judged from vocal and visual cues [4].
- An audio-language model given prosody-aware prompts added signal for MI coding, but on only 5 sessions [18].
- Speech-and-language pipelines that rate MI competency from raw session audio have already been deployed in therapist training, across more than 5,000 recordings [17].

**Precedents that hurt credibility.**

- **BR24 / report München, February 2021:** identical answers got different Big-Five scores when the candidate wore glasses or a headscarf, sat in front of a bookshelf, or the video's brightness or saturation changed. Lower bitrate and audio edits did not change scores [33].
- **MIT Technology Review, 2021:** one tool gave a candidate who spoke only German a high English-proficiency score [34].
- **ACLU complaint, March 2025:** a Deaf Indigenous employee was rated poorly by an AI video interview and told to "practice active listening". HireVue disputes that AI scoring was used [35].
- **Retorio's pivot:** Retorio now sells coaching and says it analyses "readily apparent behavioural cues" without emotion recognition, citing AI Act Recital 18. Its claim of an independent legal opinion is **UNVERIFIED** [36].
- **EU AI Act:**
  - Art. 5(1)(f) prohibits AI that infers emotions in workplaces and education, except for medical or safety reasons.
  - Recital 18 says merely detecting "readily apparent expressions, gestures or movements" (a frown, a smile, head movements, a raised voice) is not emotion recognition, unless used to infer emotions.
  - Annex III(3)(b) lists AI that evaluates learning outcomes as high-risk [37]. Whether it applies depends on how trainr is deployed; see report 05.

**What this means for trainr.**

- Ground credibility in *what the doctor did and said*.
- Test non-verbal detectors for invariance to appearance, lighting and background.
- Handle ASR errors and accessibility explicitly.
- Never output emotion labels about the doctor.
- Report non-verbal behaviour as separate criteria rather than blending it into a single "communication" score.
- Be open that non-verbal scoring has the thinnest validation base.

### 3.3 LLM-as-a-judge: what raises agreement with humans

Section 2 holds the numbers. These points matter for trainr's design:

- **Rubric form.**
  - Analytic, one-criterion-at-a-time scoring with anchored levels is the safer default. A single holistic empathy score failed (ICC 0.146) [8], and judging several attributes in one prompt causes anchoring [65].
  - In hiring, AI ratings tracked BARS-based structured human ratings more closely than less structured ratings, and faking raised AI scores only slightly (Cohen's d 0.14, vs 0.22 for human interview ratings) [41].
  - Unclear rubric wording leads LLMs to misapply criteria [2]. Writing an explicit rubric once per question cut judge inconsistency by 11–16% [76].
- **Checklists.** Yes/no sub-items help consistently [24,54,55]. Light models can grade checklists [56], which allows cheaper extraction.
- **Reasoning.** The sources conflict:
  - against or no gain: CoT did not help on MIRS [2]; it narrows the score distribution and can hurt [67];
  - in favour: few-shot + CoT was best for summaries [20], and asking for an explanation improved correlation [53];
  - reasoning models: no better as HealthBench graders [24], better on RewardBench and bias tests [72,73], yet still biased [71].

  Decide per criterion on held-out data. Geathers et al. found that choosing a technique per item helped, but that estimate is an upper bound because selection and evaluation used the same data [2].
- **Scores from distributions.** In the AWS docs I searched, token log-probabilities are documented for Custom Model Import [94], but I found none for Claude on Bedrock (**UNVERIFIED**). Sample k times and average instead, as G-Eval did for GPT-4 [52,67].
- **Panels and abstention.** Juries of different model families help [25,58]. Use disagreement to escalate cases to a human [1,62], but validate against humans, because consensus between judges ≠ accuracy [74].
- **Pairwise vs absolute.** trainr needs absolute scores, and absolute scoring is more robust to distracting features [69,70].
- **Fine-tuned judges.** Do not start with them. Open evaluators are inconsistent under order swaps [77], and supervised coders need tens of thousands of labels [16]. Fine-tuning becomes an option once hundreds of encounters are human-rated.
- **Biases.**
  - position [59];
  - verbosity and self-enhancement [51];
  - self-preference [64];
  - leniency [60];
  - familiarity with low-perplexity, LLM-like text [52,65];
  - stated authorship (provenance) and recency [85];
  - identity [26].

  Variation across tasks is large [61]. One synthesis of 65 essay-scoring studies found agreement "highly context-dependent" [82]. Surveys collect mitigations [75].
- **Long context.** A 5–20-minute consultation is about 1–4k transcript tokens, or ≤ 15k with IDs and feature tables. That sits below the range where NoLiMa found sharp degradation [79]. Still, put instructions first and the question last [78], and send each criterion only the features it needs.

### 3.4 Feeding non-text behaviour to an LLM judge

**Evidence.**

- I found no head-to-head comparison of "features written as text" vs "raw video" for clinical communication. This may be a gap in my search.
- **Raw video is weak.** It produced α −0.47 on MIRS non-verbal items [2] and 20–30% on MimeQA [42]. Adding visual frames gave inconsistent gains, and sometimes losses, in multi-person scenes [43].
- **Audio and subtitles help** multimodal models reason about social situations [44].
- **Writing cues out as text helps a little.** Speech cues written as text added +2.5 F1 for emotion recognition (70.1 → 72.6) [46]. Facial action units described in text improved personality prediction [48]. But models trained on the features directly beat the text version for compound emotions [47].
- **LLMs reason poorly over raw time series.** They scored only slightly above chance [49], and their language component added nothing to forecasting [50]. So compute events and aggregates in code first.
- **The field mostly converts modalities to text**, which can strip out subtle cues [45]. Mitigate this with confidence values and explicit quality flags.

**Recommended representation.** Use one row per turn, with linked events and the cue table. The sketch below is an illustration, not a final format:

```
U041 DOC 03:12.4–03:19.8 "That sounds really frightening. What worries you most?"
     asr_conf=0.94 wpm=128 pause_before=1.9s overlap_with_patient=0.0s
     gaze_on_screen=82% nods=[E117] smiles=[] 
C03  PAT 03:05.1 cue="I keep thinking it's cancer" type=concern expected=[acknowledge, explore]
E117 NOD 03:13.0–03:13.6 conf=0.91 source=headpose_v2
QUALITY face_tracked=97% audio_snr=24dB
```

### 3.5 Faithful rationales and citations

**Base rates for unreliable reasoning and citations.**

- CoT explanations rationalise answers driven by biasing features, with accuracy dropping by up to 36% [83].
- Reasoning models revealed a hint they had used often < 20% of the time [84].
- Judges' justifications almost never mention injected cues that changed their verdict [85].
- Explanations from popular LLM evaluators are often unfaithful. Computing the score in code from the error analysis makes it fully faithful, at some cost in correlation [86].
- Locking the evidence before scoring and ranking improved invariance to irrelevant cues [87].
- Without guardrails, citations are often wrong:
  - in ALCE, even the best models lacked full citation support 50% of the time [88];
  - in generative search engines, 51.5% of sentences were fully supported and 74.5% of citations supported their sentence [89].

**Platform features.**

- **Claude Citations** returns the exact cited passages; Anthropic reports up to +15% recall vs custom implementations, and it is available on Bedrock [90,93].
- **Citations cannot be combined with structured outputs:** the API returns a 400 error [91].
- **Bedrock structured outputs** constrain Claude to a JSON schema, and strict tool use is also available [92].

→ For trainr it is simpler to use your own stable segment IDs with schema-constrained output, then check the quotes in code.

**Guardrails.**

1. Give every utterance, event and cue an ID, and require evidence IDs and verbatim quotes in the output.
2. Check in code that IDs exist, that quotes match the referenced text (fuzzy match), and that timestamps fall inside the allowed window.
3. Allow `not_observable` and abstain when evidence is missing.
4. Where possible, compute the score in code from verified items.
5. Run counterfactual faithfulness tests: delete a cited piece of evidence and the score should drop; insert generic, irrelevant empathy and it should not rise.
6. Filter out words that attribute emotion or intent to the doctor.

---

## 4. Recommended judge design for trainr

### 4.1 Principles

1. Score observable behaviour only.
2. Keep perception (what happened) separate from judgement (how good it was).
3. Collect evidence first and check it in code.
4. Use analytic, per-criterion BARS with yes/no indicators.
5. Calibrate to human ratings, and abstain when unsure.
6. Formative feedback first.

### 4.2 Pipeline

**Step 1: Evidence timeline (code, no LLM).**

- *Patient side:* use the AI patient's own text and timestamps. They are exact, so there is no ASR noise.
- *Doctor side:* ASR with word timings and confidence (02).
- *Inputs from the scenario script:* cue rows (`C##`) with the expected doctor actions.
- *Behaviour events* (`E###`) from the detectors (01, 02): gaze-on-screen segments, nods, smiles, posture shifts, speech rate, pauses, overlaps and interruptions, each with a confidence value.
- *Derived metrics, computed in code:* talk-time ratio, interruptions, response latency after each cue, gaze during patient speech, and jargon candidates from a lexicon, with whether each was explained.
- *Quality flags:* share of frames where the face was tracked, audio SNR, ASR confidence.
- *Why:* LLMs reason poorly over raw time series [49,50], raw-video judging failed [2,42,43], and IDs make verification possible [88,89].

**Step 2: Stage A, evidence extraction (LLM, JSON schema, T = 0).**

- *One call per criterion*, containing:
  - the criterion definition and its indicators;
  - the full transcript with cue markers inline;
  - only the event and metric tables relevant to that criterion.
- *Output for each indicator* (and, for cue-based criteria, each cue):
  - status: `present`, `partial`, `absent` or `not_observable`;
  - evidence: `[{id, quote ≤ 30 words, t}]`;
  - a short note in behavioural wording.
- *Model:* a strong model to start, such as a Claude Sonnet-class model. Test a cheaper model later [56].
- *Why:* checklists help [24,54,55], evidence before the score helps [87], full context beats chunks [1], and one attribute per call avoids anchoring [65].

**Step 3: Verification (code).**

- *Reject evidence* when:
  - an ID does not exist;
  - a quote does not match its referenced text (normalised similarity < 0.9);
  - a timestamp falls outside the indicator's window (e.g., a cue response must start within 3 doctor turns or 45 s, to be tuned with 03);
  - an event claim contradicts the detector output;
  - the text attributes emotion or intent to the doctor.
- *Retry once* with the list of failures. After that, mark the indicator `unverified`.
- *Log* the verification rate per criterion, with a target of ≥ 95%.
- *Why:* see the citation failure base rates in 3.5 [83–85,88,89].

**Step 4: Stage B, scoring. Build both scorers and choose per criterion on the calibration data.**

- **4a. Rules or a learned mapping** from verified indicator statuses to a BARS level 1–5. Write the rules with 03, or fit ordinal regression on the calibration split. The score is fully faithful, cheap and stable [86]. This is the default for non-verbal and cue-response criteria.
- **4b. LLM scorer.**
  - *Input:* the BARS anchors, the *verified* evidence only, and 2–3 short human-scored anchor examples taken from other scenarios.
  - *Output:* `{score, matched_anchor, evidence_ids, rationale ≤ 80 words}`.
  - *Sampling:* draw k = 5 samples at T ≈ 1, use the mean and keep the SD [52,67].
  - *Settings to test per criterion:* thinking on vs off, and few-shot on vs off [2,20,24,72].

**Step 5: Panel (for 4b).**

- Run the same scorer on J = 3 model families available on Bedrock, for example Claude, Amazon Nova and one open-weight model (04 to confirm availability) [58].
- Average the calibrated scores.
- *Escalate to a human, or show the score as "provisional"*, when any of these holds:
  - the judges' range is ≥ 2;
  - the sample SD is > 0.75;
  - more than 20% of indicators are `unverified` or `not_observable`;
  - a quality flag fires, e.g., the face was tracked in < 80% of frames for a non-verbal criterion.

  These are starting thresholds; tune them on the trade-off between coverage and accuracy [1,62].

**Step 6: Calibration.**

- Fit an isotonic (monotone) mapping per criterion and per judge, from the raw mean to the mean human score.
- Use prediction-powered inference for group-level (cohort) statistics [63,80].

**Step 7: Report.**

- *For each criterion:* the calibrated score with an interval, 2–4 timestamped evidence items (quote or clip), the anchor that was met, and the observable behaviour that would reach the next anchor.
- *When a criterion cannot be rated:* "not ratable" with the reason.
- *Labelling:* mark the whole report as formative.

### 4.3 Rubric and prompt structure

Rubric as data, one criterion per entry:

```yaml
id: C_EMO_CUE
construct: Responds to the patient's emotional cues (observable behaviour only)
unit: per planted cue (from scenario script) + unplanned cues detected in Stage A
indicators:            # yes / partial / no / not_observable
  - ACK: names or acknowledges the cue within 3 doctor turns
  - EXPLORE: asks an open question about the cue
  - VALIDATE: legitimises the concern
  - BLOCK (negative): premature reassurance, topic switch, or ignores the cue
anchors:               # BARS, observable wording; written with report 03
  1: most cues blocked or ignored
  3: most cues acknowledged, rarely explored
  5: nearly all cues acknowledged and explored, no blocking
do_not_reward: generic empathy phrases not linked to a specific cue
not_ratable_if: no cues reached the doctor; ASR confidence below threshold
scorer: rules   # rules | llm_panel, chosen on calibration data
```

The Stage-B system prompt has six parts:

1. **Role.** An assessor of observable communication behaviour.
2. **Rules.**
   - Use only the provided evidence and cite IDs.
   - Describe behaviour, never feelings or intentions: "smiled at 03:12", not "was happy".
   - Answer `NOT_RATABLE` when the evidence is insufficient.
   - Do not reward generic phrases or sheer length.
3. **Criterion.** One criterion with its anchors.
4. **Anchor examples.** 2–3 short examples with a score and the reason.
5. **Evidence.** The verified evidence as JSON.
6. **Output.** The output schema.

Keep instructions at the top and the task at the end [78].

### 4.4 Calibration and validation against a small human-rated set

- **Set.** About 100 encounters across scenarios, deliberately including weak and excellent performances, because LLMs compress scores at the extremes [8].
  - Each encounter is rated independently by ≥ 2 (ideally 3) trained raters with the same BARS, blind to the AI's output.
  - Raters also mark timestamps for their evidence, which gives a gold standard for evidence precision.
- **Split.** About 60 encounters for development: prompts, anchors, thresholds and isotonic maps. About 40 held out, used once per release. Anchor examples come from the development split only.
- **Size.** By Bonett's approximation [81], estimating ICC ≈ 0.7 to ±0.1 needs n ≈ 101 encounters with 2 raters or ≈ 68 with 3 raters; ICC ≈ 0.8 needs ≈ 51 with 2 raters. Formal validation design belongs to report 05.
- **Metrics per criterion.**
  - ICC(2,1) and quadratic-weighted κ against the mean human score;
  - exact and ±1 agreement;
  - Bland–Altman bias, including proportional bias [5];
  - agreement between human raters as the ceiling.
- **Acceptance rule.** AI–human agreement must be ≥ human–human agreement; otherwise the criterion stays "beta" or is human-only (the logic used in [24,25]).
- **Tests.**
  - *Evidence precision* rated by experts, with a target of ≥ 90%.
  - *Evidence ablation:* deleting a cited utterance should drop the score.
  - *Generic-empathy insertion:* adding an irrelevant empathy phrase should raise the score by ≤ 0.5.
  - *Order shuffling* should not change the score.
  - *Appearance, lighting and background variants* should not change detector outputs [33].
  - *ASR noise, accent and disability subsets* [34,35].
  - *Test–retest:* ICC ≥ 0.9.
- **Maintenance.** Pin model versions and re-validate whenever a model, prompt or detector changes. Human grading practice itself drifts over time [1].
- **Cost.** About 10 criteria × (1 extraction + 3 judges × 5 samples) ≈ 160 calls per recording. Stage-B prompts are short. To reduce cost:
  - cache the timeline prompt where supported;
  - use cheaper extractors once validated [56];
  - call the panel only when the first judge's samples are spread out [62].

  The cost figures are **UNVERIFIED** estimates; see 04.

---

## 5. Risks, caveats, open questions

- **The evidence base is thin.** Most studies are small and single-site. Few report a human–human ceiling, and their metrics (κ, ICC, F1, AC1) are not directly comparable. Results from the GPT-4 era may not carry over to 2026 models, so re-validate.
- **No published validation found for non-verbal scoring.** I found no validation of automated non-verbal scoring of clinicians against expert BARS ratings in video consultations. trainr's own validation will be first-of-its-kind.
- **Gaming (Goodhart's law).** Formulaic empathy earns higher scores [8], and judges favour familiar, LLM-like phrasing [52,65]. Use cue-specific relevance checks and counterfactual tests. Hiring evidence suggests AI scores are no more fakeable than structured human ratings [41].
- **Fairness.** Risks come from accents, ASR errors, speech disabilities [35], and skin tone, lighting or glasses affecting face detectors [33]. Subgroup analysis belongs to 05.
- **Regulation.** Emotion inference is prohibited in education and workplace settings. If scores evaluate learning outcomes, the system may be high-risk under Annex III(3)(b) [37]. Confirm with 05.
- **Conflicting evidence.** Studies disagree on CoT, few-shot examples and reasoning models [2,20,24,72,73]. Choose empirically for each criterion.
- **Platform constraints.** Citations and structured outputs are incompatible [91]. I found no documentation of log-probabilities for Claude on Bedrock (**UNVERIFIED**) [94]. Bedrock's built-in LLM-as-a-judge evaluation jobs [95] exist but have not been validated for this use.
- **Open questions.**
  - What number of samples and judges gives the best trade-off between cost and agreement?
  - Does a video-LLM that captions short clips around each cue add anything over the detectors?
  - How much weight should non-verbal criteria carry?
  - Does the rules scorer (4a) beat the LLM panel (4b) on interpersonal criteria?
  - Should calibration be per scenario or global?
  - Does practising with an AI patient change doctors' behaviour, or raters' expectations?

---

## 6. References

All accessed 2026-11-28. Dates are first publication or online dates.

1. Shakur AH, Holcomb MJ, Hein D, et al. *Large Language Models for Medical OSCE Assessment: A Novel Approach to Transcript Analysis.* arXiv:2410.12858. https://arxiv.org/abs/2410.12858. Published 2024-10-11; accessed 2026-11-28.
2. Geathers J, Hicke Y, Chan C, et al. *Benchmarking Generative AI for Scoring Medical Student Interviews in OSCEs.* arXiv:2501.13957 (v2). https://arxiv.org/abs/2501.13957. Published 2025-01-21 (v2 2025-05-15); accessed 2026-11-28.
3. Hicke Y, Geathers J, Vo Vu K, Sewell JL, et al. *MedSimAI: Simulation and Formative Feedback Generation to Enhance Deliberate Practice in Medical Education.* LAK 2026. https://doi.org/10.1145/3785022.3785092. Published 2026-04-26; accessed 2026-11-28.
4. Mutluer T, Tiryaki E, Bekhan M, et al. *Automated annotation of verbal communication skills in OSCEs using a retrieval-augmented LLM: a pilot comparison against human coders.* Front Med. https://doi.org/10.3389/fmed.2026.2017024. Published 2026-11-24; accessed 2026-11-28.
5. Gao X, Huang X, Hu R, et al. *Evaluating LLM-Based Automated Scoring in a Voice-Based Virtual Standardized Patient Platform for Medical Students.* JMIR Med Educ. https://doi.org/10.2196/95578. Published 2026; accessed 2026-11-28.
6. Takahashi H, Shikino K, Kondo T, et al. *AI- vs Human-Based Assessment of Medical Interview Transcripts in a Generative AI–Simulated Patient System.* JMIR Med Educ. https://doi.org/10.2196/81673. Published 2026-02-17; accessed 2026-11-28.
7. Holderried F, Stegemann-Philipps C, Herrmann-Werner A, et al. *A Language Model–Powered Simulated Patient With Automated Feedback for History Taking.* JMIR Med Educ 10:e59213. https://doi.org/10.2196/59213. Published 2024-08-16; accessed 2026-11-28.
8. Drouot C, Percivalle A. *Assessment of Clinical Empathy by an LLM-as-a-Judge: Bias Patterns in ATENA and a Replicable Audit Protocol.* Educ Sci 16(9):1505. https://doi.org/10.3390/educsci16091505. Published 2026-09-14; accessed 2026-11-28.
9. Iqbal N, Murugan M, Subramanyam S, et al. *AI-Augmented Standardized Patient Models for AETCOM Competency Evaluation: A Pilot Study.* Cureus. https://doi.org/10.7759/cureus.112683. Published 2026-07-14; accessed 2026-11-28.
10. Brace M, Furman G, Diewald L, et al. *How does AI-generated assessment compare to expert assessment in simulation-based experiences.* Adv Simul. https://doi.org/10.1186/s41077-026-00464-5. Published 2026-10-07; accessed 2026-11-28.
11. SimConverse. *Medical Schools* (product page, rubric logic). https://www.simconverse.com/industries/medical-schools. Undated; accessed 2026-11-28.
12. Zhang WS, Daniels BB, Mita C, et al. *AI for Clinical Competency Assessment: Scoping Review.* JMIR Med Educ. https://doi.org/10.2196/92826. Published 2026-08-14; accessed 2026-11-28.
13. Haut KG, Hasan M, Carroll T, Epstein RM, Sen T, Hoque E. *Effects of a Generative AI Virtual Patient on Serious Illness Communication Skills: RCT.* JMIR Med Educ. https://doi.org/10.2196/93034. Published 2026-10-20; accessed 2026-11-28.
14. Cardozo F, Brown EC, Mejía-Trujillo J, et al. *Automating MI Coding in Adolescent Substance Use Prevention: Human-AI Agreement Study.* JMIR AI. https://doi.org/10.2196/95964. Published 2026-08-25; accessed 2026-11-28.
15. Chen AH, Jin S, Wang C, et al. *Modeling Therapist-Client Dynamics Using LLM-Based Assessments (1573 sessions).* JMIR Ment Health. https://doi.org/10.2196/95389. Published 2026-11-05; accessed 2026-11-28.
16. Pellemans M, Salmi S, Mérelle S, et al. *Automated Behavioral Coding to Enhance the Effectiveness of MI in a Chat-Based Suicide Prevention Helpline.* J Med Internet Res. https://doi.org/10.2196/53562. Published 2024-08-01; accessed 2026-11-28.
17. Flemotomos N, Martínez VR, Chen Z, et al. *Automated evaluation of psychotherapy skills using speech and language technologies.* Behav Res Methods. https://doi.org/10.3758/s13428-021-01623-4. Published 2021-08-03; accessed 2026-11-28.
18. Han G, Murphy JG, Ladd BO, Huang X, Borsari B. *Leveraging Multimodal Self-Consistency Reasoning in Coding MI for Alcohol Use Reduction.* arXiv:2605.12987. https://arxiv.org/abs/2605.12987. Published 2026-05-13; accessed 2026-11-28.
19. Tu T, Schaekermann M, Palepu A, et al. *Towards conversational diagnostic artificial intelligence.* Nature. https://doi.org/10.1038/s41586-025-08866-7 (preprint https://arxiv.org/abs/2401.05654). Published 2025-04-09; accessed 2026-11-28.
20. Stadler P, Bucichowski P, Holzhausen Y, et al. *Test-Retest Reliability of LLMs and Their Concordance With Human Experts in Rubric-Based Scoring of Clinical Summary Statements.* JMIR Med Educ. https://doi.org/10.2196/94666. Published 2026-10-21; accessed 2026-11-28.
21. Nogales A, Denizon S, Mateos Rodriguez A, et al. *Benefits of Chain-of-Thought Prompting for Clinical Record Rubric Evaluation.* JMIR Med Educ. https://doi.org/10.2196/88652. Published 2026-07-23; accessed 2026-11-28.
22. Wang G, Liu H, Niu S, et al. *DeepSeek-R1 Vs Human Evaluators for Scoring Residents' Doctor-Patient Communication Analyses.* Adv Med Educ Pract. https://doi.org/10.2147/AMEP.S652943. Published 2026-11-06; accessed 2026-11-28.
23. Zhang W, Liu Y, Zhu Y, et al. *Association of Preexamination AI Virtual-Patient Trainer Scores With a History-Taking OSCE.* JMIR Med Educ. https://doi.org/10.2196/109752. Published 2026-11-03; accessed 2026-11-28.
24. Arora RK, Wei J, Hicks RS, et al. *HealthBench: Evaluating LLMs Towards Improved Human Health.* arXiv:2505.08775. https://arxiv.org/abs/2505.08775. Published 2025-05-13; accessed 2026-11-28.
25. Bedi S, Cui H, Fuentes M, et al. *MedHELM: Holistic Evaluation of LLMs for Medical Tasks.* arXiv:2505.23802. https://arxiv.org/abs/2505.23802. Published 2025-05-26; accessed 2026-11-28.
26. Pakull TMG, Warmer S, Arzideh K, et al. *Cross-paradigm audit of LLM judges for clinical text evaluation.* npj Digit Med. https://doi.org/10.1038/s41746-026-03443-2. Published 2026-11-04; accessed 2026-11-28.
27. Zhang H, Qu L, Zheng J, et al. *What Platform Scores Miss: Multidimensional Evaluation of AI Teaching Agents in Medical Education.* JMIR Med Educ. https://doi.org/10.2196/96819. Published 2026-09-03; accessed 2026-11-28.
28. Weisman D, Sugarman A, Huang YM, Gelberg L, Ganz PA. *Development of a GPT-4–Powered Virtual Simulated Patient… Abnormal Mammogram Results.* JMIR Form Res 9:e65670. https://doi.org/10.2196/65670. Published 2025-04-17; accessed 2026-11-28.
29. Thesen T, O'Brien WN, Stone S, Pinto-Powell RC. *Generative AI as the First Patient: Practice, Feedback, and Confidence.* Med Sci Educ. https://doi.org/10.1007/s40670-025-02473-x. Published 2025-08-12; accessed 2026-11-28.
30. Zuloaga L (HireVue). *Industry leadership: New audit results and decision on visual analysis.* https://www.hirevue.com/blog/hiring/industry-leadership-new-audit-results-and-decision-on-visual-analysis. Published 2021-01-12; accessed 2026-11-28.
31. Kahn J. *HireVue drops facial monitoring amid A.I. algorithm audit.* Fortune. https://fortune.com/2021/01/19/hirevue-drops-facial-monitoring-amid-a-i-algorithm-audit/. Published 2021-01-19; accessed 2026-11-28.
32. Essex D. *Why algorithmic auditing can't fully cope with AI bias in hiring.* TechTarget. https://www.techtarget.com/enterprise-software/feature/Why-algorithmic-auditing-cant-fully-cope-with-AI-bias-in-hiring. Published 2021-08-26; accessed 2026-11-28.
33. Harlan E, Schnuck O (BR24 / report München). *Objective or Biased: On the questionable use of AI for job applications.* https://interaktiv.br.de/ki-bewerbung/en/. Published 2021-02-16; accessed 2026-11-28.
34. Wall S, Schellmann H. *We tested AI interview tools. Here's what we found.* MIT Technology Review. https://www.technologyreview.com/2021/07/07/1027916/we-tested-ai-interview-tools. Published 2021-07-07; accessed 2026-11-28.
35. ACLU of Colorado. *Complaint of Discrimination (D.K. v. Intuit and HireVue).* https://assets.aclu.org/live/uploads/2025/03/Redacted-HireVue_Intuit-Complaint-of-Discrimination_Redacted.pdf. Published 2025-03-19; accessed 2026-11-28.
36. Retorio. *AI Act* (company page). https://www.retorio.com/en/ai-act. Undated; accessed 2026-11-28.
37. European Union. *Regulation (EU) 2024/1689 (AI Act): Art. 5(1)(f), Recital 18, Annex III.* https://artificialintelligenceact.eu/article/5/ ; https://artificialintelligenceact.eu/recital/18/ ; https://artificialintelligenceact.eu/annex/3/. Published 2024-07-12; accessed 2026-11-28.
38. Naim I, Tanveer MI, Gildea D, Hoque ME. *Automated Analysis and Prediction of Job Interview Performance.* arXiv:1504.03425. https://arxiv.org/abs/1504.03425. Published 2015-04-14; accessed 2026-11-28.
39. Tran T, Yin Y, Tavabi L, et al. *Multimodal Analysis and Assessment of Therapist Empathy in Motivational Interviews.* ICMI 2023. https://doi.org/10.1145/3577190.3614105. Published 2023-10-09; accessed 2026-11-28.
40. Nakano Y, Hirose E, Sakato T, Okada S, Martin J-C. *Detecting Change Talk in MI using Verbal and Facial Information.* ICMI 2022. https://doi.org/10.1145/3536221.3556607. Published 2022-11-07; accessed 2026-11-28.
41. Hickman L, Liff J, Willis CMG, Kim EH. *Can Interviewees Fake Out AI?* Int J Sel Assess. https://doi.org/10.1111/ijsa.70014. Published 2025-05; accessed 2026-11-28.
42. Li H, Tjandrasuwita M, Fung YR, Solar-Lezama A, Liang PP. *MimeQA: Towards Socially-Intelligent Nonverbal Foundation Models.* arXiv:2502.16671 (NeurIPS 2025 D&B). https://arxiv.org/abs/2502.16671. Published 2025-02-23; accessed 2026-11-28.
43. Ouyang L, Huang Y, Zhang M, et al. *Multi-speaker Attention Alignment for Multimodal Social Interaction.* arXiv:2511.17952. https://arxiv.org/abs/2511.17952. Published 2025-11-22; accessed 2026-11-28.
44. Kong F, Zu W, Chen X, et al. *SIV-Bench: A Video Benchmark for Social Interaction Understanding and Reasoning.* arXiv:2506.05425. https://arxiv.org/abs/2506.05425. Published 2025-06-05; accessed 2026-11-28.
45. Liu Z, Rabbani P, Duddu V, et al. *The Social Gaze of LLMs: A Literature Review of Multimodal Approaches to Human Behavior Understanding.* arXiv:2510.23947. https://arxiv.org/abs/2510.23947. Published 2025-10-28; accessed 2026-11-28.
46. Wu Z, Gong Z, Ai L, et al. *Beyond Silent Letters: Amplifying LLMs in Emotion Recognition with Vocal Nuances (SpeechCueLLM).* arXiv:2407.21315. https://arxiv.org/abs/2407.21315. Published 2024-07-31; accessed 2026-11-28.
47. Richet N, Belharbi S, Aslam H, et al. *Textualized and Feature-based Models for Compound Multimodal Emotion Recognition in the Wild.* arXiv:2407.12927. https://arxiv.org/abs/2407.12927. Published 2024-07-17; accessed 2026-11-28.
48. Zhang T, Shan W, Zong Y, Qi T, Zheng W. *LLM-based Multimodal Personality Recognition via Facial Action Unit-Text Semantic Fusion.* arXiv:2606.29900. https://arxiv.org/abs/2606.29900. Published 2026-06-29; accessed 2026-11-28.
49. Merrill MA, Tan M, Gupta V, Hartvigsen T, Althoff T. *Language Models Still Struggle to Zero-shot Reason about Time Series.* arXiv:2404.11757. https://arxiv.org/abs/2404.11757. Published 2024-04-17; accessed 2026-11-28.
50. Tan M, Merrill MA, Gupta V, Althoff T, Hartvigsen T. *Are Language Models Actually Useful for Time Series Forecasting?* arXiv:2406.16964. https://arxiv.org/abs/2406.16964. Published 2024-06-22; accessed 2026-11-28.
51. Zheng L, Chiang W-L, Sheng Y, et al. *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.* arXiv:2306.05685. https://arxiv.org/abs/2306.05685. Published 2023-06-09; accessed 2026-11-28.
52. Liu Y, Iter D, Xu Y, et al. *G-Eval: NLG Evaluation using GPT-4 with Better Human Alignment.* arXiv:2303.16634. https://arxiv.org/abs/2303.16634. Published 2023-03-29; accessed 2026-11-28.
53. Chiang C-H, Lee H-y. *A Closer Look into Automatic Evaluation Using Large Language Models.* arXiv:2310.05657. https://arxiv.org/abs/2310.05657. Published 2023-10-09; accessed 2026-11-28.
54. Lee Y, Kim J, Kim J, et al. *CheckEval: A reliable LLM-as-a-Judge framework using checklists.* EMNLP 2025 / arXiv:2403.18771. https://arxiv.org/abs/2403.18771. Published 2024-03-27; accessed 2026-11-28.
55. Cook J, Rocktäschel T, Foerster J, et al. *TICKing All the Boxes: Generated Checklists Improve LLM Evaluation and Generation.* arXiv:2410.03608. https://arxiv.org/abs/2410.03608. Published 2024-10-04; accessed 2026-11-28.
56. Wei T, Wen W, Qiao R, et al. *RocketEval: Efficient Automated LLM Evaluation via Grading Checklist.* ICLR 2025 / arXiv:2503.05142. https://arxiv.org/abs/2503.05142. Published 2025-03-07; accessed 2026-11-28.
57. Kim S, Suk J, Longpre S, et al. *Prometheus 2: An Open Source Language Model Specialized in Evaluating Other Language Models.* arXiv:2405.01535. https://arxiv.org/abs/2405.01535. Published 2024-05-02; accessed 2026-11-28.
58. Verga P, Hofstätter S, Althammer S, et al. *Replacing Judges with Juries: Evaluating LLM Generations with a Panel of Diverse Models (PoLL).* arXiv:2404.18796. https://arxiv.org/abs/2404.18796. Published 2024-04-29; accessed 2026-11-28.
59. Wang P, Li L, Chen L, et al. *Large Language Models are not Fair Evaluators.* arXiv:2305.17926. https://arxiv.org/abs/2305.17926. Published 2023-05-29; accessed 2026-11-28.
60. Thakur AS, Choudhary K, Ramayapally VS, Vaidyanathan S, Hupkes D. *Judging the Judges: Evaluating Alignment and Vulnerabilities in LLMs-as-Judges.* arXiv:2406.12624. https://arxiv.org/abs/2406.12624. Published 2024-06-18; accessed 2026-11-28.
61. Bavaresco A, Bernardi R, Bertolazzi L, et al. *LLMs instead of Human Judges? A Large Scale Empirical Study across 20 NLP Evaluation Tasks.* arXiv:2406.18403. https://arxiv.org/abs/2406.18403. Published 2024-06-26; accessed 2026-11-28.
62. Jung J, Brahman F, Choi Y. *Trust or Escalate: LLM Judges with Provable Guarantees for Human Agreement.* arXiv:2407.18370. https://arxiv.org/abs/2407.18370. Published 2024-07-25; accessed 2026-11-28.
63. Hashemi H, Eisner J, Rosset C, et al. *LLM-Rubric: A Multidimensional, Calibrated Approach to Automated Evaluation.* arXiv:2501.00274 (updated version of a 2024-06-17 paper). https://arxiv.org/abs/2501.00274. Published 2024-12-31 (arXiv); accessed 2026-11-28.
64. Panickssery A, Bowman SR, Feng S. *LLM Evaluators Recognize and Favor Their Own Generations.* arXiv:2404.13076. https://arxiv.org/abs/2404.13076. Published 2024-04-15; accessed 2026-11-28.
65. Stureborg R, Alikaniotis D, Suhara Y. *Large Language Models are Inconsistent and Biased Evaluators.* arXiv:2405.01724. https://arxiv.org/abs/2405.01724. Published 2024-05-02; accessed 2026-11-28.
66. Lee G-G, Latif E, Wu X, Liu N, Zhai X. *Applying LLMs and Chain-of-Thought for Automatic Scoring.* Comput Educ AI. https://doi.org/10.1016/j.caeai.2024.100213. Published 2024-02-27; accessed 2026-11-28.
67. Wang V, Zhang MJQ, Choi E. *Improving LLM-as-a-Judge Inference with the Judgment Distribution.* arXiv:2503.03064. https://arxiv.org/abs/2503.03064. Published 2025-03-04; accessed 2026-11-28.
68. Wang Y, Song Y, Zhu T, et al. *TrustJudge: Inconsistencies of LLM-as-a-Judge and How to Alleviate Them.* arXiv:2509.21117. https://arxiv.org/abs/2509.21117. Published 2025-09-25; accessed 2026-11-28.
69. Tripathi T, Wadhwa M, Durrett G, et al. *Pairwise or Pointwise? Evaluating Feedback Protocols for Bias in LLM-Based Evaluation.* COLM 2025 / arXiv:2504.14716. https://arxiv.org/abs/2504.14716. Published 2025-04-20; accessed 2026-11-28.
70. Yagubyan A. *The Coin Flip Judge? Reliability and Bias in LLM-as-a-Judge Evaluation.* arXiv:2606.13685. https://arxiv.org/abs/2606.13685. Published 2026-04-23; accessed 2026-11-28.
71. Wang Q, Lou Z, Tang Z, et al. *Assessing Judging Bias in Large Reasoning Models: An Empirical Study.* arXiv:2504.09946. https://arxiv.org/abs/2504.09946. Published 2025-04-14; accessed 2026-11-28.
72. Jayarao P, Gupta H, Varshney N, et al. *Explicit Reasoning Makes Better Judges.* arXiv:2509.13332. https://arxiv.org/abs/2509.13332. Published 2025-09-09; accessed 2026-11-28.
73. Huang H, Wu X, Yang M, et al. *Reasoning Model Is Superior LLM-Judge, Yet Suffers from Biases.* arXiv:2601.03630. https://arxiv.org/abs/2601.03630. Published 2026-01-07; accessed 2026-11-28.
74. Han S, Kim M. *Agreement Without Alignment: Label-Free Rubric Clarification Increases LLM-Judge Consensus but Not Agreement with Humans.* arXiv:2610.13303. https://arxiv.org/abs/2610.13303. Published 2026-10-09; accessed 2026-11-28.
75. Gu J, Jiang X, Shi Z, et al. *A Survey on LLM-as-a-Judge* (v6). arXiv:2411.15594. https://arxiv.org/abs/2411.15594. Published 2024-11-23 (v6 2025-10-19); accessed 2026-11-28.
76. Feng Y, Wang S, Cheng Z, Wan Y, Chen D. *Are We on the Right Way to Assessing LLM-as-a-Judge? (Sage).* arXiv:2512.16041. https://arxiv.org/abs/2512.16041. Published 2025-12-17; accessed 2026-11-28.
77. Tan S, Zhuang S, Montgomery K, et al. *JudgeBench: A Benchmark for Evaluating LLM-based Judges.* arXiv:2410.12784. https://arxiv.org/abs/2410.12784. Published 2024-10-16; accessed 2026-11-28.
78. Liu NF, Lin K, Hewitt J, et al. *Lost in the Middle: How Language Models Use Long Contexts.* arXiv:2307.03172. https://arxiv.org/abs/2307.03172. Published 2023-07-06; accessed 2026-11-28.
79. Modarressi A, Deilamsalehy H, Dernoncourt F, et al. *NoLiMa: Long-Context Evaluation Beyond Literal Matching.* arXiv:2502.05167. https://arxiv.org/abs/2502.05167. Published 2025-02-07; accessed 2026-11-28.
80. Boyeau P, Angelopoulos AN, Yosef N, Malik J, Jordan MI. *AutoEval Done Right: Using Synthetic Data for Model Evaluation.* arXiv:2403.07008. https://arxiv.org/abs/2403.07008. Published 2024-03-09; accessed 2026-11-28.
81. Bonett DG. *Sample size requirements for estimating intraclass correlations with desired precision.* Stat Med 21:1331–1335. https://doi.org/10.1002/sim.1108. Published 2002-04; accessed 2026-11-28.
82. Li H, et al. *Agreement Between LLMs and Human Raters in Essay Scoring: A Research Synthesis.* arXiv:2512.14561. https://arxiv.org/abs/2512.14561. Published 2025-12-16; accessed 2026-11-28.
83. Turpin M, Michael J, Perez E, Bowman SR. *Language Models Don't Always Say What They Think: Unfaithful Explanations in Chain-of-Thought Prompting.* arXiv:2305.04388. https://arxiv.org/abs/2305.04388. Published 2023-05-07; accessed 2026-11-28.
84. Chen Y, Benton J, Radhakrishnan A, et al. *Reasoning Models Don't Always Say What They Think.* arXiv:2505.05410. https://arxiv.org/abs/2505.05410. Published 2025-05-08; accessed 2026-11-28.
85. Marioriyad A, Rohban MH, Soleymani Baghshah M. *The Silent Judge: Unacknowledged Shortcut Bias in LLM-as-a-Judge.* arXiv:2509.26072. https://arxiv.org/abs/2509.26072. Published 2025-09-30; accessed 2026-11-28.
86. Terentowicz A, Lango M, Dušek O. *How (Un)faithful are Explainable LLM-based NLG Metrics?* INLG 2025. https://aclanthology.org/2025.inlg-main.37.pdf. Published 2025-10; accessed 2026-11-28.
87. Tapwal R, Kumar A, Maple C. *Faithful or Fabricated? A Causal Framework for Rationalization Bias in LLM Judges.* arXiv:2605.23970. https://arxiv.org/abs/2605.23970. Published 2026-05-13; accessed 2026-11-28.
88. Gao T, Yen H, Yu J, Chen D. *Enabling Large Language Models to Generate Text with Citations (ALCE).* arXiv:2305.14627. https://arxiv.org/abs/2305.14627. Published 2023-05-24; accessed 2026-11-28.
89. Liu NF, Zhang T, Liang P. *Evaluating Verifiability in Generative Search Engines.* arXiv:2304.09848. https://arxiv.org/abs/2304.09848. Published 2023-04-19; accessed 2026-11-28.
90. Anthropic. *Citations on the Anthropic API* (Bedrock availability update 2025-06-30). https://www.anthropic.com/news/introducing-citations-api. Published 2025; accessed 2026-11-28.
91. Anthropic. *Citations* (Claude developer docs; "Citations and structured outputs are incompatible"). https://platform.claude.com/docs/en/build-with-claude/citations. Undated; accessed 2026-11-28.
92. AWS. *Structured outputs for Anthropic Claude models* (Amazon Bedrock User Guide). https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-structured-outputs.html. Undated; accessed 2026-11-28.
93. AWS. *CitationsConfig* (Amazon Bedrock API Reference). https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_CitationsConfig.html. Undated; accessed 2026-11-28.
94. AWS. *Custom Model Import advanced features: log probabilities* (Amazon Bedrock User Guide). https://docs.aws.amazon.com/bedrock/latest/userguide/custom-model-import-advanced-features.html. Undated; accessed 2026-11-28.
95. AWS. *Create a prompt for a custom metric* (Bedrock model evaluation, LLM-as-a-judge). https://docs.aws.amazon.com/bedrock/latest/userguide/model-evaluation-custom-metrics-prompt-formats.html. Undated; accessed 2026-11-28.
