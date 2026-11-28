# 01 — Visual non-verbal behaviour analysis from a single webcam recording

**Researched: 2026-11-28**

**Scope.** How to measure a doctor's *visual* non-verbal behaviour from one webcam recording of a mock video consultation with an AI-simulated patient: facial action units (AUs) and expressions, micro-expressions, gaze and eye contact, head, posture and hands, multimodal LLMs (MLLMs), Amazon Rekognition and commercial facial coding, plus bias and robustness. Siblings cover audio (02), clinical frameworks (03), AWS services (04), validation and regulation (05) and LLM-as-judge (06). Outputs are tagged **[B]** (observable behaviour: AU, blendshape, gaze angle, head pose, smile flag) or **[E]** (emotion, valence or "engagement" label). Under the behaviours-only lens, **[E]** outputs should be disabled.

---

## TL;DR

1. **Measure with dedicated detectors; use MLLMs only to verify or narrate.** Zero-shot MLLMs reach AU F1 0.37–0.53 vs 0.63–0.66 for supervised AU models [8]; 94 of 111 VLMs were at chance on gaze targets (humans 89%) [66]; video temporal grounding is coarse (Charades-STA mIoU 35–53) [68][69].
2. **AU accuracy outside the lab is modest, so use only a few robust AUs.** ABAW-10 (CVPR 2026) best AU F1 is 0.51 on Aff-Wild2 [11]; LibreFace 2.0 falls from 0.64 in-domain to 0.40–0.44 out of domain [3]. Smile AUs hold up (AU12 F1 0.875, AU6 0.78 on BP4D); AU15, AU20 and AU23/24 do not [3][5].
3. **Licensing is a hard constraint.** OpenFace 3.0, LibreFace, Py-Feat v2 weights, UniGaze and Sapiens are non-commercial [2][4][5][37][50], and Py-Feat's Oct 2026 audit found *no* AU, emotion or gaze training corpus cleared for commercial weights [6]. Commercially clean: MediaPipe (Apache-2.0) [13] and paid SDKs (AFFDEX 2.0, FaceReader) [18][19].
4. **Micro-expressions are infeasible.** The MEGC2025 winner reached spotting F1 0.086–0.099 (overall score 0.09) even on 30–200 fps lab data [30], and their meaning is contested [33][34][35]. Exclude them.
5. **In a video call, eye contact ≠ looking at the camera.** Looking at the on-screen patient puts gaze roughly 8–16° below the lens (my estimate, §2.3), beyond the ~4.5–5.5° eye-contact tolerance [39]. Score *gaze allocation* (patient tile / camera / notes / away) with per-session calibration (1.4–2.3° achievable [40][41]); uncalibrated models err 4–13° and are weakest on frontal pitch [5][37].
6. **Head pose, nods, shakes and lean are measurable; hands only partly.** Head-pose error is ~3.5–4° [51], but nod detectors need local validation (EQClinic nod false positives 13% [54]; backchannel accuracy 0.60–0.66 [52][53]). Hands are often out of frame, and an older face-touch detector had 86% false positives [54].
7. **Do not build on Rekognition Video.** Eye direction is *always null* in stored-video face detection [25]; it returns only Smile/EyesOpen/MouthOpen flags, pose and **[E]** emotions [24]; H.264 only [28]; $0.10/min [29]; streaming closed to new customers since 2026-04-30 [27].
8. **The commercial market is unstable.** Hume's legacy Expression Measurement API (incl. FACS 2.0) shut down on 2026-06-14, with a limited-release replacement from 2026-10-06 [21][22]. The iMotions/Affectiva SDK (AFFDEX 2.0, Linux, CPU, commercial licence) is the most deployable commercial AU option [18]; FaceReader 10 is Windows desktop software [19]. Vendor accuracy claims are self-reported [17].
9. **Bias risks are age and glasses first** [77][40]. LibreFace 2.0 has a 4.2-point female/male F1 gap on Aff-Wild2 [3]; MediaPipe face-mesh error varies 2.06–3.27% of interocular distance across 17 regions [14]. Validate by subgroup on trainr's own doctors.
10. **Protect measurement integrity at capture.** OS/GPU eye-contact correction and auto-framing (Windows Studio Effects, NVIDIA Broadcast) rewrite gaze and framing before the app sees the video [45][46]. Record locally, log the layout plus a calibration segment, and anchor behaviours to the AI patient's known timeline and animation.

---

## 1. Options and comparison tables

Abbreviations used in the tables:

- **Output types:** [B] behaviour, [E] emotion label.
- **Licence:** NC = non-commercial.
- **Hardware and pricing:** "CPU/GPU ctr" = a container on AWS Batch, ECS or SageMaker Processing, run on CPU or GPU. EC2 on-demand prices (us-east-1) are c7i.2xlarge $0.357/h and g6.xlarge $0.805/h [76].
- **Cost estimates:** "≈$0.0x/session" is my rough estimate for a 20-minute, 30 fps recording (about 36,000 frames). It is **not benchmarked**.

### 1a. Facial AUs, expressions and smiles: open source

| Option | Outputs | Accuracy evidence (dataset, metric, number) | Input | Licence and commercial use | Maturity | Run on AWS / rough cost |
|---|---|---|---|---|---|---|
| **MediaPipe Face Landmarker** | [B] 478 3-D landmarks (incl. iris), head transform, 52 ARKit blendshapes. Blendshapes are *not* FACS units. | Face Mesh V2 tracking error 2.62% of interocular distance (IOD); 11 human annotators differ by 2.56% [14]. Blendshape mean absolute deviation (MAD) 0.20 on lab data; no FACS validation [13]. An expert blendshape→AU mapping has 88% unanimous agreement [15]. | Fails when the face is turned more than 80° away or less than 50% visible; uses a 256×256 face crop [13][14] | **Apache-2.0** (code and models) | Docs updated 2026-11-20; model cards from 2022–23 | CPU ctr or in-browser WASM; ≈$0.01/session |
| **OpenFace 3.0** (CMU, 2025) | [B] landmarks, 8 AUs, gaze; [E] 8 emotions | DISFA F1 0.60, BP4D 0.62; 38 ms/frame on CPU [1]. Py-Feat's test: DISFA+ common-8 F1 0.732 [5]. | RetinaFace face crop | **NC research only** [2] | Last push 2025-06-10 | CPU/GPU ctr; ≈$0.02 |
| **LibreFace 2.0** (USC, FG 2026) | [B] 12 AU presence, 12 AU intensities, gaze; [E] facial expression recognition (FER) | BP4D F1 64.3; DISFA intensity Pearson correlation (PCC) 0.64. Out of domain: Aff-Wild2 F1 40.5, RAF-AU 44.2 [3]. Version 1 found faces in only 83% of frames in a vendor test [17]. | Aligned face; CPU-friendly RepVGG backbone | **USC research licence**; commercial licence via USC Stevens [4] | Update May 2026 | CPU/GPU ctr; ≈$0.02 |
| **Py-Feat 2.x Detectorv2** (v2.8) | [B] 20 AUs, gaze, head pose, mesh, 52 blendshapes; [E] 7 emotions, valence/arousal | DISFA+ macro-F1 0.682 (12 AUs) and 0.774 (common 8), against 0.732 for OpenFace 3.0 and 0.492 for LibreFace (self-reported; DISFA+ was used for checkpoint selection). AU20 F1 0.057 [5]. | 224-px crop | Code MIT; **weights NC** [5][6] | v2.1.5 released 2026-10-08; active | GPU ctr; ≈$0.03 |
| **ME-GraphAU** | [B] AUs (research model) | DISFA F1 0.631, BP4D 0.655 [8] | Aligned face | Code MIT [12]. Weights trained on BP4D/DISFA; commercial status **UNVERIFIED** | Last push 2025-08 | GPU ctr |
| **FaceXFormer** (ICCV 2025) | [B] parsing, landmarks, head pose, visibility; [E] expression class; age, gender, race | **No AUs.** 33 FPS [7]. | Face crop | MIT [7] | Last push 2025-09 | Not recommended: no AUs, and it outputs demographics |
| **EmotiEffLib / HSEmotion** | [E] emotions, valence/arousal, engagement; embeddings | ABAW-10 AU detection 2nd place, F1 0.49, using its embeddings plus an MLP head [10][11] | Face crop | Apache-2.0 code [9]. Weights trained on AffectNet (NC terms [6]) | Active (2026-11-26) | CPU ctr. Only useful as a feature extractor. |

### 1b. Commercial and managed face analysis

| Option | Outputs | Accuracy evidence | Input | Licence | Status | AWS / cost |
|---|---|---|---|---|---|---|
| **AFFDEX 2.0** (iMotions/Affectiva SDK) | [B] 20+ facial actions (smile, brow furrow, AUs, blink, attention), head pose, IOD; [E] 7 emotions, valence, engagement | Vendor white paper on 7,805 in-the-wild webcam videos coded by FACS coders: +8–13 pp balanced accuracy and +19–23 pp ROC-AUC over OpenFace 2.0 and LibreFace 1.0; faces found in about 95% of frames [17]. About 62 fps on a laptop CPU [16]. | ≥640×480; Linux, Windows, WASM [18] | Paid commercial or academic licence [18] | Active; Pain and Yawn metrics added Oct 2026 [18] | Linux SDK in a container; licence price **UNVERIFIED** |
| **Noldus FaceReader 10** | [B] 20 AUs with A–E intensity, gaze (9 directions plus angles), head orientation, "leaning forward/back", talking; [E] 6 emotions, valence/arousal [19] | Independent 2026 test: good on posed images, *below random* on dynamic CREMA-D emotion clips [20] | Video files, frame by frame | Commercial, Windows desktop | Docs updated Jul 2026 | Windows EC2 instance; batch automation **UNVERIFIED** |
| **Amazon Rekognition Video** | [B] Smile, EyesOpen, MouthOpen flags, pose, quality, landmarks; [E] 8 emotions. **EyeDirection is null** for video [24][25] | No published accuracy. AWS says emotions ≠ inner state and forbids use that breaches the EU AI Act [24][26] | H.264 MP4/MOV; face ≥40×40 px at 1080p [28] | Managed service | Streaming and bulk features closed to new customers 2026-04-30 [27] | $0.10/min, so $2.00 per 20-minute session [29] |
| **Hume Expression Measurement** | [E] 48 emotion-named dimensions, plus 27 "descriptions" [21] | — | JPEG frames (new API) | Commercial | Legacy API (with FACS 2.0) shut down 2026-06-14. New limited release since 2026-10-06 [21][22]. | Not recommended |
| **MorphCast** | [E] emotions, attention, engagement ("100+ affective signals") [23] | No independent validation found (**UNVERIFIED**) | Browser JavaScript | Commercial | Active | Not recommended |

### 1c. Gaze and eye contact

| Option | Measures | Accuracy evidence | Input | Licence | Maturity | AWS / cost |
|---|---|---|---|---|---|---|
| **Calibrated webcam point-of-regard** (Chiasm, Labvanced, WebGazer; EMC-Gaze) | [B] where on screen the person looks | Chiasm: 2.28° (N=505, in the wild); WebGazer ≈4.5 cm (≈4.3° at 60 cm) [40]. Labvanced 1.4° [41]. EMC-Gaze 5.79° RMSE after 9-point calibration at 100 cm [42]. | 5–9-point in-session calibration; frontal webcam | **UNVERIFIED** (Chiasm, Labvanced, WebGazer) | Chiasm validated 2026-11; EMC-Gaze 2026-03 | Browser or CPU ctr; ≈$0.01. Best fit for "looking at the patient tile?" |
| **MediaPipe iris + head pose + per-session regression** (build it) | [B] point of regard after calibration | **UNVERIFIED** for this recipe; EMC-Gaze is the closest analogue [42] | Calibration segment recorded in the session | Apache-2.0 | MediaPipe docs 2026-11 | CPU ctr; ≈$0.01; commercially clean |
| **UniGaze** (WACV 2026) | [B] 3-D gaze angles | Cross-dataset: MPIIFaceGaze 4.07°, GazeCapture 3.01°, EYEDIAP 4.34°, Gaze360 9.44° [37] | Normalised face crop | **NC** (MG-NC-RAI-2.0) [37] | Repo updated 2026-03 | GPU ctr (ViT-H); ≈$0.05 |
| **L2CS-Net** | [B] 3-D gaze angles | MPIIGaze 3.92°, Gaze360 10.41° (within-dataset) [36] | Face crop | MIT code; Gaze360-trained weights NC [6] | Inactive since 2024-02 | CPU/GPU ctr; ≈$0.02 |
| **OpenFace 3.0 / LibreFace 2.0 / Py-Feat v2 gaze** | [B] 3-D gaze angles | MPIIGaze 2.56° within-dataset [1]; Gaze360 9.40° [3]; MPIIGaze 8.26° on unseen subjects, pitch weakest (r=0.755) [5] | Face crop | NC / research | 2025–2026 | Bundled with the AU tools |
| **Gaze-LLE** (CVPR 2025) | Third-person gaze *target in the scene* [38] | — | Scene image + head box | MIT | 2025 | Not applicable: the doctor's target is off-image |
| **Rekognition DetectFaces EyeDirection** | [B] eye pitch and yaw (image API only) | No published accuracy [24] | JPEG/PNG frames; face ≥40×40 px at 1080p [28] | Managed | Current | $0.001/image [29], ≈$1.20 per session at 1 fps |

### 1d. Head, posture and hands

| Option | Measures | Accuracy / speed | Input | Licence | Maturity | AWS / cost |
|---|---|---|---|---|---|---|
| **MediaPipe Pose / Hands / Holistic** | [B] 33 body, 21 per-hand and face landmarks (Holistic ≈543 total) [47] | Published accuracy not on the docs page (**UNVERIFIED**); hand model 17 ms on a phone CPU [47] | Upper body / hands in frame | Apache-2.0 | Docs 2026-11-20 | CPU ctr; ≈$0.01. Default choice. |
| **RTMPose / RTMW** (MMPose) | [B] 2-D body / whole-body keypoints | RTMPose-m: COCO average precision (AP) 75.8 at 90+ FPS on CPU [48]. RTMW-l: COCO-WholeBody mAP 70.2 [49]. | Person crop | Apache-2.0 code; weight data terms **UNVERIFIED** | MMPose last push 2025-08 | CPU/GPU ctr; ≈$0.02. Better hand/face keypoints than BlazePose. |
| **Sapiens** (Meta) | [B] high-res pose, segmentation, depth | Pose +7.6 mAP over prior state of the art on Humans-5K [50] | Up to 1K-res images | **CC BY-NC 4.0** [50] | Repo 2026-05 | GPU (0.3–2 B parameters); NC |
| **Head-pose regressors** (6DRepNet family) | [B] yaw, pitch, roll | MAE 3.97° (AFLW2000), 3.54° (BIWI) [51] | Face crop | Varies | 2022–2026 | CPU ctr. Good enough for nod/shake features. |
| **Nod / backchannel detectors** | [B] nods, shakes, backchannels | Head-pose features alone: 0.636 validation accuracy [52]. Transformer: 0.664 [53]. EQClinic: nod false-positive rate 13.1%, shake 13.4% [54]. | Head-pose time series | — | Research only; no packaged tool | Build in-house and validate locally |

### 1e. Multimodal LLMs with video input

| Option | Video input (primary docs) | Evidence on fine-grained non-verbal behaviour | Licence / access | Status | AWS / cost |
|---|---|---|---|---|---|
| **Google Gemini** (current docs: "Gemini 4" Carbon/Argon/Neon/Hydrogen, 3.x Flash) | Native video + audio. Static mode samples 1 fps by default (configurable up to 24 fps), 66 or 258 tokens/frame, with timestamps every second; "agentic" mode navigates long videos [56] | MotionBench: Gemini-3-Pro-Preview 70.4% [67]. EmoBench-M: Gemini-3.0-Pro 70.5 [70]. Zero-shot AU F1: Gemini-1.5 Flash 0.515 (DISFA), 0.532 (BP4D) [8]. | Proprietary Google API | Generally available; model names change often | Not on AWS (data leaves AWS). ≈120k–360k tokens per 20 min [56]; price not checked |
| **Amazon Nova 2 Lite** | Frames only, no audio; resized *with distortion* to 672×672; 1 fps up to 16 min, then a fixed 960 frames, yet AWS's token table lists 1,200 frames for 20 min (**sources conflict**); ≈288 tokens/frame; limited temporal-causality understanding [57][58] | No published non-verbal benchmark found | Proprietary, Bedrock | GA since 2025-12-02; card says EOL "no sooner than 2026-12-02" [59] | 20 min ≈ 345,600 tokens ≈ $0.10 at $0.30 per 1M input (**UNVERIFIED** price; secondary source [75]) |
| **Nova 2 Pro / Nova 2 Omni** | Omni takes text, image, video and audio [60] | — | Bedrock | Preview since 2025-12-02; Nova Forge customers only [60] | Not plannable |
| **Qwen3-VL / Qwen3.8** (open weights) | Text timestamps interleaved with frames [62]; Qwen3.8-27B (Aug 2026) handles images and video natively [63] | Qwen3-VL-8B Charades-STA mIoU 53.3 [69]. No AU or gaze benchmarks found. | Apache-2.0 | Qwen3-VL 2025-09/11; Qwen3.8 2026-08 | On Bedrock, Qwen3-VL accepts **images only** [61]; for video, self-host on a SageMaker/EC2 GPU |
| **TwelveLabs Pegasus 1.5** | Video to text with timestamped segmentation [64] | No non-verbal evidence found | Bedrock (Marketplace) | Launched 2026-10-08 [64] | US/global cross-region inference only, an EU-residency issue [64] |
| **OpenAI** (API models "gpt-6.x") | No native video input; send frames as images [65] | MotionBench: GPT-5.1 66.2% [67]. GPT-4o Charades-STA mIoU 35.4 [68]. GPT-5.2 ≈39% on gaze targets, near chance [66]. | Proprietary API | Current | Not on AWS |
| **Affect-specialised** (Emotion-LLaMA, AffectGPT, R1-Omni, Face-LLaVA) | Research video/face MLLMs | [E]-centric. MME-Emotion: best 39.3% recognition [71]. Face-LLaVA fine-tuned AU F1 0.729 on DISFA [8]. | Research licences (varied) | 2024–2025 | GPU self-host |

---

## 2. Details

### 2.1 Facial action units and expressions

**What is measurable.** FACS action units (AUs) are coded facial muscle movements, such as AU12 (lip-corner pull) for a smile, AU6 (cheek raise) for a "genuine" smile marker, AU4 (brow lowering) and AU1/AU2 (brow raises). They are **[B]** outputs. Almost every toolkit *also* ships an **[E]** classifier: OpenFace 3.0 (8 emotions) [1], LibreFace FER [3], Py-Feat (7 emotions plus valence/arousal) [5], AFFDEX and FaceReader [18][19]. Those heads must be disabled or never used.

**Accuracy against in-the-lab ground truth.** BP4D/DISFA F1 rose from 0.50/0.53 (OpenFace 2.0) to about 0.62–0.66 for current tools [1][3][8]. Per AU, it varies widely:

- BP4D (LibreFace 2.0): AU12 87.5, AU10 82.3, AU6 78.2, AU7 78.3; but AU2 50.5, AU15 50.8, AU23 50.1, AU24 54.3 [3].
- DISFA+ (Py-Feat v2): AU20 non-functional (F1 0.057); AU15 (0.479) and AU6 (0.526) weak [5].

**Accuracy in the wild.**

- ABAW-10 (CVPR 2026, Aff-Wild2, 12 AUs): winner F1 0.51, HSEmotion 0.49, baseline 0.365 [11]. Aff-Wild2's AU labels were produced semi-automatically, so the ground truth itself is noisy [11].
- The same competition's expression track topped out at macro-F1 0.391 [11]. That is further evidence that categorical emotion labels are unreliable on real video.
- LibreFace 2.0 out of domain: Aff-Wild2 F1 40.5, RAF-AU 44.2 [3].

**Cross-tool comparisons contradict each other and are self-reported.**

- Py-Feat's test ranks Py-Feat above OpenFace 3.0 above LibreFace [5].
- The LibreFace 2.0 paper beats OpenFace 3.0 on the 5 shared AUs (67.2 vs 62.0) [3].
- iMotions' white paper ranks AFFDEX above both [17].

Only a test on trainr's own recordings will settle this.

**Robustness.**

- Py-Feat v2 loses 0.147 macro-F1 with the mouth occluded and 0.09 when the image is brightened [5].
- MediaPipe is not designed for faces turned more than 80° away or less than 50% visible [13][14].
- In the AFFDEX test, faces were detected in 95% of frames for AFFDEX and OpenFace 2.0, but only 83% for LibreFace [17].
- No primary study was found on AU accuracy versus WebRTC/H.264 bitrate (**open question**, §3).

**Speed.**

- CPU time per frame: LibreFace 33 ms, OpenFace 3.0 38 ms, Py-Feat v1 82 ms, OpenFace 2.0 75 ms (Threadripper CPU) [1]. AFFDEX 2.0 runs about 62 fps on a laptop CPU [16].
- A 20-minute, 30 fps recording is about 36,000 frames. That is about 20 single-core minutes, and the work parallelises across chunks.

**Blendshapes versus AUs.** MediaPipe's 52 blendshapes come from an AR model trained on synthetic and lab GHUM data, and it is "not intended for human life-critical decisions" [13]. A 2026 expert mapping from blendshapes to AUs exists (88% unanimous) [15], but no accuracy check against FACS-coded video was found. Treat blendshapes as cheap, commercially clean *features*. Use them as a smile proxy only after local validation.

### 2.2 Micro-expressions: verdict NOT feasible

The latest challenges:

- **MEGC2025** (ACM MM 2025) spot-then-recognise task: the winner got spotting F1 0.086 on SAMM (200 fps) and 0.099 on CAS(ME)^3 (30 fps), with an overall spot-then-recognise score (STRS) of 0.09. The baseline scored 0.006–0.009 [30].
- The visual-question-answering track's best fine-grained emotion UF1 was 0.37–0.43 [30].
- **MEGC2026** (FG 2026) dropped spotting in favour of VQA and long-video VQA. Its baselines (Qwen2.5-VL-3B, Qwen3-VL-4B) showed fine-grained UF1 "close to zero". In long videos, "ME counting and AU recognition errors remain high" [31].

Requirements and human reliability:

- The datasets are lab-made: CASME II recorded at 200 fps with about 280×340-pixel faces under controlled lighting, keeping 247 micro-expressions out of about 3,000 facial movements. Its two FACS coders agreed on 0.846 of AUs before arbitrating disagreements [32].
- A micro-expression lasts at most 500 ms [30]. At 30 fps with browser compression, that is 6–15 frames of tiny motion.

Contested meaning:

- In Porter and ten Brinke's study, only 21.95% of participants ever showed a micro-expression, in 2% of all expressions, and only in the upper or lower face [33].
- Micro-expressions are "not the best way to catch a liar" [34].
- Facial movements map poorly onto emotions in general [35].

**Decision for trainr: exclude micro-expressions.** They are unmeasurable at this quality, human raters cannot reliably annotate them at 30 fps, and they cannot be defended as communication criteria.

### 2.3 Gaze and eye contact in video consultations

**The camera–screen offset.** The doctor normally looks at the patient's face *on screen*, not into the lens.

- Geometric estimate (mine): on a 14-inch laptop at 50 cm, the patient's eyes in a full-screen tile sit about 7–10 cm below the camera, so gaze is about 8–12° below the lens. On a 27-inch monitor at 65–70 cm, the tile centre is about 19 cm below, roughly 15–16°.
- Viewers lose the impression of eye contact at about 4.5° above or 5.5° below the lens. The most convincing eye contact comes from looking about 2° *below* it [39].
- So a doctor looking at the patient's face does *not* read as eye contact to the patient, and doctors who stare at the lens stop seeing the patient.
- A CHI 2025 study found no significant effect of simulated eye contact (looking at the camera) on interview ratings [44].

**Implication.** Define criteria as *gaze allocation*: patient tile, camera, other on-screen area such as notes, off-screen down (desk or phone), and off-screen to the side. Do not define them as "looked into the camera".

**Uncalibrated accuracy.**

- Cross-dataset error is 3–4.5° on webcam-like datasets and 9–13° on Gaze360 [37][5].
- Py-Feat warns that "frontal, screen-directed gaze … is the weakest case" for pitch [5].
- At 60 cm, 1° ≈ 1 cm on screen. A 4–8° error separates "screen" from "desk" (often 30° or more), but cannot separate the patient tile from a notes panel 5 cm away.

**Calibration.**

- Large-scale calibrated webcam tracking now reaches 2.28° (Chiasm, N=505). It is worse with glasses, men had a 0.30 cm larger offset, and there was no effect of age, region or face luminance [40].
- A lab comparison found 1.4° against an EyeLink 1000 [41].
- A browser-deployable landmark method gets 5.79° RMSE after 9-point calibration, at 12.6 ms per sample [42].
- trainr controls the app, so it can run a 30–60 s calibration (camera, patient's eyes, 5–9 dots) and knows the tile rectangle. That moves the problem from 3-D gaze estimation to per-person point-of-regard classification.

**Prior clinical evidence.** A webcam classifier of "screen gaze and dialogue" in doctor–patient–computer encounters reached 0.83 accuracy, similar to a human coder (5 doctors, 30 minutes of video) [43].

**Integrity risks.**

- Windows Studio Effects "Eye contact" (Standard mode, plus Teleprompter mode on Snapdragon Copilot+ PCs) runs at camera-driver level, so it affects *all* apps including the browser. It also offers auto-framing and portrait light [45].
- NVIDIA Broadcast's Eye Contact "morphs the eyes … to simulate eye contact" through a virtual camera [46].
- MLLMs cannot fill the gap: they infer gaze from head orientation, not the eyes [66].

### 2.4 Head movement, posture, gestures and attention away from the screen

**Head pose.**

- MediaPipe's facial transformation matrix [13] or a dedicated regressor (MAE about 3.5–4° [51]) gives yaw, pitch and roll time series.
- Nods and shakes are oscillations in pitch and yaw. They need a small detector (peak/HMM or a learned classifier) plus local validation.
- Existing evidence:
  - EQClinic, the closest prior system (student–simulated-patient tele-consultations), reported false positives of 13.1% for nods and 13.4% for shakes (recall not measured), and 86.3% for a skin-colour face-touch detector [54].
  - Wu et al. used OpenFace to detect smiles, frowns, nods and shakes over 2,028 minutes of tele-consultations (130 students) to study mimicry [55].
  - In group conversations, head-pose features alone reach 0.636 backchannel-detection accuracy (chance 0.5) [52]; a transformer reaches 0.664 [53].

**Posture and forward lean.** Upper-body webcam framing often cuts off shoulders and hands. A robust proxy is face scale (interocular distance) relative to the session baseline. FaceReader ships a "leaning forward/backward" custom expression [19], and AFFDEX outputs interocular distance [18]. Shoulder keypoints from MediaPipe Pose or RTMW [47][49] help when visible.

**Hands, self-touch and fidgeting.** Use MediaPipe Hands or Holistic [47] or RTMW whole-body keypoints [49]. Flag hand–face overlap only when hand landmarks are tracked with confidence, and report "not measurable" when hands are out of frame. Sapiens is more accurate but non-commercial and heavy [50].

**Looking at notes or a phone.** These objects are off-camera, so only proxies exist: sustained downward head pitch plus gaze down, combined with browser `blur`/`visibilitychange` events and keyboard audio (sibling 02).

### 2.5 Multimodal LLMs for non-verbal analysis

**Sampling limits.**

- Gemini defaults to 1 fps, configurable up to 24 fps [56].
- Nova 2 Lite samples at 1 fps (lower beyond 16 minutes), resizes frames to 672×672 *with distortion*, and ignores audio in video [57][58]. In a 1280×720 frame, a 15–20 px-wide eye is squeezed horizontally by about 0.5×.
- Sub-second events such as a brief smile, a nod or a 0.5 s glance away can fall between sampled frames.

**Evidence** (headline numbers are in table 1e):

- AU detection, zero-shot (DISFA/BP4D F1): GPT-4o-mini 0.429/0.496, Qwen2.5-VL 0.431/0.467, VideoLLaMA 3 0.374/0.458 [8].
- Gaze: VLMs "infer gaze direction using head orientation rather than eye appearance", and higher resolution does not help [66].
- Fine-grained motion: repetition counting on MotionBench is only 37–61% even for top models [67].
- Emotion: general VLMs score "F1 near zero" for fear and anger in naturalistic clips [20]. Affect-specialised models (Emotion-LLaMA [72], AffectGPT [73], R1-Omni [74]) target [E] labels, so they fall outside the behaviours-only lens.
- Gap: no hallucination benchmark specific to non-verbal behaviour was found (general video hallucination is sibling 06's topic).

**Verdict.** MLLMs are useful to *describe and verify* short clips, for example "Is a phone or paper visible?" or "Does the doctor turn away?". Their outputs should be cross-checked against detector time series. They are not suitable as primary measurement or timestamp sources.

### 2.6 Amazon Rekognition Video (stored video)

- **Outputs.** Age range, beard, emotions (HAPPY, SAD, ANGRY, CONFUSED, DISGUSTED, SURPRISED, CALM, UNKNOWN, FEAR), eyeglasses, eyes open, gender, landmarks, mouth open, mustache, pose, quality, smile and sunglasses. EyeDirection and FaceOccluded are **always null** in `GetFaceDetection` [24][25]; eye direction exists only in the image API (`DetectFaces`), with no published accuracy [24].
- **Caveats.** AWS says emotion predictions should not be used to determine inner state, recommends a 99% confidence threshold for sensitive uses [26], and prohibits uses that violate the EU AI Act [24]. Input must be H.264 MP4/MOV, so Chrome WebM recordings need transcoding [28]. The face-sampling rate is undocumented (**UNVERIFIED**).
- **Price and status.** $0.10/min in us-east-1 and eu-west-1 [29]. People Pathing ended 2025-10-31; Streaming Video and Bulk Image Analysis closed to new customers 2026-04-30; stored-video face detection is unaffected [27].

### 2.7 Commercial facial-coding products

Table 1b has the facts. Two points it cannot show:

- **AFFDEX 2.0's** superiority claim comes from the vendor's own webcam ad-viewing corpus [17]. That domain resembles trainr's, but the evaluation is not independent.
- **FaceReader 10** does well on posed images, but independent 2026 tests show its emotion accuracy collapsing on dynamic video [20]. Hume's FACS 2.0 (26 AUs) disappeared with the legacy API [21][22].

### 2.8 Demographic bias and robustness

- **AU datasets.** They are skewed towards young adults and Euro-American faces. The strongest bias is **age** (both tested algorithms struggled with older people), and **glasses** hurt eye-region AUs [77].
- **LibreFace 2.0.** It adds synthetic identities to train fairer. Even so, on Aff-Wild2 it scores F1 37.5 for women vs 41.7 for men, and 36.7–45.5 across race groups. On RAF-AU, African-American faces score 36.0 against a maximum of 45.6, and older faces 37.5 against 45.4 for adults [3]. Caveat: the demographic labels themselves were inferred by Gemini-2.5 Pro [3].
- **MediaPipe.** Across 17 regions, face-mesh error is 2.06–3.27% of interocular distance; the worst regions are Central America, Europe and Northern America [14]. Blendshape error stays within one standard deviation across Monk skin tones 1–10 and gender (worst-case MAD 0.207 vs SD 0.237) [13].
- **Gaze.** Glasses reduce webcam eye-tracking accuracy, and men show a larger offset [40].
- **Commercial emotion classifiers.** They show 48–62% accuracy and do worse on spontaneous expressions [79] (an [E] task, noted for context).
- **Py-Feat v2** itself states that performance on children, heavy occlusion and extreme pose is "not characterized" [5].

### 2.9 EU AI Act lens (brief; sibling 05 owns this)

Recital 18 excludes "the mere detection of readily apparent expressions, gestures or movements" (for example a frown, a smile, or head and hand movement) from "emotion recognition" *unless they are used to infer emotions* [78]. This supports a design that measures **[B]** outputs and avoids AU→emotion mappings. Whether trainr's education or training context falls under Art. 5(1)(f), and how the Digital Omnibus changes affect that, is for sibling 05.

---

## 3. Risks, caveats and open questions

1. **No tool is validated against expert raters of doctor communication in video consultations.** Only small studies exist: EQClinic (precision only, 5 videos) [54] and a screen-gaze classifier (5 doctors) [43]. All accuracy figures above are proxy benchmarks. trainr needs its own validation set (sibling 05).
2. **Commercial use.** The dataset terms of BP4D, DISFA, Aff-Wild2, AffectNet, ETH-XGaze and Gaze360 restrict commercial use of trained models [6]. Shipping research-licensed weights in a paid product is a legal risk.
3. **Video quality.** WebRTC drops resolution and frame rate under congestion. No primary study links AU or gaze accuracy to WebRTC bitrate (gap). Local high-quality recording reduces this risk; how much is **UNVERIFIED**.
4. **Uncontrolled setups.** Laptop vs external camera, multiple monitors, eye-contact correction, auto-framing, virtual backgrounds that clip the hands, glasses glare and backlight all undermine gaze and AU measurements. Each needs a quality check and a "not measurable" state.
5. **Construct validity.** More smiling, nodding or "eye contact" is not better per se. Smiling during bad news is inappropriate, and in a CHI 2025 interview study looking at the lens brought no measurable benefit [44]. Metrics must be conditioned on the context of the conversation (sibling 03).
6. **Model churn.** Hume's legacy API shut down [21], Nova 2 Lite's card says end of life "no sooner than 2026-12-02" [59], and Gemini model names change often [56]. Pin versions and store raw feature time series so scores can be recomputed.
7. **Documentation gaps.** AWS's Nova sampling text and token table disagree for videos over 16 minutes [57]. Rekognition does not document its video sampling rate.
8. **Unconfirmed details.** Speed and cost estimates are mine. The AFFDEX price, the FaceReader cloud and batch licence, and the MediaPipe pose accuracy and blendshape-to-FACS validity are unconfirmed.

---

## 4. Recommendations for trainr (my opinion)

Ranked options:

1. **Core feature pipeline: MediaPipe Face Landmarker + Holistic (Apache-2.0), run offline in AWS Batch/ECS containers.** It is commercially clean, CPU-cheap (≈$0.01–0.03 per session, estimate), produces [B] outputs only and handles most criteria.
   - Head pose → nods, shakes, tilts and turns away.
   - Face scale → lean.
   - Iris + head pose + calibration → gaze-allocation classes.
   - Blendshapes → candidate smile and frown events.
   - Hands → gestures and self-touch when visible.
2. **AU layer, limited to robust units (AU12/AU6 smile, AU4 brow lowering, maybe AU1/2).** Benchmark LibreFace 2.0, Py-Feat v2 and OpenFace 3.0 (research licences, pilot only) against an AFFDEX 2.0 trial on about 50–100 trainr sessions with FACS-coded segments. Choose the production option by licence: AFFDEX SDK, a USC commercial licence, or retraining on cleared data. Ship only AUs whose locally measured F1 meets a preset bar.
3. **Capture design, which is the biggest lever on accuracy.**
   - Record the doctor locally at 720p/30 fps or better, at high bitrate, and transcode to H.264.
   - Log the patient-tile rectangle, screen size, camera position and focus/blur events.
   - Record a 30–60 s calibration segment.
   - Warn when the camera label shows a virtual camera such as "NVIDIA Broadcast", and instruct users to turn off Studio Effects eye contact and auto-framing.
4. **Event-anchored metrics.** Use the AI patient's scripted timeline (cue onsets, turns) and its known avatar animation curves. Compute behaviours per window: gaze on the patient during emotional disclosures, nods during patient speech, smile congruence, and mimicry of the avatar. Emit each as a timestamped event with keyframe thumbnails so humans can verify it.
5. **MLLM as a secondary verifier only.** Use Nova 2 Lite on Bedrock (the cheapest native-video option on AWS, ≈$0.10 per 20 minutes; price **UNVERIFIED**) or self-hosted Qwen3-VL or Qwen3.8. Feed it face-cropped, square 5–10 s clips at 2 fps or more, ask closed questions, and surface a reason only when it agrees with the detectors. Consider Gemini (strongest video results, up to 24 fps) only if contracts and data residency allow leaving AWS.
6. **Exclude** micro-expressions, all [E] outputs (emotions, valence, engagement), demographic attributes, Rekognition for core metrics, Hume, MorphCast and FaceXFormer.

**Summary ranking:** (1) MediaPipe backbone with calibration; (2) locally validated AU subset from a licensed tool; (3) capture design and event anchoring; (4) MLLM verifier. Rekognition, emotion APIs and micro-expressions are not recommended.

---

## 5. References

All accessed 2026-11-28.

1. Hu J., Mathur L., Liang P.P., Morency L.-P. *OpenFace 3.0: A Lightweight Multitask System for Comprehensive Facial Behavior Analysis.* CMU/MIT. https://arxiv.org/abs/2506.02891 (2025-06-03)
2. CMU MultiComp Lab. *OpenFace-3.0* repository and LICENSE (non-commercial research licence). https://github.com/CMU-MultiComp-Lab/OpenFace-3.0 (last push 2025-06-10)
3. Guan X., Chaubey A., …, Soleymani M. *LibreFace 2.0: A Generalizable Facial Expression Analysis Toolkit Leveraging Synthetic Data.* IEEE FG 2026. https://pmc.ncbi.nlm.nih.gov/articles/PMC13589647/ , doi:10.1109/FG67764.2026.11556988 (2026-06-17)
4. USC ICT. *LibreFace* repository, README and LICENSE.rst (USC research licence). https://github.com/ihp-lab/LibreFace (updated May–Jun 2026)
5. Py-Feat team. *face_multitask_v2* model card (Detectorv2 v2.8 benchmarks and limitations). https://huggingface.co/py-feat/face_multitask_v2 (2026-10-08)
6. Py-Feat team. *LICENSES/PYFEAT-V2.md* and *COMMERCIAL-RETRAINING.md*. https://github.com/cosanlab/py-feat/tree/main/LICENSES (reviewed 2026-10-08)
7. Narayan K. et al. *FaceXFormer: A Unified Transformer for Facial Analysis* (ICCV 2025), repository (MIT). https://github.com/Kartik-3004/facexformer , https://arxiv.org/abs/2403.12960 (2024–2025)
8. Chaubey A., Guan X., Soleymani M. *Face-LLaVA: Facial Expression and Attribute Understanding through Instruction Tuning* (Table 4: MLLM and supervised AU F1). https://arxiv.org/abs/2504.07198 (2025-04-09)
9. Sber AI Lab / HSE. *EmotiEffLib* repository (Apache-2.0). https://github.com/sb-ai-lab/EmotiEffLib (2026-11-26)
10. Savchenko A.V., Tsypliakova K. *HSEmotion Team at ABAW-10 Competition.* https://arxiv.org/abs/2603.12693 (2026-03-13)
11. Kollias D. et al. *From Affect to Complex Behavior: … the 10th ABAW Workshop & Competition* (CVPR 2026). https://arxiv.org/abs/2605.27451 (2026-05-24)
12. CVI-SZU. *ME-GraphAU* repository (MIT; IJCAI 2022). https://github.com/CVI-SZU/ME-GraphAU (last push 2025-08-21)
13. Google. *MediaPipe Face Landmarker* documentation, and *Model Card: Blendshape V2* (Apache-2.0). https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker (updated 2026-11-20); https://storage.googleapis.com/mediapipe-assets/Model%20Card%20Blendshape%20V2.pdf (model dated 2022-11-11)
14. Google. *Model Card: MediaPipe Face Mesh V2* (geographic fairness evaluation). https://storage.googleapis.com/mediapipe-assets/Model%20Card%20MediaPipe%20Face%20Mesh%20V2.pdf (PDF 2023-05-12)
15. Turrisi et al. *Blendshape features meet action units: a clinical mapping for enhancing facial expression analysis.* Computers in Human Behavior Reports. doi:10.1016/j.chbr.2026.101125 (2026-05)
16. Bishay M. et al. (Affectiva). *AFFDEX 2.0: A Real-Time Facial Expression Analysis Toolkit.* IEEE FG 2023. https://arxiv.org/abs/2202.12059 (2022/2023)
17. Bishay M. (iMotions). *Benchmarking Facial Action Coding at Scale: AFFDEX 2.0 vs. Open-Source Toolkits* (vendor white paper). https://imotions.com/wp-content/uploads/2026/04/AFFDEX2-vs-Open-Source-Toolkits.pdf (2026-02-19)
18. iMotions. *Affectiva SDK* documentation and product page; "Pain and Yawn" release note. https://imotions.com/developers/docs/affectiva-sdk , https://imotions.com/products/affectiva-facial-coding-sdk , https://imotions.com/blog/learning/product-news/pain-and-yawn (2025–2026-10)
19. Noldus. *FaceReader 10 Technical Specifications / Analysis Modules.* https://noldus.com/shared/resources/book/noldus-white-papers-resources/chapter/facereader/page/facereader-technical-specifications (updated 2026-07-25)
20. *Evaluating the robustness of specialized and general-purpose facial expression recognition systems across varied scenarios.* Frontiers in AI. doi:10.3389/frai.2026.1800342 (2026)
21. Hume AI. *Expression Measurement* documentation (sunset notice) and changelog (new API launched 2026-10-06). https://dev.hume.ai/docs/expression-measurement/models/face , https://dev.hume.ai/expression-measurement/changelog (2026)
22. Hume AI. *hume-python-sdk* v0.14.0 release (Expression Measurement removed after the 2026-06-15 sunset). https://github.com/HumeAI/hume-python-sdk/releases (2026-06-17)
23. MorphCast. *MorphCast Engine overview.* https://www.morphcast.com/overview/ (accessed 2026-11-28; date n/a)
24. AWS. *Rekognition API reference: FaceDetail, Emotion, EyeDirection.* https://docs.aws.amazon.com/rekognition/latest/APIReference/API_FaceDetail.html , …/API_Emotion.html , …/API_EyeDirection.html (current)
25. AWS. *GetFaceDetection* (EyeDirection and FaceOccluded always null). https://docs.aws.amazon.com/rekognition/latest/APIReference/API_GetFaceDetection.html (current)
26. AWS. *Guidelines on face attributes.* https://docs.aws.amazon.com/rekognition/latest/dg/guidance-face-attributes.html (current)
27. AWS. *Amazon Rekognition feature availability changes;* People Pathing end-of-support notice. https://docs.aws.amazon.com/rekognition/latest/dg/rekognition-availability-changes.html (2026)
28. AWS. *Guidelines and quotas in Amazon Rekognition.* https://docs.aws.amazon.com/rekognition/latest/dg/limits.html (current)
29. AWS. *Amazon Rekognition pricing* (price list: stored video $0.10/min; Image API $0.001/image). https://aws.amazon.com/rekognition/pricing/ (accessed 2026-11-28)
30. Fan X., Li J., See J. et al. *MEGC2025: Micro-Expression Grand Challenge on Spot Then Recognize and VQA* (ACM MM 2025). https://arxiv.org/abs/2506.15298 (2025-06-18)
31. Fan X., Li J., See J. et al. *MEGC2026: Micro-Expression Grand Challenge on Visual Question Answering* (FG 2026). https://arxiv.org/abs/2603.08927 (2026-03-09)
32. Yan W.-J. et al. *CASME II: an improved spontaneous micro-expression database and the baseline evaluation.* PLoS ONE. doi:10.1371/journal.pone.0086041 (2014)
33. Porter S., ten Brinke L. *Reading between the lies: identifying concealed and falsified emotions in universal facial expressions.* Psychological Science. doi:10.1111/j.1467-9280.2008.02116.x (2008)
34. Burgoon J.K. *Microexpressions Are Not the Best Way to Catch a Liar.* Frontiers in Psychology. doi:10.3389/fpsyg.2018.01672 (2018)
35. Barrett L.F., Adolphs R., Marsella S. et al. *Emotional Expressions Reconsidered.* Psychological Science in the Public Interest. doi:10.1177/1529100619832930 (2019-07)
36. Abdelrahman A.A. et al. *L2CS-Net: Fine-Grained Gaze Estimation in Unconstrained Environments.* https://arxiv.org/abs/2203.03339 ; repo https://github.com/Ahmednull/L2CS-Net (2022)
37. Qin J., Zhang X., Sugano Y. *UniGaze: Towards Universal Gaze Estimation via Large-scale Pre-Training* (WACV 2026), repository (MG-NC-RAI-2.0 licence). https://arxiv.org/abs/2502.02307 , https://github.com/ut-vision/UniGaze (2025; repo 2026-03)
38. Ryan F. et al. *Gaze-LLE: Gaze Target Estimation via Large-Scale Learned Encoders* (CVPR 2025). https://arxiv.org/abs/2412.09586 (2024-12-12)
39. Gao A., Jayakumar S., Maniglia M. et al. *Don't look at the camera: Achieving perceived eye contact in remote video communication.* Journal of Vision 25(11):8. doi:10.1167/jov.25.11.8 ; preprint https://arxiv.org/abs/2404.17104 (2025-09)
40. Belopolsky A.V., Perdreau F. *How Well Does Webcam Eye Tracking Work "in the Wild"? A Large-Scale Validation of Chiasm and a Comparison with WebGazer.* https://arxiv.org/abs/2611.04946 (2026-11-03)
41. Kaduk T. et al. *Webcam eye tracking close to laboratory standards: Comparing a new webcam-based system and the EyeLink 1000.* Behavior Research Methods. doi:10.3758/s13428-023-02237-8 (2023-10-11)
42. Zhang C. *Deployment-Oriented Session-wise Meta-Calibration for Landmark-Based Webcam Gaze Tracking.* https://arxiv.org/abs/2603.12388 (2026-03-12)
43. Helou S. et al. *Automatic Classification of Screen Gaze and Dialogue in Doctor-Patient-Computer Interactions.* JMIR 23(5):e25218. doi:10.2196/25218 (2021-05-10)
44. Jelson A. et al. *Investigating the Effects of Simulated Eye Contact in Video Call Interviews.* CHI 2025. doi:10.1145/3706598.3713282 (2025-04-25)
45. Microsoft. *Windows Studio Effects overview.* https://learn.microsoft.com/en-us/windows/apps/develop/windows-integration/studio-effects (2026-05-04)
46. NVIDIA. *Broadcast App release highlights / FAQ* (Eye Contact). https://www.nvidia.com/en-us/geforce/broadcasting/broadcast-app/release-notes (2026)
47. Google. *MediaPipe Pose, Hand and Holistic Landmarker* documentation. https://ai.google.dev/edge/mediapipe/solutions/vision/holistic_landmarker (updated 2026-11-20)
48. Jiang T. et al. *RTMPose: Real-Time Multi-Person Pose Estimation based on MMPose.* https://arxiv.org/abs/2303.07399 (2023)
49. Jiang T., Xie X., Li Y. *RTMW: Real-Time Multi-Person 2D and 3D Whole-body Pose Estimation.* https://arxiv.org/abs/2407.08634 (2024-07-11)
50. Khirodkar R. et al. *Sapiens: Foundation for Human Vision Models;* repository LICENSE (CC BY-NC 4.0). https://arxiv.org/abs/2408.12569 , https://github.com/facebookresearch/sapiens (2024; repo 2026-05)
51. *Geometry-Aware Enhanced 6DRepNet for Single-RGB Head Pose Estimation* (reports 6DRepNet baseline MAE). Sensors. doi:10.3390/s26103266 (2026)
52. Müller P. et al. *MultiMediate '22: Backchannel Detection and Agreement Estimation in Group Interactions.* ACM MM 2022. https://arxiv.org/abs/2209.09578 (2022-09-20)
53. Amer A. et al. *Backchannel Detection and Agreement Estimation from Video with Transformer Networks.* https://arxiv.org/abs/2306.01656 (2023-06-02)
54. Liu C. et al. *Improving Medical Students' Awareness of Their Non-Verbal Communication through Automated Non-Verbal Behavior Feedback* (EQClinic). Frontiers in ICT. doi:10.3389/fict.2016.00011 (2016-06-20)
55. Wu K., Liu C., Calvo R.A. *Automatic Nonverbal Mimicry Detection and Analysis in Medical Video Consultations.* Int. J. Human–Computer Interaction. doi:10.1080/10447318.2020.1752474 (2020-05-07)
56. Google. *Gemini API: Video understanding.* https://aistudio.google.com/docs/video-understanding (accessed 2026-11-28)
57. AWS. *Amazon Nova 2: Multimodal understanding (video).* https://docs.aws.amazon.com/nova/latest/nova2-userguide/using-multimodal-models.html (current)
58. AWS. *Amazon Nova video understanding limitations.* https://docs.aws.amazon.com/nova/latest/userguide/prompting-vision-limitations.html (current)
59. AWS. *Bedrock model card: Nova 2 Lite.* https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html (current)
60. AWS. *Introducing Amazon Nova 2 Omni in Preview;* Amazon AGI, *Amazon Nova 2 technical report.* https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-nova-2-omni-preview , https://cdn.amazon.science/c5/3d/84514a224666b5be6de4b43ef4aa/nova-2-0-technical-report2.pdf (2025-12-02 / 2025-12)
61. AWS. *Bedrock model card: Qwen3 VL 235B A22B* (image and text input; no video). https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-qwen-qwen3-vl-235b-a22b.html (current)
62. Bai S. et al. (Qwen). *Qwen3-VL Technical Report.* https://arxiv.org/abs/2511.21631 (2025-11-26)
63. Qwen. *Qwen3.8-27B* model card (Apache-2.0; image and video understanding). https://huggingface.co/Qwen/Qwen3.8-27B (2026-08-05)
64. AWS. *Bedrock model card: TwelveLabs Pegasus v1.5.* https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-twelvelabs-pegasus-v1-5.html (launched 2026-10-08)
65. OpenAI. *File inputs* and *Responses API* documentation (text and image input; no video files). https://developers.openai.com/api/docs/guides/file-inputs (accessed 2026-11-28)
66. Zhang Z., Feng P. et al. *Vision-Language Models Mistake Head Orientation for Gaze Direction: Nonverbal Conversation Cues* (ACL 2026). https://arxiv.org/abs/2506.05412 (v4 2026-05-30)
67. Hong W. et al. *MotionBench* (CVPR 2025) and leaderboard. https://arxiv.org/abs/2501.02955 , https://motion-bench.github.io/ (leaderboard accessed 2026-11-28)
68. Guo et al. *T2SGrid: Temporal-to-Spatial Gridification for Video Temporal Grounding* (CVPR 2026). https://openaccess.thecvf.com/content/CVPR2026/papers/Guo_T2SGrid_Temporal-to-Spatial_Gridification_for_Video_Temporal_Grounding_CVPR_2026_paper.pdf (2026)
69. Li B., Gou C., Cai J. *REZE: Recognition-Based Zero-Shot Extraction for Video Temporal Grounding* (Charades-STA backbone table); Charades-STA leaderboard (secondary). https://arxiv.org/abs/2608.04480 (2026-08-05)
70. Hu H. et al. *EmoBench-M: Benchmarking Emotional Intelligence for Multimodal LLMs* (v4). https://arxiv.org/abs/2502.04424 (2026-04-27)
71. Zhang F., Cheng Z. et al. *MME-Emotion.* https://arxiv.org/abs/2508.09210 (2025-08-11)
72. Cheng Z. et al. *Emotion-LLaMA* (NeurIPS 2024). https://arxiv.org/abs/2406.11161 (2024-06-17)
73. Lian Z. et al. *AffectGPT.* https://arxiv.org/abs/2407.07653 (2024-07-10)
74. Zhao J., Wei X., Bo L. *R1-Omni.* https://arxiv.org/abs/2503.05379 (2025-03-07)
75. Secondary sources citing the AWS price list for Nova 2 Lite ($0.30 / $2.50 per 1M tokens, global): https://aws-bedrock-explorer.com/models/amazon/nova-2-lite-v1-0 , https://www.aitoolcrunch.com/for-developers/models/amazon-nova-2-lite/ (2026-11) — **UNVERIFIED** against the primary pricing page
76. AWS. *EC2 On-Demand price list, US East (N. Virginia), Linux* (c7i.2xlarge $0.357/h, g6.xlarge $0.8048/h). https://aws.amazon.com/ec2/pricing/on-demand/ (accessed 2026-11-28)
77. Pahl J., Rieger I. et al. *Female, white, 27? Bias Evaluation on Data and Algorithms for Affect Recognition in Faces.* FAccT 2022. doi:10.1145/3531146.3533159 (2022-06-20)
78. European Union. *Regulation (EU) 2024/1689 (AI Act), Recital 18.* https://artificialintelligenceact.eu/recital/18/ (official text, OJ 2024)
79. Dupré D. et al. *A performance comparison of eight commercially available automatic classifiers for facial affect recognition.* PLoS ONE. doi:10.1371/journal.pone.0231968 (2020)
