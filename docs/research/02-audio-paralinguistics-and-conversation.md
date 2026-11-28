# 02 — Audio: what the doctor said, how they said it, and conversation dynamics

**Researched: 2026-11-28** · Research agent 02 (audio / paralinguistics / conversation dynamics)

**Scope.** Late-2026 methods, models and AWS services to extract from one recorded mock tele-consultation (doctor webcam audio via browser/WebRTC/Opus, laptop mic, 5–20 min; patient = AI agent speaking via TTS with known script, transcript and timestamps): (a) a verbatim doctor transcript with accurate word timing, (b) observable prosodic/paralinguistic descriptors, (c) conversation dynamics — accurate enough to back rubric grades with timestamped evidence. Lens: observable, human-verifiable descriptors over inferred emotions. Visual (01), clinical frameworks (03), AWS depth (04), validation/regulation (05) and LLM-as-judge (06) are sibling reports. *(vendor)* = benchmark run by the vendor of a listed product; **UNVERIFIED** = not confirmed from a primary source.

---

## TL;DR

1. **Capture beats models.** Separate tracks (doctor mic + agent output) plus a client-side log of when each patient utterance was actually played or cut off remove diarization and make most dynamics metrics exact arithmetic. Remaining error sources: browser AGC/noise suppression/echo cancellation, Opus, echo leakage, clock offsets [31][35][37][38].
2. **Conversational ASR is much worse than headline WER.** On the HF Open ASR Leaderboard's private *conversational* sets the best systems reach ≈11.7–12.3% WER (Whisper-large-v3 15.7%) vs ≈2–4% on scripted speech [1]. Plan for ~10–15% WER on doctor speech before adaptation (estimate); attach the audio clip to every quoted piece of evidence.
3. **Leaderboard WER ignores "um/uh"** — both leaderboard and Whisper normalisers delete fillers [2]; Whisper itself omits them [11][17]. Verbatim-capable: Nemotron 3.5 Transcribe (open weights, verbatim by instruction) [20]; CrisperWhisper 2.0 (disfluency F1 87.8–93.5 *(vendor)*, weights non-commercial) [12]. Amazon Transcribe filler recall is undocumented (**UNVERIFIED**; AWS blog solutions imply fillers appear [10]).
4. **Use a dedicated forced aligner for timing.** Qwen3-ForcedAligner (Apache-2.0): 37.5 ms mean shift (English) vs 92.1 ms for WhisperX; 58.6 vs 227 ms on 300-s audio [14]. CrisperWhisper 2.0: 29.6 ms vs WhisperX 64.8 ms on TIMIT *(vendor)* [12]. Transcribe's timestamp precision is unpublished (**UNVERIFIED**).
5. **Amazon Transcribe = good managed baseline, not the most accurate:** ≈4.1% on Artificial Analysis' AA-WER index at $0.006/min [4][8]; absent from the HF board. Transcribe Medical costs 12.5× more, is en-US only, and ranked 21/21 on medical-term WER (4.28%) in a vendor benchmark [4][5][9].
6. **Prosody that survives video-conferencing:** mean F0 is unaffected and F0 variability least affected; intensity variation, HNR, L/H ratio and CPPS change significantly across platforms [31]; intensity and formants shift non-linearly with remote methods [32]. Use F0 (semitones, speaker-normalised), speech/articulation rate, pauses, and relative loudness only with AGC off; drop jitter/shimmer/HNR.
7. **Licences:** openSMILE/eGeMAPS is non-commercial [27]; parselmouth GPL-3.0, librosa ISC [29]; Silero VAD MIT; TEN VAD has "don't compete with Agora" terms [25][26].
8. **Audio LLMs cannot yet measure or localise paralinguistics:** best MMSU 77.7% (Gemini 2.5 Pro) vs ≈90% human [52][53]; best TAG-Bench temporal-grounding mIoU 31.2, Gemini 3.1 Pro 12.9/7.2 on ~17-min audio [55]; Gemini 2.5 Pro emitted timestamps past the end of a 23-min file [56].
9. **Emotion recognition: weak and legally risky.** Best 8-class macro-F1 on naturalistic speech is 0.43 [48]. The AI Act bans inferring emotions in workplace/education, but Recital 18 excludes "mere detection of … characteristics of a person's voice, such as a raised voice or whispering" unless used to infer emotions [65] — matching a descriptor-only design. Avoid Chime SDK voice tone analysis and Call Analytics' doctor sentiment.
10. **Audio cost is negligible:** self-hosted ASR + alignment + VAD + prosody ≈ $0.01–0.05 per 15-min recording; Transcribe $0.09; Call Analytics $0.45; Transcribe Medical $1.13 (§2.7) [4][69].

---

## 1. Options / comparison tables

### 1.1 ASR and word timing (doctor track)

"HF" = Open ASR Leaderboard v1.17.0 (26 Nov 2026): default average WER / private-conversational WER / AMI-Cleaned WER [1]. Prices us-east-1 on-demand.

| Option | What it gives | Accuracy evidence | License | Maturity | AWS | ~$/15 min |
|---|---|---|---|---|---|---|
| **Amazon Transcribe (batch)** | Words + start/end + confidence; channel ID; diarization ≤30; custom vocabulary; 100+ locales [3][7] | AA-WER v2.2 ≈4.1% [8]; read speech median 2.4% (native 0.9%, non-native 4.8%) [3]; timing from an alignment head, precision unpublished [3] | Managed; content used for service improvement unless opted out [3] | Card current 2026-05-26 | Native | 0.09 [4] |
| Transcribe Medical | + medical LM; en-US; batch only for primary-care specialties [5] | Medical-term WER 4.28% (21/21), WER 6.19% *(vendor)* [9] | Managed | Active | Native | 1.13 [4] |
| **Qwen3-ASR-1.7B + Qwen3-ForcedAligner-0.6B** | 30 languages + 22 dialects; aligner: word timestamps, ≤5 min/call, 11 languages [14] | HF 6.15 / 12.29 / 8.31; multilingual 5.94 [1]; aligner as TL;DR 4 (self-reported) [14] | Apache-2.0 | Jan 2026 | SageMaker async / ECS on g6 (L4) | ≈0.01 |
| **Nemotron 3.5 Transcribe 30B-A4B** | Speech LLM: verbatim (fillers, repetitions) or clean by instruction; context terms; speaker-attributed word timestamps; 40 languages; ≤1 h [20] | HF 6.13 / 13.01 / 7.78; long-form 10.52; multilingual 4.50 [1] | OpenMDW-1.1 | 28 Oct 2026 | 1× 80–96 GB GPU (p5.4xlarge; g7e) [20][70] | ≈0.05–0.15 (est.) |
| Parakeet-TDT-0.6B v2 (EN) / v3 (25 EU langs) | Transducer ASR, native word timestamps, ≤24 min/pass [18] | HF v2 6.93 / 13.70 / 9.09; v3 7.04 / 13.53 / 9.42; RTFx ≈6,100 [1]; filler behaviour undocumented | CC-BY-4.0 | Apr/Aug 2025 | g4dn/g6 | <0.01 |
| WhisperX (faster-whisper + wav2vec2 align + pyannote) | Whisper text; phoneme-aligned word times [15] | large-v3 HF 8.24 / 15.66 / 13.63 [1]; segmentation F1 76.7→59.0 in noise [11]; drops fillers [11][17]; hallucinated phrases in ≈1% of files [16] | BSD-2; Whisper MIT/Apache-2.0 | v3.8.6 May 2026 | g6/g5 | ≈0.01 |
| CrisperWhisper 2.0 (+ nyra aligner) | Verbatim tokens for fillers, cut-offs, laughter; timing confidence [12][13] | See TL;DR 3–4 *(vendor)*; v1 (Interspeech 2024): AMI verbatim WER 9.72 vs Whisper 16.82 [11] | Code MIT; **weights and aligner outputs non-commercial** [12][13] | 2.1.0, 2026 | g6/g5 | ≈0.01 + licence |
| Voxtral (Mistral) | Small 24B / Mini 3B on Bedrock; Mini Transcribe V2 API with diarization + word timestamps [21] | Small HF 7.44 / 15.46; Mini 8.32 / 16.24 [1] | 2507 weights Apache-2.0; Transcribe V2 is API-only; Bedrock Small "Legacy", EOL 2027-03-30 [21] | Jul 2025 / Feb 2026 | Bedrock or self-host; V2 API leaves AWS | API 0.045 |

Also considered: Canary-Qwen-2.5B (HF 6.92; more verbatim on repetitions; no timestamps) [19]; Cohere Transcribe (HF 6.72; no timestamps; "eager to transcribe even non-speech") [22].

### 1.2 Speaker attribution and voice activity detection

| Option | What it does | Accuracy evidence | License | Maturity | AWS |
|---|---|---|---|---|---|
| **Separate tracks + agent playback log** | Patient timing from agent log; doctor from VAD | Exact for patient; residual risk = echo leakage (§2.6) | — | — | Free |
| pyannote community-1 | Diarization + overlap | DER AMI-IHM 17.0, CALLHOME 26.7, DIHARD3 20.2 (premium precision-2: 12.9/16.6/14.7); 31 s per audio-hour on H100 [23] | CC-BY-4.0, gated; lib 4.1.1 (Nov 2026) | Sep 2025 | GPU/CPU |
| Streaming Sortformer v2 → Nemotron 3 Diarization | End-to-end diarization (≤4 / ≤8 speakers) | v2: CALLHOME 2-spk DER 6.57% (0.25 s collar); DIHARD3 18.91% (no collar) [24] | CC-BY-4.0 / OpenMDW-1.1 | Sep 2026 | GPU |
| Transcribe diarization | Labels ≤30 speakers | No DER published (**UNVERIFIED**) [3] | Managed | Active | Included |
| **Silero VAD v6.3** | Speech prob. per ~32 ms | Multi-domain ROC-AUC 0.97 (TEN 0.93, WebRTC 0.73); chunk accuracy v5 0.91 / TEN 0.87 / WebRTC 0.74; v6.3 detects 91% of 160–256 ms pauses (was 82%) *(vendor)* [25] | MIT | 23 Nov 2026 | CPU |
| TEN VAD | Low-latency VAD | Claims faster offsets than Silero *(vendor)* [26]; below Silero in [25] — sources conflict | Apache-2.0 + Agora conditions [26] | Jul 2025 | CPU |

### 1.3 Prosody / voice-quality extraction

| Tool | Measures | Evidence | License | Maturity |
|---|---|---|---|---|
| **Praat via parselmouth** | F0, intensity, HNR, jitter/shimmer, formants; syllable-nuclei speech rate | Automatic syllable counts correlate highly with human counts [30] | GPL-3.0 [29] | 0.4.7, Nov 2025 |
| librosa | pYIN F0, RMS, spectral | General-purpose | ISC [29] | 1.0.1, Nov 2026 |
| openSMILE (eGeMAPS v02) | 88 standard parameters (F0 semitones, loudness, perturbation, spectral) [28] | De-facto affective-computing set [28] | **Non-commercial research licence** [27] | 3.0.2 (2023); Python 2.6.0 (Jul 2025) |
| DisVoice | Prosody/phonation/articulation sets | Research code | MIT [29] | Last commit Feb 2025 |

All run on CPU (Lambda/Fargate/ECS). Robustness: §2.2.

### 1.4 Managed conversation analytics on AWS

| Service | Outputs | Constraints | Verdict | $/15 min |
|---|---|---|---|---|
| **Transcribe Call Analytics (post-call)** | Talk time, talk speed (WPM), interruptions with offsets per interrupter, non-talk time, per-turn loudness (0–100, normalised), sentiment (−5…+5), summary [6] | Two-channel only; ≤4 h (≤2 h above 8 kHz); many languages incl. de-DE [6][7] | Useful cross-check (doctor = AGENT); ignore sentiment | 0.45 (+0.036 summary) [4] |
| Chime SDK voice tone analysis | Positive/negative/neutral from "linguistic and tonal information", every 5 s over last 30 s [62] | Streaming via Voice Connector/media-insights pipeline; sibling PSTN Audio in maintenance since 29 Sep 2026 [62] | **Avoid** (voice-based affect, coarse) | — |
| HealthScribe / Connect Health ambient | Word-timed transcript, CLINICIAN/PATIENT roles, notes [63] | Documentation product | Not needed | 1.50 [4] |
| Bedrock Data Automation (audio) | Timestamped transcript, speaker/channel labels, summaries [64] | No prosody | Not needed | see 04 |

### 1.5 Emotion recognition and audio LLMs

| Model | Output type | Evidence | License | AWS |
|---|---|---|---|---|
| emotion2vec+ | 9 **emotion labels** [50] | Naturalistic SER ceiling: best macro-F1 0.43, attribute CCC 0.61 (IS2025) [48]; 0.357 (Odyssey 2024) [49] | "other" — check | Self-host |
| audeering wav2vec2 MSP-dim | Arousal/valence/dominance | — | CC-BY-NC-SA-4.0 [51] | Self-host |
| Qwen3-Omni-30B-A3B (Instruct/Captioner) | Free-text descriptors and/or emotions | MMSU 69.0, MMAU 77.5 [53] | Apache-2.0 | Self-host (large GPU) |
| Step-Audio 2 mini | Descriptors incl. pitch/rhythm/speed | 50 clips/attribute: pitch 82, rhythm 68, speed 74 (full model 82/86/88; GPT-4o Audio 40/60/58) *(vendor)* [54] | Apache-2.0 [61] | Self-host |
| Other open: Kimi-Audio (MIT), Audio Flamingo 3 (non-commercial), FireRedAudio (Apache-2.0) | Audio QA / timestamped captions | Kimi MMSU 59.3 [52]; FireRedAudio best TAG-Bench 31.2 mIoU [55] | as listed [61] | Self-host |
| Gemini 2.5/3.1 Pro; GPT-4o audio | Audio QA | MMSU 77.7 / 56.4 [53]; Gemini 3.1 Pro long-audio grounding 12.9/7.2 mIoU [55]; drift [56] | Proprietary | **Not on AWS** |
| Amazon Nova 2 Omni | Text/image/video/audio in | MMAU 75.3 (self-reported) [58] | Proprietary | Preview (secondary [72]); Nova 2 Lite has no audio input [59] |
| Amazon Nova 2 / 2.5 Sonic | Speech-to-speech; user ASR, barge-in events, "final transcription" of what was actually spoken [59] | — | Proprietary | Bedrock stream — a *patient engine*, not a judge |
| Qwen3.5-Omni | Omni model, timestamped captions [60] | Tech report Apr 2026 | API only (no HF weights found) | Not on AWS |

---

## 2. Details

### 2.1 What the doctor said (ASR)

**Accuracy.** The Open ASR Leaderboard added private scripted vs conversational sets to counter over-fitting; the gap is ~4× (e.g. Qwen3-ASR-1.7B 2.87% vs 12.29%) [1]. Private-conversational WER spans 11.7–21.3% across 70 entries. Among open weights from established labs: Qwen3-ASR-1.7B 12.3%, Nemotron 3.5 Transcribe 13.0%, Cohere 13.4%, Parakeet v3/v2 13.5/13.7%, Whisper-large-v3 15.7%; newer open entries (oruk, Musci, Salesforce SOV-Transcribe-1) score ≈12.2–12.3% but are less vetted, and top entries (yoob, Zoom, ishiki "ensemble") are proprietary or unvetted [1]. Transcribe's AA-WER (≈4.1%; AgentTalk 50%, VoxPopuli 25%, Earnings-22 25%) was extracted from a dynamic page — treat as approximate [8].

**Medical vocabulary.** No independent 2026 comparison of medical-term accuracy across Transcribe and open models was found; the vendor result in [9] is a warning, not proof. trainr knows the scenario's drugs/conditions in advance: inject them as Transcribe custom vocabulary or Nemotron context terms [3][20] (Nemotron warns context can also bias toward wrong terms [20]).

**Fillers.** Because WER scoring strips fillers [2], filler capture must be tested directly. Whisper omits fillers and merges them into neighbouring words [11][17]; Nemotron 3.5 has a documented verbatim prompt [20]; Canary-Qwen leans verbatim on repetitions [19]; Parakeet and Qwen3-ASR document nothing (**UNVERIFIED**).

**Timing.** Cross-paper numbers use different references (MFA pseudo-labels vs human, read vs conversational), but two independent sources agree that dedicated aligners beat WhisperX's wav2vec2 alignment, and WhisperX degrades badly on long inputs (2.7 s average shift across languages on 300-s audio) [12][14]. Chunk at pauses ≤5 min for Qwen3-ForcedAligner [14]. ±50 ms boundaries are ample for ≥250 ms pause and latency metrics (opinion).

**Hallucination.** Whisper hallucinated phrases in ≈1% of transcriptions, 38% of them harmful, mostly around long non-vocal stretches [16]. Gate decoding with VAD and never quote words outside detected speech.

**Languages.** Transcribe 113 locales (Medical en-US only) [5][7]; Parakeet v3 25 EU; Qwen3-ASR 30 + dialects; Nemotron 3.5 40 [14][18][20]. Multilingual HF error rate (8 languages): Nemotron 4.50, Qwen3-ASR 5.94, Whisper-large-v3 7.76 [1].

**If only a mixed track exists**, generic diarization adds 7–27% DER [23][24]. Since the patient's TTS waveform and text are known, cross-correlate them against the mix to label patient speech, attribute the rest to the doctor, and run overlap detection only where both are active (design suggestion, not benchmarked).

### 2.2 How they said it: prosody under WebRTC conditions

**Compute per inter-pausal unit and per turn, with timestamps:** F0 median and SD in semitones re the speaker's own median (monotony); speech rate (wpm incl. pauses) and articulation rate (syllables per phonation second, via syllable nuclei [30] or ASR words); silent pauses ≥ a fixed, documented threshold (e.g. 250 ms); filled-pause rate (needs verbatim ASR); intensity in dB re the speaker's session median, with sustained positive deviations as "raised voice" episodes. These are exactly the "characteristics of a person's voice" Recital 18 treats as detection, not emotion recognition [65].

**Evidence on robustness.** Across six video-conferencing platforms, transmission changed every measure except mean F0 (F0 SD/range, SPL variation, HNR, L/H ratio, CPPS, RFF); F0 measures were least affected, Teams least and "Zoom with enhancements" most [31]. Remote methods leave F0 reliable but shift intensity and formants non-linearly, and Zoom files drift in time on long sessions [32]; devices/software systematically shift frequency, duration and noise measures [33][34]. Absolute loudness from an uncalibrated laptop mic is meaningless; relative loudness is compressed by AGC.

**Browser facts.** Apps can disable echo cancellation, AGC and noise suppression via constraints [35]; Chrome applies AGC by default (secondary [36]); WebRTC mandates Opus, recommends endpoint AEC and allows DTX [37]; packet-loss concealment inserts synthetic samples, counted by `concealedSamples` [38]. Record the doctor at the client (pre-network), log `getSettings()` and WebRTC stats per session.

**Normalisation.** Within-speaker semitones/z-scores for episodes; absolute values (wpm, pause length) only for feedback text. Never absolute F0 thresholds — they encode sex differences, and patients' expectations of voice are gender-dependent [42].

### 2.3 Perceived vocal qualities: what the evidence supports

- **Tone predicts outcomes.** Ratings of surgeons' 10-s clips: higher dominance (OR 2.74, 95% CI 1.16–6.43) and lower concern/anxiety (OR 0.46, 0.21–1.01) identified surgeons with malpractice claims [39]. Affect ratings of physicians' content-filtered voice correlated with patient satisfaction and adherence [40].
- **Acoustic correlates exist but are indirect.** Oncology providers slowed down (all but one) and mostly lowered pitch for bad news; listeners rated these filtered samples as more caring and sympathetic [41]. Psychotherapy: prosodic "utterance genres" classified high/low empathy sessions with 71% accuracy, steady tone and volume going with high empathy [44]; intensity entrainment mattered more than pitch or rate [45]; therapist–standardised-patient F0 synchrony r = .80 (high empathy) vs .36 (low) [43]. Words outperform prosody: transcript-based empathy prediction r = 0.65 [46]. Brief-voice impressions reduce to trust/valence and dominance axes driven by combined acoustics [47].
- **No validated off-the-shelf "perceived warmth/empathy from voice" model for clinical speech was found** (search result, not proof of absence). Any such mapping must be calibrated on trainr data against experts (05) and checked for sex/accent bias [42].
- **TTS caveat:** synchrony/entrainment findings [43][45] assume two adapting humans; a non-adapting TTS patient largely voids them.

### 2.4 SER and audio LLMs: descriptors vs emotion labels, and localisation

- **SER ceiling.** On MSP-Podcast, 93 teams (2025) reached 0.43 macro-F1 over 8 classes (baseline 0.33) and 0.61 mean CCC for arousal/valence/dominance [48]. Emotion labels on the doctor would be inaccurate and, in education/workplace settings, presumptively prohibited (Art. 5(1)(f), medical/safety exception) [65] — legal analysis belongs to 05.
- **Paralinguistic perception.** MMSU: best original-paper model 60.7% vs ≈90% human, phonology perception ≤53.6% [52]; later Gemini 2.5 Pro 77.7%, Qwen3-Omni 69.0%, GPT-4o-Audio 56.4% [53]. On Step-Audio 2's own 50-clip-per-attribute set, GPT-4o Audio judged pitch correctly 40% and speed 58%, Qwen-Omni (2.5) 32%/50% [54]. EchoMind: all 12 tested models struggle with highly expressive vocal cues [57].
- **Localisation.** TAG-Bench (1,750 queries, 7 s–20 min): best mIoU 31.2, 9/21 systems below 5, best mean midpoint error 34 s, all models under-count repeated events [55]. Gemini 2.5 Pro showed timestamp drift and hallucination on a 23-min file [56]. **An audio LLM must never be the source of a timestamp or number in trainr's evidence**; at most it describes a clip whose boundaries came from VAD/ASR.

### 2.5 Conversation dynamics (deterministic from logs + VAD + word timestamps)

| Metric | Proposed definition | Notes |
|---|---|---|
| Talk-time share | Doctor speech s / total speech s | Call Analytics equivalent: TalkTime [6] |
| Turn length / monologue | Doctor speech until patient takes floor; flag > calibrated threshold | Calibrate on expert data |
| Response latency | Doctor onset − end of patient utterance *as played at the client* (negative = overlap) | Correct for network delay (RTT/2 + jitter buffer) [38]; human conversation minimises gaps and overlaps, with language means within 250 ms of the cross-language mean [68] |
| Interruption | Doctor onset during patient playback ≥ X ms *and* patient utterance truncated (barge-in event [59]) | Separate backchannels (short "mm-hm", patient continues); agent barge-in sensitivity shifts this metric |
| Time to first interruption | From patient's first concern turn to first interruption | Real clinicians: median 11 s (IQR 7–22) [66] |
| Silence after emotional cue | Gap after scripted cue utterance + whether the next doctor turn addresses it (VR-CoDES-style [73]) | "Connectional" silences >2 s co-occur with balanced turns and short vocalisations, not pitch/volume patterns [67] |
| Rate, pauses, fillers | §2.2 | Fillers need verbatim ASR |
| Open vs closed questions | Transcript classification | Not acoustic; validate vs human coding (06) |

Call Analytics computes several of these [6], but only trainr's logs know exact patient timing, truncation points and cue positions.

### 2.6 VAD, echo and crosstalk

Silero VAD v6.3 is the best-documented permissive option [25]; TEN VAD's claims conflict with Silero's table and its licence is restrictive [25][26]; WebRTC's GMM VAD is clearly worse [25]. VAD still misses short pauses (v6.3 finds 62% of 96–128 ms pauses) [25], so pause metrics should start at ≥200–250 ms. The main crosstalk risk is patient TTS leaking from laptop speakers into the doctor mic: false doctor speech, false interruptions, ASR ghost words (RFC 7874 only recommends AEC) [37]. Mitigation (opinion): require headphones, then disable AEC/AGC/NS [35]; otherwise flag doctor-track segments explained by the known TTS reference (cross-correlation/coherence) and exclude them from VAD and ASR.

### 2.7 Running on AWS and cost (15-min recording; us-east-1 on-demand)

- **Managed:** Transcribe batch $0.006/min → $0.09; Call Analytics $0.03/min (first 250k min/month) → $0.45; Medical $0.075/min → $1.13; HealthScribe $0.10/min → $1.50 [4].
- **Self-hosted:** SageMaker async inference scales to zero [71]; ml.g6.xlarge $1.13/h, ml.c7i.xlarge $0.21/h; EC2 g7e.2xlarge $3.36/h, p5.4xlarge $6.88/h [69][70]. *Estimates:* ≤2B ASR + alignment + VAD ≈ 30–90 s GPU → $0.01–0.03; prosody on CPU → <$0.01; a 30B speech LLM (Nemotron 3.5, Qwen3-Omni) 1–2 min → $0.06–0.23. One ml.g6.xlarge warm 24×7 ≈ $811/month, i.e. break-even with Transcribe at ≈9,000 recordings/month.
- **Orchestration (opinion):** S3 → Step Functions → Fargate/Lambda (ffmpeg → 16 kHz mono WAV, VAD, prosody) → SageMaker async GPU (ASR + alignment) → Lambda (metrics) → Bedrock judge (06).

---

## 3. Risks, caveats, open questions

- **Benchmark validity.** Leaderboards use non-medical, mostly non-WebRTC audio and exclude fillers by design [2]; several 2026 leaders are vendor-submitted; vendor benchmarks [9][12][25][26][54] may favour their authors. Only a trainr test set (doctor tracks with verbatim human transcripts and word boundaries) can settle model choice.
- **Fairness.** ASR errors rise for non-native speakers (Transcribe read speech 4.8% vs 0.9%) [3]; "clarity"/"fluency" scores built on ASR confidence, WER or filler counts will penalise accents. Voice expectations differ by physician sex [42].
- **Capture variability.** AGC/NS/AEC state, Bluetooth headsets, Opus bitrate and packet loss change features between sessions [31][32][38]; unlogged, they make longitudinal loudness/F0 comparisons unsafe.
- **Clocks.** Server-side recordings drift and include network delay [32][38]; compute latency/interruptions on the doctor-client timeline.
- **Licensing traps:** openSMILE, CrisperWhisper/nyra aligner (incl. outputs), Audio Flamingo 3, audeering MSP models, TEN VAD, gated pyannote [12][13][26][27][51][61]; GPL-3.0 parselmouth in a hosted service (confirm with counsel). Models trained on MSP-Podcast may inherit dataset licence limits (**UNVERIFIED**).
- **Legal grey zone:** turning descriptors into an "empathy/warmth" score could be read as inferring emotions (Art. 3(39), 5(1)(f)) — 05 should rule on wording [65].
- **Open questions:** filler recall of Transcribe, Parakeet, Qwen3-ASR; Transcribe timestamp error; which descriptors predict trainr's expert ratings; how the agent's barge-in policy biases interruption metrics; Nova 2 Omni GA status [58][72].

---

## 4. Recommendations for trainr (opinion)

1. **Engineer capture first (highest impact, no model cost).** Separate tracks; record the doctor mic at the client; log per patient utterance the text, actual playback start/stop, truncation point and barge-in events (Nova Sonic-style events [59] or equivalent); ask for headphones and then disable AEC/NS/AGC; log `getSettings()` and WebRTC stats [35][38]. This removes diarization, most echo and loudness invalidity, and makes dynamics exact.
2. **ASR: run a short bake-off on 30–60 real trainr doctor tracks** with human verbatim transcripts and word boundaries; score unnormalised WER, scenario-term recall, filler F1, boundary error and hallucinations outside VAD speech. Ranking going in:
   1. **Qwen3-ASR-1.7B + Qwen3-ForcedAligner** — best established open conversational WER, permissive licence, best-documented aligner [1][14].
   2. **Nemotron 3.5 Transcribe** — the only open-weight option with explicit verbatim mode + context terms + timestamps [20]; heavier GPU.
   3. **Amazon Transcribe batch + custom vocabulary** — simplest managed baseline at $0.09 [4][8]; keep as fallback and cross-check.
   4. Parakeet-TDT + NeMo forced aligner — cheapest/fastest, probably non-verbatim [18].
   5. WhisperX — mature, but drops fillers, weaker timing, hallucinations [11][14][16].
   6. CrisperWhisper 2.0 Pro — only if verbatim accuracy proves decisive and a commercial licence is affordable [12].
   Avoid Transcribe Medical (12.5× price, en-US only, weak result in [9]).
3. **Prosody: parselmouth (Praat) + Silero VAD v6.3**, per inter-pausal unit, within-speaker normalised; skip jitter/shimmer/HNR; no openSMILE without a commercial licence [25][27][29][31].
4. **Conversation dynamics in-house** from logs + VAD + word timestamps (§2.5); optionally run Call Analytics on a stereo export during validation as an independent check, discarding sentiment [6].
5. **Do not use** SER on the doctor, Chime voice tone analysis, Call Analytics doctor sentiment, or audio-LLM timestamps [48][55][62][65]. If an audio LLM is used (e.g. self-hosted Qwen3-Omni, Apache-2.0), restrict it to describing pre-cut clips with a closed vocabulary of observable properties and validate it against the deterministic features [53][54].
6. **Map descriptors to grades only via calibration on expert-rated trainr data** (05), with sex/accent bias checks; present each piece of evidence as timestamp + transcript span + measured value + audio clip so a human can verify it in seconds.

---

## 5. References

All accessed 2026-11-28; "n.d." = no publication date on the page.

1. Hugging Face (hf-audio). *Open ASR Leaderboard* v1.17.0. https://huggingface.co/spaces/hf-audio/open_asr_leaderboard — updated 2026-11-26.
2. Hugging Face, *open_asr_leaderboard/normalizer/normalizer.py*; OpenAI, *whisper/normalizers/english.py* (filler `ignore_patterns`). https://github.com/huggingface/open_asr_leaderboard · https://github.com/openai/whisper — n.d.
3. AWS. *AWS AI Service Card: Amazon Transcribe*. https://docs.aws.amazon.com/ai/responsible-ai/transcribe-speech-recognition/overview.html — current as of 2026-05-26.
4. AWS. *Amazon Transcribe Pricing* and public price list (us-east-1). https://aws.amazon.com/transcribe/pricing/ — n.d.
5. AWS. *Amazon Transcribe Medical*. https://docs.aws.amazon.com/transcribe/latest/dg/transcribe-medical.html — n.d.
6. AWS. *Analyzing call center audio with Call Analytics*; *Post-call analytics*; *Post-call analytics output*. https://docs.aws.amazon.com/transcribe/latest/dg/call-analytics.html (+ call-analytics-batch.html, tca-output-batch.html) — n.d.
7. AWS. *Supported languages and language-specific features*. https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html — n.d.
8. Artificial Analysis. *Speech to Text leaderboard (AA-WER Index v2.2)*. https://artificialanalysis.ai/speech-to-text — live page.
9. Omi Health *(vendor)*. *Medical speech benchmark, October 2026*. https://omi.health/benchmark — Oct 2026.
10. AWS Machine Learning Blog. *Improve public speaking skills using a generative AI-based virtual assistant with Amazon Bedrock*. https://aws.amazon.com/blogs/machine-learning/improve-public-speaking-skills-using-a-generative-ai-based-virtual-assistant-with-amazon-bedrock/ — date not captured.
11. Wagner L., Thallinger B., Zusag M. *CrisperWhisper: Accurate Timestamps on Verbatim Speech Transcriptions*. Interspeech 2024. https://arxiv.org/abs/2408.16589 — Aug 2024.
12. nyra health. *CrisperWhisper 2.0* README and Nyra Verbatim Speech Benchmark (paper arXiv:2607.18934). https://github.com/nyrahealth/CrisperWhisper — 2026.
13. nyra health. *nyra-forced-aligner* README and licence (arXiv:2610.22583). https://github.com/nyrahealth/nyra-forced-aligner — 2026.
14. Qwen Team. *Qwen3-ASR Technical Report*, arXiv:2601.21337; model cards Qwen3-ASR-1.7B and Qwen3-ForcedAligner-0.6B. https://arxiv.org/abs/2601.21337 — Jan 2026.
15. Bain M. et al. *WhisperX* (Interspeech 2023, arXiv:2303.00747); releases v3.8.6 (2026-05-25). https://github.com/m-bain/whisperX
16. Koenecke A. et al. *Careless Whisper: Speech-to-Text Hallucination Harms*. FAccT 2024. https://arxiv.org/abs/2402.08021 — 2024.
17. *WhisperD: Dementia Speech Recognition and Filler Word Detection with Whisper*. arXiv:2505.21551. https://arxiv.org/abs/2505.21551 — May 2025.
18. NVIDIA. *parakeet-tdt-0.6b-v2* / *-v3* model cards (tech report arXiv:2509.14128). https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3 — Apr/Aug 2025.
19. NVIDIA. *canary-qwen-2.5b* model card. https://huggingface.co/nvidia/canary-qwen-2.5b — Jun 2025.
20. NVIDIA. *Nemotron 3.5 Transcribe* research page and model card. https://research.nvidia.com/labs/nemotron/NVIDIA-Nemotron-3.5-Transcribe/ · https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B — 2026-10-28.
21. Mistral AI. *Voxtral transcribes at the speed of sound* (Voxtral Transcribe 2); AWS, *Bedrock model card: Voxtral Small 24B 2507*. https://mistral.ai/news/voxtral-transcribe-2/ · https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-mistral-ai-voxtral-small-24b-2507.html — 2026-02-04 / n.d.
22. Cohere Labs. *cohere-transcribe-03-2026* model card. https://huggingface.co/CohereLabs/cohere-transcribe-03-2026 — Mar 2026.
23. pyannote. *pyannote.audio* README (benchmark 2025-09), release 4.1.1; *speaker-diarization-community-1*. https://github.com/pyannote/pyannote-audio — 2026-11-19.
24. NVIDIA. *diar_streaming_sortformer_4spk-v2* and *Nemotron-3-Diarization* model cards (arXiv:2611.12246). https://huggingface.co/nvidia/Nemotron-3-Diarization — 2026-09-23.
25. Silero. *silero-vad* release v6.3 and *Quality Metrics* wiki. https://github.com/snakers4/silero-vad — 2026-11-23.
26. Agora/TEN. *ten-vad* README and LICENSE. https://github.com/TEN-framework/ten-vad — 2025-07-11.
27. audEERING. *openSMILE* LICENSE (audEERING Research License) and releases. https://github.com/audeering/opensmile — v3.0.2 2023-10-19.
28. Eyben F. et al. *The Geneva Minimalistic Acoustic Parameter Set (GeMAPS) for Voice Research and Affective Computing*. IEEE TAC 7(2), 2016. https://doi.org/10.1109/TAFFC.2015.2457417
29. *Parselmouth* (GPL-3.0, v0.4.7 2025-11-27); *librosa* (ISC, 1.0.1 2026-11-12); *DisVoice* (MIT). https://github.com/YannickJadoul/Parselmouth · https://github.com/librosa/librosa · https://github.com/jcvasquezc/DisVoice
30. de Jong N.H., Wempe T. *Praat script to detect syllable nuclei and measure speech rate automatically*. Behav. Res. Methods 41(2), 2009. https://doi.org/10.3758/BRM.41.2.385
31. Weerathunge H.R. et al. *Accuracy of Acoustic Measures of Voice via Telepractice Videoconferencing Platforms*. JSLHR 64(7), 2021. https://doi.org/10.1044/2021_JSLHR-20-00625
32. Zhang C., Jepson K., Chuang Y.-Y. *Investigating differences in lab-quality and remote recording methods with dynamic acoustic measures*. Laboratory Phonology, 2024. https://doi.org/10.16995/labphon.10492
33. Sanker C. et al. *(Don't) try this at home! The effects of recording devices and software on phonetic analysis*. Language 97(4), 2021. https://doi.org/10.1353/lan.2021.0075
34. Freeman V., De Decker P. *Remote sociophonetic data collection: Vowels and nasalization over video conferencing apps*. JASA 149(2), 2021. https://doi.org/10.1121/10.0003529
35. W3C. *Media Capture and Streams* (Editor's Draft). https://w3c.github.io/mediacapture-main/ — n.d.
36. Pipe *(secondary)*. *getUserMedia() Audio Constraints*. https://blog.addpipe.com/getusermedia-audio-constraints/ — n.d.
37. Valin J.-M., Bran C. *RFC 7874: WebRTC Audio Codec and Processing Requirements*. IETF. https://www.rfc-editor.org/rfc/rfc7874 — May 2016.
38. W3C. *Identifiers for WebRTC's Statistics API*. https://w3c.github.io/webrtc-stats/ — n.d.
39. Ambady N. et al. *Surgeons' tone of voice: a clue to malpractice history*. Surgery 132(1), 2002. https://doi.org/10.1067/msy.2002.124733
40. Haskard K.B. et al. *The Provider's Voice: Patient Satisfaction and the Content-filtered Speech of Nurses and Physicians in Primary Medical Care*. J. Nonverbal Behav. 32, 2008. https://doi.org/10.1007/s10919-007-0038-2
41. McHenry M. et al. *Voice analysis during bad news discussion in oncology*. Support. Care Cancer, 2012. https://doi.org/10.1007/s00520-011-1187-8
42. Mast M.S. et al. *Physician gender affects how physician nonverbal behavior is related to patient satisfaction*. Med. Care, 2008. https://doi.org/10.1097/MLR.0b013e31817e1877
43. Imel Z.E. et al. *The association of therapist empathy and synchrony in vocally encoded arousal*. J. Couns. Psychol., 2014. https://doi.org/10.1037/a0034943
44. Tao D. et al. *Characterizing Therapist's Speaking Style in Relation to Empathy in Psychotherapy*. Interspeech 2022. https://arxiv.org/abs/2203.13127
45. Tao D. et al. *A Study on Prosodic Entrainment in Relation to Therapist Empathy in Counseling Conversation*. Interspeech 2023. https://arxiv.org/abs/2310.14181
46. Xiao B. et al. *"Rate My Therapist": Automated Detection of Empathy in Drug and Alcohol Counseling via Speech and Language Processing*. PLoS ONE, 2015. https://doi.org/10.1371/journal.pone.0143055
47. McAleer P., Todorov A., Belin P. *How do you say 'hello'? Personality impressions from brief novel voices*. PLoS ONE, 2014. https://doi.org/10.1371/journal.pone.0090779
48. Naini et al. *The Interspeech 2025 Challenge on Speech Emotion Recognition in Naturalistic Conditions*. Interspeech 2025. https://www.isca-archive.org/interspeech_2025/naini25_interspeech.pdf — Aug 2025.
49. Goncalves et al. *Odyssey 2024 – Speech Emotion Recognition Challenge: Dataset, Baseline Framework, and Results*. https://www.isca-archive.org/odyssey_2024/goncalves24_odyssey.pdf — Jun 2024.
50. Ma Z. et al. *emotion2vec*. Findings of ACL 2024. https://doi.org/10.18653/v1/2024.findings-acl.931 ; emotion2vec+ models https://huggingface.co/emotion2vec
51. audEERING. *wav2vec2-large-robust-12-ft-emotion-msp-dim* model card. https://huggingface.co/audeering/wav2vec2-large-robust-12-ft-emotion-msp-dim — n.d.
52. Wang D. et al. *MMSU: A Massive Multi-task Spoken Language Understanding and Reasoning Benchmark*. ICLR 2026. https://arxiv.org/abs/2506.04779 — v3 Mar 2026.
53. Qwen Team. *Qwen3-Omni Technical Report*. https://arxiv.org/abs/2509.17765 — Sep 2025.
54. StepFun. *Step-Audio 2 Technical Report* (StepEval-Audio-Paralinguistic). https://arxiv.org/abs/2507.16632 — Jul 2025.
55. Dai Y. et al. *TAG-Bench: Benchmarking Temporal Audio Grounding in Large Audio Language Models*. https://arxiv.org/abs/2609.01542 — Sep 2026.
56. Shao M. et al. *Listening with Time: Precise Temporal Awareness for Long-Form Audio Understanding*. https://arxiv.org/abs/2604.22245 — Apr 2026.
57. Zhou L. et al. *EchoMind: An Interrelated Multi-level Benchmark for Evaluating Empathetic Speech Language Models*. ICLR 2026. https://arxiv.org/abs/2510.22758
58. Amazon AGI. *Amazon Nova 2: Multimodal Reasoning and Generation Models — Technical Report and Model Card*. https://cdn.amazon.science/c5/3d/84514a224666b5be6de4b43ef4aa/nova-2-0-technical-report2.pdf — Dec 2025.
59. AWS. Bedrock model cards *Nova 2 Lite*, *Nova 2.5 Sonic* (launched 2026-10-05); *Handling output events with the bidirectional API* (Nova 2 Sonic). https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-5-sonic.html · https://docs.aws.amazon.com/nova/latest/nova2-userguide/sonic-output-events.html — n.d.
60. Qwen Team. *Qwen3.5-Omni Technical Report*. https://arxiv.org/abs/2604.15804 — Apr 2026.
61. Model cards/licences: NVIDIA *audio-flamingo-3* (OneWay Noncommercial); Moonshot *Kimi-Audio-7B-Instruct* (MIT); StepFun *Step-Audio-2-mini* (Apache-2.0); FireRedTeam *FireRedAudio* (Apache-2.0, arXiv:2608.24168). https://huggingface.co/nvidia/audio-flamingo-3 · https://huggingface.co/FireRedTeam/FireRedAudio — 2025–2026.
62. AWS. *Using Amazon Chime SDK voice analytics*; *Sample voice tone analysis workflow*; *Amazon Chime SDK SIP media applications availability change*. https://docs.aws.amazon.com/chime-sdk/latest/dg/voice-analytics.html · https://docs.aws.amazon.com/chime-sdk/latest/dg/va-tone-flow.html · https://docs.aws.amazon.com/chime-sdk/latest/ag/sip-applications-maintenance-mode.html — n.d.
63. AWS. *AWS HealthScribe*; *Amazon Connect Health – Storage and outputs*. https://docs.aws.amazon.com/transcribe/latest/dg/health-scribe.html · https://docs.aws.amazon.com/connecthealth/latest/userguide/al-outputs.html — n.d.
64. AWS. *Bedrock Data Automation – Audio*. https://docs.aws.amazon.com/bedrock/latest/userguide/audio-processing.html — n.d.
65. Regulation (EU) 2024/1689 (AI Act), Recital 18, Art. 3(39), Art. 5(1)(f), OJ text as reproduced by the AI Act Explorer. https://artificialintelligenceact.eu/recital/18/ · https://artificialintelligenceact.eu/article/5/ — OJ 2024-07-12.
66. Singh Ospina N. et al. *Eliciting the Patient's Agenda — Secondary Analysis of Recorded Clinical Encounters*. J. Gen. Intern. Med., 2019. https://doi.org/10.1007/s11606-018-4540-5
67. Bartels J. et al. *Eloquent silences: A musical and lexical analysis of conversation between oncologists and their patients*. Patient Educ. Couns., 2016. https://doi.org/10.1016/j.pec.2016.04.009
68. Stivers T. et al. *Universals and cultural variation in turn-taking in conversation*. PNAS 106(26), 2009. https://doi.org/10.1073/pnas.0903616106
69. AWS. Public price lists, EC2 on-demand (Linux) and SageMaker hosting/async (us-east-1). https://aws.amazon.com/ec2/pricing/on-demand/ · https://aws.amazon.com/sagemaker/ai/pricing/ — n.d.
70. AWS. *Amazon EKS – NVIDIA MIG device management* (g7e = RTX PRO 6000 Blackwell). https://docs.aws.amazon.com/eks/latest/userguide/device-management-nvidia-mig.html — n.d.
71. AWS. *Autoscale an asynchronous endpoint* (scale to zero). https://docs.aws.amazon.com/sagemaker/latest/dg/async-inference-autoscale.html — n.d.
72. innFactory *(secondary)*. *Amazon Titan & Nova* (Nova 2 Pro/Omni in preview). https://innfactory.ai/en/ai-models/amazon-titan/ — n.d.
73. Zimmermann C. et al. *Coding patient emotional cues and concerns in medical consultations: the Verona coding definitions of emotional sequences (VR-CoDES)*. Patient Educ. Couns., 2011. https://doi.org/10.1016/j.pec.2010.03.017
