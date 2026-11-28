# 08: Fact-check of load-bearing claims in reports 01–07

Checked: 2026-11-28

**Method.** For each claim I found the passage in the report, opened the source it cites, and replaced it with a better primary source where needed. Access notes:
- EUR-Lex, JMIR and MDPI block automated access. For EU legal text I used the AI Act Explorer, which reproduces the Official Journal text, plus the European Parliament's Legislative Observatory and Commission pages. For journal abstracts I used Europe PMC and Crossref (publisher-deposited).
- AWS facts come from live AWS docs, the AWS Price List API and read-only CLI calls (`get-foundation-model`, `get-account-data-retention`). I invoked no models.
- Quotes are verbatim; "…" marks omissions.

## Summary

| ID | Verdict | Corrected statement (if needed) | Primary source |
|---|---|---|---|
| C1 | CONFIRMED | — | Reg. (EU) 2024/1689 Art. 5(1)(f), Art. 113(a) |
| C2 | CONFIRMED | — | AI Act Recital 18 |
| C3 | PARTLY CONFIRMED | The binding text is C(2025) 5052 final of 29 Jul 2025 (content first released 4 Feb 2025). ¶249: noticing a smile, or counting smiles, is not emotion recognition; inferring that someone is "unhappy, sad or angry" is. ¶248: calling an emotion an "attitude" does not escape the ban. The word "inattentive" does not appear anywhere: ¶255 bans inferring students' "interest and attention", and ¶240 lists monitoring learners' "attention or engagement" as a use of emotion recognition. | Commission Guidelines C(2025) 5052, ¶¶240, 248–249, 254–255 |
| C4 | PARTLY CONFIRMED | Reg. (EU) 2026/1744 was adopted 8 Jul 2026, published in the OJ 24 Jul 2026 and in force 27 Jul 2026. **Art. 5(1)(f) is unchanged, but Art. 5 itself was amended:** new points (1)(ba)/(bb) and paragraphs (1a)/(1b) apply from 2 Dec 2026. Chapter III Sections 1–3 (except Art. 6(5)) now apply from 2 Dec 2027 for Annex III systems and 2 Aug 2028 for Annex I systems. Annex III wording is unchanged. | Reg. 2026/1744; Art. 113 as amended; EP Legislative Observatory |
| C5 | CONFIRMED | Source: the "Draft Commission guidelines on the classification of high-risk AI systems", Annex III part, published 19 May 2026. The consultation closed 23 Jul 2026, and the text was **still a draft on 25 Nov 2026**. The carve-out is in ¶¶222–225; ¶278 is the worker equivalent. | Commission draft guidelines (doc 128561) |
| C6 | CONFIRMED | Geathers et al. 2025: Gemini 1.5 Pro scored 2 MIRS items ("Pacing of Interview", "Non-Verbal Facilitation Skills") directly from 10 student–standardised-patient OSCE videos; Krippendorff's α was −0.47 against expert consensus. | arXiv:2501.13957v2 §4.3 |
| C7 | CONFIRMED | κ 0.88 / 0.86 / 0.83: Shakur 2024. κ 0.832: Holderried 2024. ICC 0.29: Gao 2026. ICC 0.146: Drouot & Percivalle 2026. Exact 0.27–0.44 and ±1 0.67–0.87: Geathers 2025. | Five papers, see C7 |
| C8 | CONFIRMED | Shakur et al. 2024, retrieval + GPT-4 | arXiv:2410.12858 §3.2.2, Table 7 |
| C9 | CONFIRMED | Shakur et al. 2024. Note: three models agreeing already gave κ 0.95, on 89% of cases. | arXiv:2410.12858 Table 8 |
| C10 | CONFIRMED | — | Repository LICENSE files; Py-Feat LICENSES (reviewed 8 Oct 2026); MediaPipe model cards |
| C11 | CONFIRMED | — | Rekognition API reference, GetFaceDetection |
| C12 | PARTLY CONFIRMED | MEGC2025 winner: spotting F1 0.086 (SAMM) and 0.099 (CAS(ME)³), overall spot-then-recognise score (STRS) 0.09. The best spotting F1 in the top 3 was 0.118 (ustc-iat, SAMM). So spotting F1 is ≤ 0.12, not "≈ 0.09". | arXiv:2506.15298v2 Table 2 |
| C13 | PARTLY CONFIRMED | ABAW-10's best average AU F1 of 0.51 is correct. **AU12 F1 0.875 is not an ABAW-10 figure:** it is LibreFace 2.0 on BP4D (lab data, 3-fold cross-validation). ABAW-10 publishes no per-AU scores. | arXiv:2605.27451 Table 5; LibreFace 2.0 Table IV |
| C14 | CONFIRMED | The 4.5° above / 5.5° below threshold comes from 1969–1972 studies cited by Gao et al., not from their own data. Their peak was 1.76° below the lens. | Gao et al. J Vis 2025; Helou 2022; Chiasm 2026; Kaduk 2023 |
| C15 | CONFIRMED | 14 Jun 2026 was the last day of use; Hume's SDK release notes date the sunset 15 Jun 2026. | Hume docs; hume-python-sdk v0.14.0 |
| C16 | CONFIRMED | — | openSMILE, CrisperWhisper, Parselmouth and silero-vad licences |
| C17 | CONFIRMED | Both figures are self-reported by the vendors. The Qwen timing errors are measured against MFA (Montreal Forced Aligner) pseudo-labels. | Qwen3-ASR TR Table 9; Nemotron 3.5 Transcribe model card |
| C18 | CONFIRMED | **Tier:** standard batch is one flat rate for all volumes, $0.0001/s = $0.006/min. Call Analytics batch is $0.03/min for the first 250K min a month, then cheaper. Two-channel audio is required for Call Analytics as a whole, not only for its talk-time metrics. | AWS Price List API (us-east-1); Transcribe DG |
| C19 | CONFIRMED | These are Global cross-Region, Standard-tier prices; Geo and In-Region cost +10%. **Haiku 5.5 prompts over 100K tokens are billed at $0.50/$2.50.** | AWS Price List API; Bedrock model cards |
| C20 | PARTLY CONFIRMED | **Nova 2 Lite samples 1 fps only for videos ≤16 min.** Longer videos are capped at 960 frames per the text (≈0.8 fps at 20 min), although the same page's token table says 1 fps. Audio is ignored ✓. Pegasus 1.5: audio + visual ✓, $0.00049 per video-second ✓, plus $7.50 per 1M output tokens. Nova Premier: the live API confirms end of life. The 14 Sep 2026 date is gone from current AWS pages; it was on the withdrawn model card. | Nova 2 UG; TwelveLabs docs; Price List API; live Bedrock API |
| C21 | PARTLY CONFIRMED | There are five modes, not two: `inherit`, `none`, `default`, `aws_review`, and `provider_data_share` (legacy). They are set **per Region** at account or project level. `aws_review` is required by Claude Fable 5, 5.1 and 5.2. OpenAI models other than gpt-oss keep flagged traffic for ≤30 days unless ZDR (zero data retention) is approved. `none` blocks any model that requires retention. This account is set to `aws_review` (since 2026-11-11). | Bedrock UG "Data retention", "Abuse detection"; CLI |
| C22 | PARTLY CONFIRMED | 0.38, 0.80 with 3 raters, and 0.05–0.57 are all correct. **The 2026 ICC 0.77 (video consultation) vs 0.74 (face-to-face) study is the Danish Four Habits Coding Scheme (4HCS) itself, not Calgary-Cambridge scored with Four Habits anchors.** Its item-level ICCs range 0.30–0.81. | Takahashi 2026; Burt 2014; Simmenroth-Nayda 2014; Brinck 2026 |
| C23 | PARTLY CONFIRMED | No rationale ✓; output free ✓; $0.10 per 1M uncached input ✓ (plus regional and long-context multipliers; cache writes are charged). **OpenAI does not document determinism:** independent reruns on the same day were identical, but results drifted over two weeks. **The live Artificial Analysis page ranks it 25th of 27** (score 60; median 66). | OpenAI Decisions guide; Artificial Analysis; Kannaiah 2026; Orden 2026 |

**Totals:** 15 CONFIRMED, 8 PARTLY CONFIRMED, 0 NOT FOUND, 0 CONTRADICTED.

---

## Per-claim evidence

### C1 [05]: Art. 5(1)(f) emotion-inference ban (CONFIRMED)
- **Quote:** "…to infer emotions of a natural person in the areas of workplace and education institutions, except where the use of the AI system is intended … for medical or safety reasons" / Art. 113(a): "Chapters I and II shall apply from 2 February 2025"
- **Source:** Regulation (EU) 2024/1689, Art. 5(1)(f) and Art. 113(a). https://eur-lex.europa.eu/eli/reg/2024/1689/oj. Text read at https://artificialintelligenceact.eu/article/5/ and https://artificialintelligenceact.eu/article/113/.
- **Notes:** The Omnibus-amended Art. 113(a) keeps 2 Feb 2025 for Chapters I–II. Only the new points (ba) and (bb) apply later.

### C2 [05]: Recital 18 carve-out (CONFIRMED)
- **Quote:** "…mere detection of readily apparent expressions, gestures or movements, unless they are used for identifying or inferring emotions … such as a frown or a smile … movement of hands, arms or head … a raised voice or whispering."
- **Source:** AI Act Recital 18. https://artificialintelligenceact.eu/recital/18/ (OJ text).
- **Notes:** Guidelines ¶249 explicitly extends this carve-out to Art. 5(1)(f).

### C3 [05]: Commission guidelines wording (PARTLY CONFIRMED)
- **Quote:** ¶248 "The prohibition should not be circumvented by referring to attitudes" · ¶249 "The observation that a person is smiling is not emotion recognition" · ¶249 "infers that an employee is unhappy … is 'emotion recognition'" · ¶255 "infer the interest and attention of students is prohibited"
- **Source:** Commission Guidelines on prohibited AI practices, C(2025) 5052 final (Brussels, 29.7.2025): ¶¶248–249 on p. 79, ¶255 on p. 82. https://ai-act-service-desk.ec.europa.eu/sites/default/files/2025-08/guidelines_on_prohibited_artificial_intelligence_practices_established_by_regulation_eu_20241689_ai_act_english_ied3r5nwo50xggpcfmwckm3nuc_112367-1.PDF
- **Notes:**
  - The ¶248 example is a system finding that a person shows "an angry attitude".
  - ¶249 also says that a broadcaster counting how often presenters smile is not emotion recognition.
  - "Inattentive" does not occur in the text. The ban on inferring attention comes from ¶255, and ¶240 lists monitoring learners' attention or engagement as an emotion-recognition use.
  - ¶254 (workplace): training use is allowed only if results are not shared with HR and cannot affect assessment.
  - ¶255 (education): role-play training is allowed only if results cannot affect evaluation or certification.
  - The Commission library page shows the guidelines were published on 4 Feb 2025 and last updated on 31 Jul 2025. I verified the paragraph numbers in the July text only.

### C4 [05]: AI Omnibus (PARTLY CONFIRMED)
- **Quote:** Art. 113 as amended: "with the exception of Article 5(1) … points (ba) and (bb) … which shall apply from 2 December 2026 … 2 December 2027 as regards AI systems classified as high-risk pursuant to Article 6(2) and Annex III"
- **Sources:**
  - EUR-Lex record: https://eur-lex.europa.eu/eli/reg/2026/1744/oj ("of 8 July 2026", OJ L 2026/1744 of 24.7.2026).
  - EP Legislative Observatory summary: https://oeil.europarl.europa.eu/oeil/en/document-summary?id=1910754.
  - Commission news item, 27 Jul 2026: https://digital-strategy.ec.europa.eu/en/news/ai-omnibus-enters-force.
  - Art. 113 as amended: https://artificialintelligenceact.eu/article/113/.
- **Notes:**
  - Procedure: EP position 16 Jun 2026; Council 29 Jun 2026.
  - Moved dates:
    - Annex III systems: 2 Aug 2026 → 2 Dec 2027.
    - Annex I / Art. 6(1) systems: 2 Aug 2027 → 2 Aug 2028.
    - Art. 6(5) is excepted from the deferral.
  - The new prohibitions (non-consensual intimate imagery, child sexual abuse material) apply from 2 Dec 2026.
  - The AI Act Explorer marks no amendment in Annex III or in Art. 5(1)(f).
  - Art. 4 (AI literacy) was reworded.
  - Report 05's own wording ("left Art. 3(39), Art. 5(1)(f) and Annex III untouched") is accurate. Only the shorthand "Art. 5 unchanged" is wrong.

### C5 [05]: Draft carve-out for formative feedback (CONFIRMED, draft status)
- **Quote:** ¶224 "By contrast, AI systems that provide feedback and learning support as part of the ongoing educational process should not be classified as high-risk." Example: "feedback intended to be used by learners or students only."
- **Source:** "Draft Commission guidelines on the classification of high-risk AI systems under Article 6 of Regulation (EU) 2024/1689 (AI Act) for stakeholder consultation", Annex III part: ¶¶222–224 on p. 53, ¶225 on p. 54, learner-only example on p. 55, ¶278 on p. 75. https://digital-strategy.ec.europa.eu/en/library/draft-commission-guidelines-classification-high-risk-ai-systems (PDF: https://ec.europa.eu/newsroom/dae/redirection/document/128561). Status page, updated 25 Nov 2026: https://digital-strategy.ec.europa.eu/en/policies/guidelines-ai-high-risk-systems.
- **Notes:**
  - Status: published 19 May 2026; the targeted consultation ran to 23 Jul 2026. The status page says feedback will go into a final version before adoption, so it is still a draft, and non-binding even once final.
  - Limits on the carve-out:
    - ¶223: grading outputs that count toward final or intermediate grades are high-risk.
    - ¶215: point-3 systems should always be high-risk even if the Art. 6(3) filter applies.
    - ¶214: tools aimed mainly at training staff fall under point 4 (employment).
  - Workers: ¶278 exempts systems that flag issues only to the worker, and an example exempts voluntary training modules whose feedback goes only to the employee.

### C6 [06]: Gemini scoring non-verbal items from video (CONFIRMED)
- **Quote:** "We used a multimodal model, Gemini 1.5 Pro, to score the two MIRS items requiring the assessment of non-verbal elements … Performance was notably poor, systematically disagreeing with human raters (Krippendorff's alpha of -0.47)."
- **Source:** Geathers J. et al., "Benchmarking Generative AI for Scoring Medical Student Interviews in OSCEs", arXiv:2501.13957v2 (15 May 2025), §4.3 (items named in §3). https://arxiv.org/abs/2501.13957
- **Notes:**
  - Setting: 10 OSCE videos (7–30 min) of students with standardised patients, scored on the Master Interview Rating Scale (MIRS) against expert-consensus scores.
  - Gemini received the video and audio directly, with no transcript.
  - The authors blame partly the camera framing, which shows one speaker at a time.
  - The sample is tiny and the model is from 2024.

### C7 [06]: LLM-judge agreement figures (CONFIRMED)
- **Quote:** Shakur: "Cohen's kappa agreement of 0.88" · Gao: "Agreement was stronger for information gathering (… ICC=0.54 …) than for communication (… ICC=0.29 …)" · Drouot: "Evaluative agreement was poor (ICC = 0.146)" · Geathers: "low exact accuracy (0.27 to 0.44) … off-by-one accuracy (0.67 to 0.87)"
- **Sources:**

  | Figure | Source | Setting |
  |---|---|---|
  | κ 0.88 / 0.86 / 0.83 | Shakur et al., arXiv:2410.12858, Table 4: GPT-4 / Sonnet-3.5 / Llama-3-70B, cohorts after 2020. https://arxiv.org/abs/2410.12858 | One binary item: "summarised the history" |
  | κ 0.832 | Holderried et al., JMIR Med Educ 10:e59213 (2024), abstract. https://doi.org/10.2196/59213 | GPT-4; 1,894 question–answer pairs |
  | ICC 0.29 | Gao et al., JMIR Med Educ 12:e95578 (2026), abstract; ICC(2,1). https://doi.org/10.2196/95578 | DeepSeek-V3; 92 students; 10 faculty |
  | ICC 0.146 | Drouot & Percivalle, Educ Sci 16(9):1505 (2026), abstract. https://doi.org/10.3390/educsci16091505 | GPT-3.5-Turbo vs expert ECCS (Empathic Communication Coding System) scores; 129 simulations |
  | Exact 0.27–0.44; ±1 0.67–0.87 | Geathers et al., arXiv:2501.13957, abstract | MIRS, 1–5 anchored |
- **Notes:** The figures come from different models, eras and instruments, so they are not comparable with each other.

### C8 [06]: Retrieved chunks vs full transcript (CONFIRMED)
- **Quote:** "the Retrieval + GPT-4 approach … resulted in a Cohen's kappa of 0.56 … These results are notably lower than the performance achieved by full transcript grading, where GPT-4 attained a Cohen's kappa of 0.88"
- **Source:** Shakur A.H. et al., "Large Language Models for Medical OSCE Assessment", arXiv:2410.12858 (11 Oct 2024), §3.2.2 and Table 7. https://arxiv.org/abs/2410.12858
- **Notes:** Retrieval + SetFit (a small fine-tuned classifier) reached κ 0.62. Both results are on the same single binary item.

### C9 [06]: Four-model unanimity (CONFIRMED)
- **Quote:** Table 8, 4 models in agreement: "GPT-4, Sonnet 3-5, Llama-3-70B, GPT-4o · 86.38 % · 98.1 % · 0.98 · 0.95" (cases covered, accuracy, F1, κ); caption: "Cohen's kappa improve as more models agree on predictions."
- **Source:** Shakur et al. 2024, §3.3, Table 8. https://arxiv.org/abs/2410.12858
- **Notes:** κ rises with the number of agreeing models:
  - GPT-4 alone: κ 0.88 on 100% of cases.
  - 2 models: κ 0.92 on 94.5%.
  - 3 models: κ 0.95 on 89.25%.
  - 4 models: κ 0.95 on 86.38%; the remaining ~14% of cases need a human.

### C10 [01]: Vision licences (CONFIRMED)
- **Quote:** Py-Feat: "No complete image/video training corpus in the current mixture has yet been verified to permit both commercial-purpose training and public commercial weight distribution." OpenFace 3.0: "NONCOMMERCIAL RESEARCH USE ONLY". MediaPipe Blendshape V2: "LICENSED UNDER Apache License, Version 2.0"
- **Sources:**
  - OpenFace 3.0: https://github.com/CMU-MultiComp-Lab/OpenFace-3.0/blob/main/LICENSE
  - LibreFace: https://github.com/ihp-lab/LibreFace/blob/main/LICENSE.rst
  - Py-Feat (reviewed 8 Oct 2026): https://github.com/cosanlab/py-feat/blob/main/LICENSES/PYFEAT-V2.md and …/COMMERCIAL-RETRAINING.md
  - UniGaze: https://github.com/ut-vision/UniGaze/blob/main/LICENSE.txt
  - Sapiens: https://github.com/facebookresearch/sapiens/blob/main/LICENSE
  - MediaPipe: https://github.com/google-ai-edge/mediapipe (Apache-2.0); https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Blendshape%20V2.pdf (licence on p. 1)
- **Notes:**
  - LibreFace: educational, research and non-profit use only; commercial use is licensed via USC Stevens.
  - Py-Feat: the code is MIT, but the v2 multitask weights are "noncommercial research".
  - UniGaze: ModelGo NonCommercial-ResponsibleAI v2.0.
  - Sapiens: CC BY-NC 4.0.
  - MediaPipe: the Face Mesh V2 card is also Apache-2.0. The blendshape card lists "AR entertainment" as the intended use and excludes human life-critical decisions.
  - Py-Feat audit: several datasets have unanswered permission questions rather than outright bans.

### C11 [01, 04]: Rekognition Video EyeDirection (CONFIRMED)
- **Quote:** "Note that for the `GetFaceDetection` operation, the returned values for `FaceOccluded` and `EyeDirection` will always be "null"."
- **Source:** Amazon Rekognition API Reference, GetFaceDetection (description). https://docs.aws.amazon.com/rekognition/latest/APIReference/API_GetFaceDetection.html
- **Notes:** Eye direction is only available from the image API, `DetectFaces`.

### C12 [01]: Micro-expression spotting (PARTLY CONFIRMED)
- **Quote:** Table 2 ("Challenge evaluation of the ME-STR task"; columns: SAMM spotting F1, recognition F1, CAS(ME)³ spotting F1, recognition F1, then STRS for SAMM, CAS(ME)³ and overall): "Guo et al. … (guoguo01) 0.086 0.667 0.099 0.645 0.057 0.064 0.09 · ustc-iat 0.118 0.471 0.067 0.645 0.055 0.043 0.06"
- **Source:** Fan X. et al., "MEGC2025", arXiv:2506.15298v2, §2.6, Table 2. https://arxiv.org/abs/2506.15298
- **Notes:** The baseline spotting F1 was 0.028 (SAMM) and 0.039 (CAS(ME)³). The verdict "infeasible" stands.

### C13 [01]: ABAW-10 and AU12 (PARTLY CONFIRMED)
- **Quote:** ABAW-10, "Table 5: AU Detection Challenge Results … USTC-IAT-United [21] 0.51 HSEmotion [17] 0.49 baseline 0.365". LibreFace 2.0: "TABLE IV. AU Detection Performance comparison for F1 on the 12 AUs of BP4D", row "Ours", AU12 = 87.5
- **Sources:** Kollias D. et al., arXiv:2605.27451 (24 May 2026), Table 5: https://arxiv.org/abs/2605.27451. Guan X. et al., LibreFace 2.0 (FG 2026), Table IV: https://pmc.ncbi.nlm.nih.gov/articles/PMC13589647/
- **Notes:** ABAW-10 scores are the average F1 over 12 AUs on Aff-Wild2, whose labels were produced semi-automatically. The AU12 0.875 figure is from lab data, not webcam data.

### C14 [01, 03]: Eye-contact perception and webcam gaze accuracy (CONFIRMED)
- **Quote:** Gao: "threshold of losing eye contact perception was 4.5 degrees above and 5.5 degrees below the camera" and "peak at 1.76° below". Helou: "88.4% … and 90.2% … chose camera gaze". Chiasm: "≈ 2.28° at 60 cm". Labvanced: "webcam-based system achieved an overall accuracy of 1.4°"
- **Sources:**
  - Gao A. et al., J Vis 25(11):8 (2025); preprint https://arxiv.org/abs/2404.17104 (§2 for the thresholds, Fig. 4 for the peak).
  - Helou S. et al., Int J Med Inform 165:104825 (2022), abstract. https://doi.org/10.1016/j.ijmedinf.2022.104825
  - Belopolsky & Perdreau, arXiv:2611.04946 (3 Nov 2026), abstract.
  - Kaduk T. et al., Behav Res Methods (2023), abstract. https://doi.org/10.3758/s13428-023-02237-8
- **Notes:**
  - The 4.5°/5.5° thresholds come from Stokes 1969, White 1970 and Stapley 1972, as cited by Gao et al.
  - Gao's 1.76° peak comes from 17 viewers rating still photos at 60 cm.
  - Helou: 104 lay viewers watched recorded consultations, and some found camera gaze unnatural.
  - Calibrated accuracy:
    - Labvanced's 1.4° was measured in the lab.
    - Chiasm's 2.28° was measured online with N = 505; it is 2.05° for the 91% who met the calibration criterion.
    - Glasses reduce accuracy.

### C15 [01]: Hume legacy API sunset (CONFIRMED)
- **Quote:** "The Expression Measurement API is being sunset. … June 14, 2026 - Last day to use the API and download job results" / SDK: "Removed the Expression Measurement API, following its sunset on 6/15/2026."
- **Sources:** https://dev.hume.ai/docs/expression-measurement/models/face (banner); https://github.com/HumeAI/hume-python-sdk/releases (v0.14.0, 17 Jun 2026).
- **Notes:** A new Expression Measurement API has been in limited release since 6 Oct 2026 (Hume changelog). It does not matter for trainr, because report 01 excludes Hume.

### C16 [02]: Audio licences (CONFIRMED)
- **Quote:** openSMILE: "You may NOT use or distribute this Software or any derivative works in any form for commercial purposes, except those outlined in (B)." CrisperWhisper: "The model weights are not MIT. They are released under the Nyra Health Non-Commercial Research License"
- **Sources:**
  - openSMILE LICENSE (audEERING Research License, §A): https://github.com/audeering/opensmile/blob/master/LICENSE
  - CrisperWhisper README, "License" section: https://github.com/nyrahealth/CrisperWhisper
  - Parselmouth LICENSE (GPL-3.0): https://github.com/YannickJadoul/Parselmouth/blob/master/LICENSE
  - silero-vad LICENSE (MIT): https://github.com/snakers4/silero-vad/blob/master/LICENSE
- **Notes:**
  - openSMILE §B allows commercial research and "pre-product evaluations", so trainr may benchmark it but not ship it without a commercial licence.
  - CrisperWhisper's code is MIT; its Pro models are available only under a commercial licence.

### C17 [02]: Forced-aligner timing and Nemotron verbatim mode (CONFIRMED)
- **Quote:** Qwen3-ASR technical report, Table 9, "Accumulated Average Shift (AAS, ms)", MFA-labeled raw, English row (Monotonic-Aligner, NFA, WhisperX, Qwen3-ForcedAligner-0.6B): "- 107.5 92.1 37.5". Nemotron: "Wording: verbatim, including fillers and repetitions."
- **Sources:** https://arxiv.org/abs/2601.21337 (Table 9); https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B ("Prompt Guide").
- **Notes:**
  - Qwen: on 300-s concatenated English audio the shift was 58.6 ms (Qwen) vs 227.2 ms (WhisperX). The numbers are self-reported, against MFA pseudo-labels rather than human labels.
  - Nemotron: released 28 Oct 2026 under OpenMDW-1.1. The model card gives no filler-recall figure.

### C18 [02, 04]: Transcribe pricing and the two-channel rule (CONFIRMED)
- **Quote:** Price List: "$0.0001 per second for TranscribeAudio in US East (N. Virginia)" · "USD per second for CallAnalytics:TranscribeAudio … 0 to 250K min" (= 0.0005) · Docs: "Call Analytics only supports two-channel audio"
- **Sources:** AWS Price List API, service code `transcribe`, us-east-1 (queried 2026-11-28); https://aws.amazon.com/transcribe/pricing/; https://docs.aws.amazon.com/transcribe/latest/dg/call-analytics.html ("Considerations").
- **Notes:** Rates in us-east-1 (Call Analytics volumes are per month):

  | Item | Rate |
  |---|---|
  | Standard batch (`USE1-TranscribeAudio`) | $0.006/min, one flat tier, no volume discounts |
  | Streaming | $0.010/min |
  | Medical | $0.075/min |
  | Call Analytics batch, first 250K min | $0.03/min |
  | Call Analytics batch, 250K–1M min | $0.0186/min |
  | Call Analytics batch, 1M–5M min | $0.0138/min |
  | Call Analytics batch, above 5M min | $0.0114/min |
  | Call Analytics generative summary | +$0.0024/min |

  The two-channel layout is one agent channel plus one customer channel.

### C19 [04]: Claude 5.5 on Bedrock (CONFIRMED)
- **Quote:** "Claude Haiku 5.5 uses tiered long-context pricing. Prompts of 100,000 tokens or fewer are billed at the standard per-token rates."
- **Sources:** AWS Price List API, `AmazonBedrockFoundationModels`, us-east-1, 2026-11-28. Bedrock model cards:
  - https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5-5.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5-5.html
  - https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html
- **Notes:**

  | Model | Global price, $/1M in / out | Context | Batch |
  |---|---|---|---|
  | Opus 5.5 | 4.00 / 20.00 | 1M | No |
  | Sonnet 5.5 | 2.00 / 10.00 | 1M | No |
  | Haiku 5.5 | 0.10 / 0.50; prompts >100K tokens 0.50 / 2.50 | 1M | No |

  - Geo and In-Region rows cost 10% more.
  - All three cards list structured outputs as supported, and their service-tier tables mark Priority, Flex, Reserved and Batch as unsupported.

### C20 [04]: Video models on Bedrock (PARTLY CONFIRMED)
- **Quote:** Nova 2: "For videos 16 minutes or less … samples 1 frame per second … longer than 16 minutes, the sampling rate decreases to maintain a consistent 960 frames" / "Audio tracks in videos are not processed or analyzed." Nova Premier (live API): "reached the end of its life"
- **Sources:**
  - Nova 2 Lite: https://docs.aws.amazon.com/nova/latest/nova2-userguide/using-multimodal-models.html ("Video size information"; "Key limitations").
  - Pegasus 1.5: TwelveLabs docs, https://docs.twelvelabs.io/v1.3/docs/concepts/models/pegasus/pegasus-1-5; Price List API (TwelveLabs Pegasus 1.5); model card https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-twelvelabs-pegasus-v1-5.html.
  - Nova Premier: `aws bedrock get-foundation-model --model-identifier amazon.nova-premier-v1:0` (2026-11-28).
- **Notes:**
  - Nova 2 Lite: the same page's token table lists 1,200 frames for 20 min, which contradicts the 960-frame cap.
  - Pegasus 1.5:
    - TwelveLabs says it "combines visual, audio, and textual information" and counts audio transcription toward the context window.
    - The Bedrock card lists standalone audio input as unsupported, cross-Region inference only, a 261,120-token context, and only a 45-day end-of-life notice.
  - Nova Premier: current AWS lifecycle pages no longer list it. Its 14 Sep 2026 end-of-life date is attested by the withdrawn card, which secondary trackers (such as a GitHub issue of 24 Sep 2026) quote verbatim.

### C21 [04]: Bedrock data-retention modes (PARTLY CONFIRMED)
- **Quote:** "…in a specific Region or project is configured for zero data retention (`data_retention_mode: none`) and you invoke a model that requires retention, Amazon Bedrock will block the request" … "currently Claude Fable 5, Claude Fable 5.1, and Claude Fable 5.2"
- **Sources:** https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html ("Overview", "Data retention modes", "What data is retained"); https://docs.aws.amazon.com/bedrock/latest/userguide/abuse-detection.html ("Model-specific abuse detection"); `aws bedrock get-account-data-retention` → `aws_review`, updated 2026-11-11.
- **Notes:**
  - Modes, from least to most permissive:

    | Mode | What it means |
    |---|---|
    | `none` | Nothing is written to durable storage |
    | `default` | The model's own policy applies; AWS may retain data for abuse detection |
    | `aws_review` | Retention of up to 30 days within AWS, with possible human review by AWS |
    | `provider_data_share` | Legacy; handled the same as `aws_review` |

    `inherit` is the default for new accounts and defers to the next scope.
  - Scope: a project setting overrides the account setting. The setting is per Region, and there was no console UI at launch.
  - Which models need retention:
    - Claude Fable 5.x keeps all traffic for up to 30 days.
    - OpenAI models other than gpt-oss keep classifier-flagged traffic for up to 30 days; ZDR is available on request.
    - Claude 5.5, Nova and gpt-oss are not listed as requiring retention.
  - Setting `aws_review` does not make models that allow `none` retain data.

### C22 [03, 05, 06]: Human rater reliability (PARTLY CONFIRMED)
- **Quote:** Brinck: "Inter-rater reliability for the total score was good (ICC = 0.75), with similar reliability for FTF (ICC = 0.74) and VCs (ICC = 0.77)." Burt: "0.80 (0.54 to 0.85) for three". Simmenroth-Nayda: "ranged from 0.05 to 0.57". Takahashi: "the ICC(2,1) was 0.38 (HBA)"
- **Sources (all abstracts):**
  - Takahashi H. et al., JMIR Med Educ 12:e81673 (2026): https://doi.org/10.2196/81673
  - Burt J. et al., BMJ Open 4:e004339 (2014): https://doi.org/10.1136/bmjopen-2013-004339
  - Simmenroth-Nayda A. et al., Int J Med Educ 5:212 (2014): https://doi.org/10.5116/ijme.5454.c665
  - Brinck C.E. et al., BMC Med Educ 26:1039 (2026): https://doi.org/10.1186/s12909-026-09351-z
- **Notes:**
  - MIRS 0.38 comes from 5 instructors rating only 7 transcripts.
  - Global Consultation Rating Scale (GCRS): 42 simulated-patient consultations, 4 raters each.
  - Calgary-Cambridge: these are short-form item ICCs.
  - Brinck: 10 GPs recorded 150 real consultations (138 eligible), rated by 3 trained raters with the Danish 4HCS (23 items).
  - Report 03 attributes this correctly. The mix-up is only in the claim summary.

### C23 [07]: OpenAI Decisions API (PARTLY CONFIRMED)
- **Quote:** OpenAI: "uncached input costs $0.10 per 1M tokens … Output tokens are not charged" and "Use Structured Outputs … when you need to generate … a written explanation". Artificial Analysis: "Decision Index # 25 / 27". Kannaiah: "All three runs returned the same answer and the same probabilities"
- **Sources:**
  - OpenAI Decisions guide ("Choose a question type", "Pricing and availability"): https://developers.openai.com/api/docs/guides/decisions
  - Artificial Analysis model page: https://artificialanalysis.ai/decision-models/gpt-6-luna-decisions
  - Kannaiah blog (2026-10-24): https://saikirank.dev/blog/decisions-api-classifiers/
  - Orden, Zenodo (2026-11-15): https://doi.org/10.5281/zenodo.24243016 (identical probability "on both runs of every item")
- **Notes:**
  - Answers contain only a probability, choice, score, confidence or refusal; there is no free text.
  - Pricing: regional-processing and long-context multipliers apply, and cache writes are charged.
  - Determinism: OpenAI makes no determinism or calibration claim and tells users to set thresholds from labelled examples. Kannaiah's run two weeks earlier scored differently.
  - Artificial Analysis: cost rank is 22nd of 27 ($339 per 1M tasks, against a median of $137). The "24th of 26" figure came from a 2026-11-23 snapshot on a secondary mirror (BenchLM).

---

## Impact on design

- **Treat "attention" and "engagement" as emotion words.** Art. 5(1)(f) is unchanged, and the Commission lists inferring learners' attention or engagement as emotion recognition (¶240, ¶255). Never output "inattentive", "disengaged" or "interested", even when derived from gaze. Report gaze only as gaze allocation.
- **Formative-only positioning rests on an unadopted draft.** If any institution counts scores toward grades, Annex III 3(b) applies from 2 Dec 2027, and ¶215 says Art. 6(3) does not exempt it. Contracts and the UI must keep results visible to the learner only, and the decision should be revisited when the guidelines are finalised.
- **The proposed rubric has no reliability evidence of its own.** The video-consultation ICC of 0.77 belongs to the Danish 4HCS, not to a Calgary-Cambridge rubric scored with Four Habits anchors, and 4HCS item ICCs fall as low as 0.30. Either adopt 4HCS items and anchors as published (licence permitting) or run a human reliability study before setting AI-agreement targets.
- **Do not assume a smile F1 of 0.88 on webcams.** That figure is from lab data (BP4D); the in-the-wild average AU F1 is 0.51. Validate AU12 and AU6 on trainr recordings before any criterion uses them.
- **Video LLMs stay secondary.** Nova 2 Lite falls below 1 fps after 16 min and ignores audio, so any use needs clips of 16 min or less. Pegasus costs an extra $7.50 per 1M output tokens and runs on global routing only. Neither changes the plan of dedicated detectors plus an MLLM verifier.
- **Change the retention mode before processing real data.** The account is set to `aws_review`. Set `none` in the processing Region or project. Claude 5.5 still works under `none`, but Fable 5.x and, without ZDR approval, OpenAI frontier models are blocked, so a GPT-6.2 cross-check needs its own project at `default`.
- **Cost model.** Keep Haiku prompts under 100K tokens, or they cost five times as much. The 5.5 family has no Batch, so validation re-runs are billed at on-demand rates (or move them to Opus 5 / Sonnet 4.6 Batch). Call Analytics only accepts a stereo file with the agent and customer on separate channels.
- **LLM-judge evidence is directional, not a target.** The α −0.47 (Gemini 1.5, 10 videos), ICC 0.146 (GPT-3.5) and κ 0.88 (GPT-4, one binary item) results are real but small or from older models. They support checklists, full-transcript prompts and detectors for non-verbal behaviour; trainr must re-measure with pinned 2026 models.
- **Budget for human escalation.** Four-model unanimity reached κ 0.95 but covered only 86% of cases, so plan reviewer time for about 14%. Decisions API reruns are identical, so they cannot supply the disagreement signal for abstention, and it ranks 25th of 27. Keep it out of the primary scoring path.
