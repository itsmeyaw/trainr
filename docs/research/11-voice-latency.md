# 11 — Patient response latency: from 3.2 s towards under one second

**Researched: 2026-11-28** · **Implemented: 2026-11-28**: steps 0–3 of §8 apart from the switch to `gpt-6-luna`; see §11.

**Scope.** This note covers four questions about the live patient (ADR-0009):

- how long the patient takes to start answering after the student stops speaking;
- where that time goes;
- what brings the first sound the student hears under 1 s;
- whether the reply should feel instant, and how to get closer.

The fixes use only providers already in the stack: LiveKit Cloud and Agents (including LiveKit Inference), ElevenLabs, OpenAI and AWS Bedrock. The Simli avatar is out of scope; the patient is a voice and a portrait.

Versions: livekit-agents and its plugins 1.9.0, livekit-client 2.25.0, openai 3.60.0, aiobotocore 3.10.0.

The evidence comes from three kinds of source:

- the installed source code;
- vendor documentation;
- measurements made on 2026-11-28. These are this repo's Sessions with their Postgres turn metrics, plus small benchmarks run from the development Mac in Germany. The benchmarks made about 50 ElevenLabs, 48 Bedrock, 24 OpenAI and 6 LiveKit Inference calls; §9 gives the methods.

Labels: **UNVERIFIED** means not confirmed by a primary source or a measurement. "Estimate" means arithmetic on measured medians. "Opinion" means my recommendation.

---

## TL;DR

1. **As heard, the patient starts a median 3.2 s after the student's last word.** The range is 1.96–4.04 s over 18 turns of 4 Sessions, measured on the student-side recording. The agent's own metric says 2.66 s. ADR-0009's 2.1 s came from a synthetic-voice smoke test.

   Human evidence (§7):
   - In conversation the most common gap is 0–200 ms [47].
   - Listeners judge an answer as reluctant once the gap passes 700–800 ms [50][51].
   - Depressed patients answer more slowly: ≈0.7–1.1 s on average [59][60].

   A realistic target for this patient (opinion): routine answers at a median of ≈0.7–1.0 s, 90% within 1.2 s, and never more than 2 s of silence. Longer pauses belong only before hard disclosures. "Instant" would be out of character.
2. **Where it goes (agent medians, 28 turns):**
   - 1.12 s until the final transcript, which also ends the turn;
   - 1.09 s more to the first LLM token;
   - 0.21 s to the first full sentence;
   - 0.17 s to the first TTS audio;
   - about 0.5 s more until the student hears it.
3. **The two biggest items are plumbing, not models.**
   - The LiveKit Bedrock plugin opens a new HTTPS connection on every request [11]. One reused client with a 120 s keep-alive cut the time to first token from 1,045 to 716 ms (measured).
   - Each step of the end of turn is fast in isolation. The hosted turn detector answers 0.31 s after speech ends. The ElevenLabs plugin delivers the final 0.19 s after LiveKit's flush, so 0.54 s after speech ends (measured). Inside the agent the same sequence takes 1.12 s. LiveKit sends that flush only after the detector has replied [3]. Where the missing ≈0.6 s goes is **UNVERIFIED**; a few log lines would settle it (§8, step 0).
   - Letting ElevenLabs commit on its own VAD takes the flush out of that path. The final then arrives 0.57 s after speech ends (measured).
4. **For the first sound, an onset sound in the patient's voice helps only in part, so cut real latency first.**
   - The idea: open the reply with a short cached clip, preferably a soft in-breath. It goes out the moment the turn commits [20], is logged with the reply and can be interrupted. Together with the end-of-turn fix, the student would hear it ≈0.9–1.05 s after their last word (estimate).
   - The evidence (§7): fillers shortened perceived waits of 4–6.5 s but not 1.5 s [56]. They backfire when the system guessed the end of turn wrong [57]. "Um" forecasts a long delay and a "no" [51][58].
   - So use the clip sparingly, mainly to open the deliberate pause before a hard disclosure. The case already says "You pause before hard answers and sometimes sigh" [17].
   - Before using it, the grader needs changes: a patient sound splits the student's utterances and can turn into a false Interruption (§6).
5. **Under 1 s for the first words is out of reach with a cascade of speech-to-text, controller, LLM and speech synthesis** (opinion, from the budget in §8).
   - The best case uses a preflight transcript, a controller running in parallel and OpenAI `gpt-6-luna` in Fast mode, the only reply model measured under 0.4 s to the first token (380 ms). Even then the first words land at ≈1.35 s as heard (estimate). With Haiku it is ≈1.6 s.
   - Haiku 5.5 on Bedrock has a serving floor of ≈560 ms, and Bedrock offers neither latency-optimised inference nor a priority tier for it.
   - Against the depressed-patient norm of ≈1.1 s [60], ≈1.35 s is close, while today's 3.2 s is far past every threshold in §7.
6. **Not worth doing:**
   - ElevenLabs `turn_prediction` commits: slower, 1.83 s.
   - Flash v2.5: slower here, and it reads "[sighs]" aloud.
   - Prompt caching for speed: it already hits and saves money only.
   - LiveKit's thinking sound: it plays on a separate track that the recording does not capture.
   - Moving the agent to us-east-1: about net zero.
   - GPT-Live and Nova Sonic: they speak only their own voices and answer on their own, before the controller can decide what may be revealed [27]. Nova Sonic's endpointing alone takes 1.5–2 s [40].
   - OpenAI Realtime with text output: it keeps the ElevenLabs voice and the controller, but the labels still need the student's words, and there is no published latency gain [27].

---

## 1. Where the time goes (measured)

| Stage | Median | Spread | Source | What sets it |
|---|---|---|---|---|
| Last word → VAD end of speech | 0.35 s | config | [1:44] | Silero `min_silence_duration=0.35` |
| → final transcript; the turn commits at the same moment | **1.12 s** in total | p25 1.07, p75 1.16, max 1.71; n=30 | `transcription_delay`; `end_of_turn_delay` is 1.13 s | LiveKit flushes the STT after the detector replies [3:1692–1758, 1864–1880]; see below |
| → first LLM token | **1.09 s** | min 0.98, p75 1.44; n=28 | `llm_node_ttft` | ≈0.33 s new TLS + ≈0.11 s round trip + ≈0.56 s Haiku (§4) |
| → first full sentence | +0.21 s | | `llm_node_ttfs` 1.30 s | text reaches TTS one sentence at a time [9][10] |
| → first TTS audio | **0.17 s** | p75 0.21 | `tts_node_ttfb` | v4 Turbo ≈0.1 s, plus MP3 (§5) |
| **Agent total** | **2.66 s** | p25 2.52, p75 3.01, max 3.89 | `e2e_latency` | |
| → heard by the student | +≈0.5 s | 0.41–0.75; n=11 | recording vs agent log | uplink, VAD hang-over, MP3, WebRTC, jitter buffer: split **UNVERIFIED** (§5) |
| **As heard** | **3.19 s** | 1.96–4.04; n=18 | `timeline.json`: patient onset in the right channel minus the student's last word | |

The agent figures are LiveKit's per-turn metrics [3:128–133], read from Postgres `turns.metrics` for the 7 Sessions of 2026-11-28. Some of those turns come from `scripts/agent_smoke.py`. The as-heard figures come from the timelines of the 4 graded browser Sessions. `ingest` snaps patient onsets to the audio the student heard [16].

**Findings.**

- **The Decisions labels were usually ready in time.** A Bedrock call made the way the plugin makes it takes 1,045 ms to the first token (M5), which is the agent's 1.09 s. So the ≈0.45 s Decisions call (median 449 ms, max 1.02 s) mostly ran inside the 1.12 s wait for the final. It joins the critical path as soon as the turn ends sooner (§3).
- **The end of turn is slow only inside the agent.** Measured in isolation from the same Mac:
  - The hosted turn detector answers 108 ms after LiveKit asks at 200 ms of silence. That is 0.31 s after speech ends, with p≈1.0 on a plain question (M1, n=6).
  - The ElevenLabs plugin returns the final 0.19 s after a manual flush, 0.54 s after speech ends (M2, n=4). Scribe's own commit takes 0.15 s (M3).

  Inside the agent the same sequence takes 1.12 s. LiveKit sends the flush only once it has the detector's reply. If the reply says "not finished", it holds the flush until 1.5 s after speech ends [3:1712–1758, 1864–1880]. The likeliest home of the missing ≈0.6 s is a late detector reply in the running agent: the request queues behind the streamed audio [6: base.py:211–214], and the agent's event loop logged 18 stalls of 108–612 ms today. This is **UNVERIFIED**; §8 step 0 measures it.
- **Tail events.** Production logged one "eot prediction timed out, committing without a prediction" (1.0 s) and one Decisions timeout (2.5 s) today. With the default `local_fallback=True`, a single detector timeout moves the turn detector to the local model for the rest of the Session [6: detector.py:45–56][18]. The agent's own comment says that model is about 6× slower in Docker on a Mac [1:163].

## 2. End of turn and transcription (1.12 s today)

| | Change | Knob | Effect | Risk or trade-off |
|---|---|---|---|---|
| A | **ElevenLabs commits on its own VAD.** | `elevenlabs.STT(..., commit_strategy="vad", server_vad={"vad_silence_threshold_secs": 0.25})`. Allowed range 0.192–3.0 s since 2026-10-26 [28][29]. | At the 0.192 s minimum, end of speech → final took 0.57 s (v2) and 0.61 s (v3) on clean audio, with no wait for LiveKit's flush (M3); expect ≈0.06 s more at 0.25 s. The turn then commits at the latest of the final, the detector's reply and `min_delay` [3:1377–1382, 1885–1898]. | A pause inside a sentence at least as long as the threshold produces an extra final. Preemptive generation then restarts, and in two-part turns the controller can step twice; LiveKit logs "transcript arrives after turn has been committed" [3:1603–1615]. Start at 0.25–0.3 s and watch for split turns. |
| B | **Start the reply at VAD end of speech (preflight).** | Override `stt_node` to emit `PREFLIGHT_TRANSCRIPT` carrying the latest interim when `user_state_changed` goes to `listening`. Set `preemptive_generation={"preemptive_tts": True, "max_retries": 5, "max_speech_duration": 30.0}` [3:1384–1422][4:214–241]. | The reply starts at VAD end (0.25–0.35 s), not at the final. At commit LiveKit adopts it if the final says the same words [5:158–172, 3165–3212]. Estimate: −0.3 s on top of A, −0.7 s without A. | Partials lag the audio: the last word reached a partial 0.45 s after speech with v2, and 0.10–0.42 s with v3 Live (M3). A stale preflight is cancelled and retried, so some LLM and TTS calls are wasted. LiveKit compares final and preflight as exact strings [3:1348], so replace a final that says the same words with the preflight text. LiveKit does not document this pattern: test it. |
| C | `scribe_v3_live` | `model="scribe_v3_live"` | Same commit latency (0.16 vs 0.15 s). Partials reached the last word sooner in one of three sessions. Semantic WER on FLEURS is 44% lower [31]. Helps B. | Released 2026-11-09 [30]; recheck the transcripts if grading uses it too. |
| D | VAD silence at the minimum | `silero.VAD.load(min_silence_duration=0.25)` | With the streaming detector, anything lower raises `ValueError` [3:951–969]. VAD end moves −50 to −100 ms earlier (estimate). This matters for B and §3 more than for A. | More end-of-speech events inside pauses. |
| E | No sticky fallback | `inference.TurnDetector(version="v1", local_fallback=False)` | One cloud timeout no longer slows every later turn [6: detector.py:45–56, 120–125]. | A failed prediction ends only that turn, on the endpointing delay. |
| F | Shorter wait on "not finished" | `endpointing.max_delay` 3.0 → 2.5, the detector default [4:148–160] | −0.5 s on turns the detector judges unfinished. | Cuts off students who pause to think; adaptive interruption lets them recover. |

**Not useful:**

- `commit_strategy="turn_prediction"`: 1.83 s median from end of speech to commit. In 4 of 5 runs the server committed only at its 1.5 s VAD fallback (M3)[28].
- `endpointing.mode="dynamic"`: it can only raise the delay above `min_delay` [19].
- `min_delay`: at 0.4 s it is not on the critical path.
- Keyterms and `enable_logging`: no effect on latency (M3).
- The EU residency host: it is Enterprise-only and slower from here (33 vs 16 ms). `api.elevenlabs.io` already routes to europe-west4 [34].

**New sub-processor options:**

- ElevenLabs is no longer served through LiveKit Inference (retired 2026-08-31). The plugin with trainr's own key is unaffected [26].
- Deepgram Flux via LiveKit Inference (`deepgram/flux-general-en`) could end turns sooner: its eager end of turn emits preflight transcripts. It would add Deepgram as a sub-processor, and no latency figure is published (**UNVERIFIED**) [25].

## 3. Controller labels (0.45 s, hidden today)

After §2, the final arrives about when the Decisions call on the last partial returns, so that call moves onto the critical path.

- **Label the last partial at end of speech.**
  - Today a partial is labelled only after at least 2 new words or 0.4 s [1:171–179]. A final that adds a single word therefore starts a fresh ≈0.45 s call [1:76–90].
  - Fix: also call `patient.labels(latest_partial)` when `user_state_changed` goes to `listening`, which is VAD end [5:2684–2688].
- **Block on fewer questions.**
  - 8 questions took 271 ms (server 122 ms); 31 took 398 ms (server 318 ms) (M6).
  - The question text is input that never caches: about 160 tokens per question, while caching needs at least 1,024 shared tokens [41]. Decisions has no speed tier and runs only `gpt-6-luna` [41].
  - Option 1: block only on the questions that unlock facts or change openness, and fetch the rest after the reply. Topic labels feed the "relevant facts" note and the cues, so those would then lag by a turn [2:117–149].
  - Option 2: split the 31 questions into about 4 parallel calls (**UNVERIFIED** gain).
- **Generate while labelling (opinion).**
  1. Start the reply at once, from the plan of the last labelled partial, or from the committed state if there is none.
  2. Run Decisions on the final in parallel.
  3. Hold the streamed tokens until the final labels arrive.
  4. If `controller.step` gives the same guidance and instructions, release the tokens; otherwise regenerate.

  A locked fact still cannot leak, because the early prompt holds only facts unlocked before it started. When the final's labels are not ready, this saves the shorter of the Decisions call and the time to first token, ≈0.3–0.4 s.
- **Bound the tail.** Lower `DECISIONS_TIMEOUT` from 2.5 to ≈0.8 s; today's maximum was 1.02 s [1:37]. The regex fallback still unlocks on a direct question about suicide [2:69–82].
- **Stop awaiting the labels in `on_user_turn_completed`.** LiveKit schedules the reply only after that hook returns [5:3111–3113, 3187, 3205]. Keep a plan future and let `llm_node` await it. §6 depends on this.

## 4. Reply model (1.09 s to the first token)

| Change | Effect on time to first token, from Germany | Notes |
|---|---|---|
| **One long-lived Bedrock client with a 120 s keep-alive** | 1,045 → 716 ms (M5). After 20 s idle: 975 ms with aiobotocore's default keep-alive of 12 s, 734 ms with 120 s | `aws.LLM` calls `create_client("bedrock-runtime")` for every request [11:336–342]; upstream `main` is unchanged. Fix it with a small subclass, or an `AioSession` that hands back one cached client, plus `AioConfig(connector_args={"keepalive_timeout": 120})` [12]. |
| Run in the EU with `eu.anthropic.claude-haiku-5-5` (eu-central-1) | ≈ −0.1 s (estimate; round trip 44 vs 106 ms) | Haiku 5.5 is offered only through Geo and Global profiles; `eu.` routes across six EU Regions [37][39]. Needs an IAM change: today the policy allows only `us.` (measured AccessDenied). |
| Prompt caching | none: 716 ms with the cache, 633 ms without (n=5 each) | It already hits: 1,958 of 2,631 input tokens are read from the cache, and the per-turn guidance sits after the cache point [11:266–276]. Keep it for cost [38]. |
| Latency-optimised inference, Priority tier, low effort, thinking | none, or rejected | `performanceConfig` and `serviceTier=priority` return ValidationException for Haiku 5.5. The model card lists Standard only [35][36][37]. |
| **OpenAI `gpt-6-luna`, reasoning `none`, `service_tier="fast"`** | **380 ms** (Standard mode: 730 ms) (M6) | The only setup measured at or under 0.4 s. Trade-offs:<br>- Fast mode costs 2× and can fall back to Standard under sudden load [42].<br>- It sends the whole conversation and persona to OpenAI; today OpenAI gets the last two lines only.<br>- It needs a new plugin dependency, or LiveKit Inference, which would then see the prompt too [44].<br>- The prompt was written for Claude, so persona fidelity and the rule against revealing locked facts must be re-validated. |

On Bedrock, Haiku 5.5 spends ≈560 ms of server time before its first token, on a warm connection and after subtracting the round trip. At this prompt size that does not depend on prompt length (M5).

**First sentence (+0.21 s).** The ElevenLabs plugin sends text one sentence at a time with `flush` (`auto_mode`) [9:182–190, 599–639]. The sentence tokenizer merges sentences under 20 characters into the next one [10], so "Mm." waits for the following sentence. Two possible fixes, gain **UNVERIFIED**: instruct a short first sentence, or lower the minimum sentence length.

## 5. Speech, transport and playout

- **Keep `eleven_v4_turbo`.**
  - Its warm time to first byte is 92–107 ms, and it renders audio tags.
  - `eleven_flash_v2_5` was slower here (139 ms) and reads "[sighs]" aloud (M4)[31][32].
  - v4 Turbo runs only on the Text-to-Dialogue multi-context socket, which is the one the plugin uses [9][33].
- **Switch the output to PCM.** With `elevenlabs.TTS(..., encoding="pcm_24000")` [9:114, 164–172], the first voiced audio came at 122 ms, against 185 ms with the default `mp3_22050_32` (M4, n=3).
- **A reply that opens with "[sighs]" puts its first word ≈0.84 s into the audio.** The sigh itself is audible after ≈0.1 s (M4). It works as a response, but not every reply should open with one.
- **The last ≈0.5 s.**
  - The agent adds at most 20 ms after `started_speaking_at`, which is stamped when the first frame enters its local `AudioSource` [7:56, 330–341].
  - Expected contributors: the uplink of the student's voice to the agent, VAD hang-over past the last word, MP3 (≈0.05 s), WebRTC transport, and the browser's jitter buffer. Together these make up the ≈0.5 s; how it splits is **UNVERIFIED**.
  - The recording taps the patient track through Web Audio [14:108–112, 197]. Whether that tap lags what the `<audio>` element plays is also **UNVERIFIED**.
  - Measure with `getStats()` on the patient track (§8). Try `RemoteTrack.setPlayoutDelay(0)` or `jitterBufferTarget = 0` [45][46].
- **Where to run the agent: keep it in the EU.**
  - Options: LiveKit Cloud `eu-central` (Frankfurt), which runs agents in the same data centres as LiveKit Inference [22], or EC2 eu-central-1 next to Bedrock's `eu.` profile.
  - Moving to us-east-1 saves one Bedrock round trip (≈0.1 s) but adds two transatlantic media legs (≈0.09 s) (estimate).
  - Docker on a Mac also costs CPU: VAD ran slower than real time once today, and the event loop stalled 18 times.
- **Do not use `BackgroundAudioPlayer`'s thinking sound.** It plays on a second track [13], and the page records only the first patient audio track [14:191–199], so the grader would never hear it.

## 6. Onset sounds and deliberate pauses

The evidence in §7 supports an onset sound in the patient's voice only in part. It helps when the wait is long and the turn has really ended, and it costs when either is not the case. So cut real latency first (§2–§5). Use an onset sound where a pause is realistic anyway: before a hard disclosure.

**Mechanism** [20][21]:

1. At calibration, synthesise a few short clips in the case voice with `eleven_v4_turbo` as PCM: soft in-breaths, a sigh, perhaps "Yeah…". Trim their leading and trailing silence.
2. In `Patient.llm_node`, before awaiting the plan, yield a marker for the chosen clip and then `FlushSentinel()`.
3. Override `tts_node`: for the marker, return the cached frames; otherwise fall through to `Agent.default.tts_node`.
4. Stop awaiting the labels in `on_user_turn_completed` (§3); otherwise the clip waits for them.

The clip and the reply are two segments of one `SpeechHandle`, so:

- they play back to back without overlapping;
- interruptions are handled per segment;
- LiveKit records them as one assistant message [20][5:3953–3975, 4156–4206].

**Effect (estimate).** The first sound leaves the agent 10–30 ms after the turn commits.

- Today the student would hear it at ≈1.7 s.
- With §2 A or B, ≈0.9–1.05 s. The turn commits ≈0.55–0.6 s after the last word, and the ≈0.45 s to the student's ear (after the switch to PCM) remains.
- A v4 Turbo sigh lasts ≈0.8 s before speech (M4), about the time the reply still needs.

**Rules (opinion, from §7):**

- **Which sound.** Prefer a soft in-breath or a sigh. Avoid a default "Um…": it forecasts a long delay and a "no" [51][58]. Avoid "Mm.", which can sound like a backchannel inviting the student to go on (inference).
- **When.** Only after the turn commits, and only when the reply will take more than ≈1.2 s. Today every reply does. After §2–§4 most will not, which leaves mainly the deliberate pauses below.
- **How often.** At most about one turn in five, never two in a row, and never before a name, a date of birth or a plain fact. This is about the natural rate of turn-initial in-breaths and fillers [51][57]. No study tested frequency, so the cap is an inference.
- **Never before the turn commits.** LiveKit interrupts current speech at commit, and if the clip cannot be interrupted it skips the reply instead [5:3062–3080].
- **Not a client-side clip, at first.** The page could play one at the end of speech and remove the ≈0.45 s transport too. But it splits the patient's voice across two sources and must be logged separately. **UNVERIFIED**.

**Deliberate pauses (opinion, from §7).**

- The controller knows when a reply discloses a fact: `newly` unlocked, and `Guidance.revealed` [2:124–154].
- Before disclosing F09 (passive suicidal thoughts) or F07 (burden, guilt), and perhaps F13 (alcohol): wait 1.5–2.5 s in total, with an in-breath or sigh at ≈0.3–0.5 s [51][59][61][62].
- Do not delay the denial of a plan (F10). A late answer sounds like a qualified "no" and could make students overrate the risk.

**The grader must know about patient sounds first.** In today's code:

- `student_utterances` splits the student's words wherever any patient utterance starts [15:37–48]. A sound after a false end of turn therefore splits the student's turn. That can hide stacked questions and long turns, and shorten speech-rate windows.
- If the clip and the reply are logged as one utterance, its span covers the silent wait between them. A student who carries on after a premature cut-in starts inside that span and is logged as interrupting [15:120].
- An interrupted patient reply lowers openness and adds "The student just talked over you" [2:121–122, 139–140]. The student would pay for the system's cut-in.
- Partners' gaps converge [48], so students may shorten their own reply gaps. Re-check the 2.0 s `pause_before_reply` and 1.0 s `pause_after_cues` thresholds after any latency change [15].

The fix (opinion):

- log the onset sound as its own patient event, with `onset_s` and `content_s`;
- keep it out of utterance splitting and interruption windows;
- count a student who continues just after a patient cut-in as the system's interruption, not the student's;
- report latency both to the first sound and to the first word.

## 7. What human turn-taking says

All figures below were read in the papers themselves. The references give the section, table or figure for each.

- **The norm.**
  - Across 10 languages, the most common gap after a question is 0–200 ms (overall mode 0 ms, median +100 ms) [47].
  - In three corpora the mode is ≈+200 ms, and 70–82% of speaker changes happen within 0.5 s [48].
  - Producing an utterance takes over 600 ms, so listeners predict turn ends instead of waiting for silence [49].
  - Pauses inside a turn are longer than gaps between turns. A 500 ms silence threshold fires inside 56–60% of a speaker's own pauses [48]. So let a turn model decide, not a shorter silence timeout.
- **When a gap starts to mean something.**
  - After a request, listeners rated 200 ms and 600 ms gaps alike. Willingness ratings fell significantly between 700 and 800 ms and flattened after ≈0.9 s [50].
  - After ≈700–800 ms, answers are "with very few exceptions" dispreferred ("no"-type) answers [51].
  - Gaps over 2 s are awkward between strangers [52], and the student and the patient have just met.
- **Voice systems.**
  - LiveKit's own guidance: voice conversations feel natural when the end-to-end response latency stays under one second [23].
  - In listening tests, a fixed 0.5 s gap was rated most natural; 1.0 s scored clearly lower [53].
  - With a robot, users preferred a system with a 1.5 s median reply over one with a 2.7 s median, which is about trainr's agent-side lag today [54].
  - A system that got faster by replying to unfinished turns lowered satisfaction and naturalness [55].
- **Depression.**
  - In Hamilton interviews, depressed patients' switching pause averaged 0.69 s, and it shortened and varied less as they recovered [59].
  - In unstructured interviews, the depressed group's median response time was ≈1.1 s against ≈0.5 s for controls, read off a figure [60].
  - Severely ill inpatients answering the mood, guilt and suicide questions averaged 3.35 s. This is weak evidence: no control figure is reported [61].
  - Listeners judge timing that fits the context as more realistic than a constant one [62]. Together these argue for a slightly slower patient whose gaps vary with content, not for a constant lag.
- **Fillers.**
  - "Um" announces a long delay and "uh" a short one [58].
  - Turn-initial in-breaths, "um" and "well" forecast a dispreferred answer [51].
  - In VR, fillers improved perceived response time at 4.0 s and 6.5 s waits but not at 1.5 s [56].
  - A filler helps when the end-of-turn guess is right and hurts when it is wrong; the authors advise using fillers sparingly [57].
  - No study found tested how often a system may use them.

## 8. Budget and plan (opinion)

Times run from the student's last word to what the student hears. "Today" is measured; the other columns are estimates built from the measurements in this note.

| Stage | Today | After step 1 | After step 3 |
|---|---|---|---|
| Last word → reply starts | 1.12 (final) | ≈0.6 (ElevenLabs VAD final) | ≈0.3 (preflight at VAD end) |
| Labels on the critical path | ≈0 (hidden) | ≈0–0.2 | 0 (in parallel) |
| First LLM token | 1.09 | ≈0.6–0.7 (warm client, EU) | ≈0.38 (`gpt-6-luna` Fast); ≈0.65 with Haiku |
| First sentence | 0.21 | 0.21 | ≈0.1 |
| First TTS audio | 0.17 | ≈0.12 (PCM) | ≈0.12 |
| Agent → ear | ≈0.5 | ≈0.45 | ≈0.45 |
| **First words heard** | **3.2** | **≈2.2** | **≈1.35** (Haiku: ≈1.6) |

Rows are medians and do not add up exactly.

The onset clip (step 2) plays when the turn commits, at ≈0.6 s after step 1. The student then hears a first sound at ≈1.05 s. That drops to ≈0.9 s if step 0 finds a way to cut the agent-to-ear gap to ≈0.3 s. Step 3 does not move the commit, so it does not change this.

**Plan, in order:**

0. **Instrument, with no change in behaviour.** Per turn, log:
   - the time of `user_state_changed` → `listening`, each final from `user_input_transcribed`, and entry to and exit from `on_user_turn_completed`;
   - `metrics_collected` of type `eot_inference_metrics` (`detection_delay`, `prediction_duration`);
   - whether the labels came from the cache.

   In the page, log `getStats()` on the patient track: `jitterBufferDelay/jitterBufferEmittedCount`, `jitterBufferTargetDelay` and `media-playout` delay [45]. This splits the two unexplained gaps: ≈0.6 s from VAD end to the final, and ≈0.5 s from the agent to the ear.
1. **No-regret fixes**, each a setting or a few lines:
   - reuse one Bedrock client with a 120 s keep-alive (§4);
   - ElevenLabs VAD commit (§2 A);
   - label the last partial at end of speech (§3);
   - PCM output (§5);
   - `local_fallback=False` (§2 E);
   - VAD at 0.25 s (§2 D);
   - after the IAM change, the agent and `eu.` Haiku in eu-central-1.
2. **Deliberate pauses and onset sounds (§6).** Do this only once the grader logs patient sounds separately and `on_user_turn_completed` no longer awaits the labels.
3. **The words**:
   - preflight transcript (§2 B);
   - generate while labelling (§3);
   - then, if Haiku's ≈1.6 s is not good enough, `gpt-6-luna` in Fast mode (§4), after a persona and locked-fact re-validation and a decision about sending the conversation to OpenAI.

After every step, rerun `scripts/agent_smoke.py` and compare the as-heard gaps on a real Session.

## 9. Measurements (2026-11-28, development Mac in Germany, host not Docker unless stated)

- **M0. This repo's Sessions.**
  - Postgres `turns.metrics`: 30 student and 28 patient turns, from 7 Sessions with the agent in Docker on a Mac and LiveKit Cloud region "Germany 2".
  - As-heard gaps: `data/app/sessions/*/out/timeline.json`, patient utterance `t_start` minus the preceding student utterance's `t_end`, n=18.
  - Agent-to-ear: the first frame above −50 dBFS in `patient_channel.wav` after each utterance's agent-reported start, mapped through the Session's clock offset, n=11.
- **M1. Hosted turn detector** (`inference.TurnDetector(version="v1", local_fallback=False)`; LiveKit has served v1.1 under `version="v1"` since 2026-11-20 [24]).
  - Method: a 3.1 s question streamed at 16 kHz in real time, with the patient's last line as context; `predict()` called at 200 ms of silence, as `AudioRecognition` does [3:1541–1548]; n=6.
  - Result: reply 100–113 ms after the request (server inference 82–96 ms), 300–313 ms after speech ended; p = 0.999–1.0; `unlikely_threshold` 0.357.
- **M2. ElevenLabs plugin, manual flush.**
  - Method: `elevenlabs.STT(model="scribe_v2_realtime", language_code="en", keyterms=…)`, fed 48 kHz frames in real time; `flush()` sent 0.35 s after speech; n=4.
  - Result: flush → final 161–232 ms (median 185); speech end → final 510–581 ms (median 536); all transcripts correct.
- **M3. Scribe realtime WebSocket, without the plugin.** One sentence, 5 runs per configuration. End of speech → committed transcript, median:

  | Configuration | End of speech → committed |
  |---|---|
  | Manual commit at 0.35 s silence, v2 | 540 ms |
  | Manual commit at 0.35 s silence, v3 Live | 553 ms |
  | VAD at 0.192 s, v2 | 571 ms |
  | VAD at 0.192 s, v3 Live | 605 ms |
  | `turn_prediction`, v3 Live | 1,827 ms |

  - Commit → committed: 151 ms (v2) and 164 ms (v3).
  - First partial containing the last word: 448 ms after speech (v2); 138 ms (v3 manual) or 378–418 ms (v3, other sessions).
  - Keyterms: 151 vs 153 ms. Word error rate: 0 in all 30 runs.
- **M4. TTS, case voice, one 37-character sentence**, warm multi-context Text-to-Dialogue socket, n=3–5:

  | Model and output | Time to first byte | First voiced audio |
  |---|---|---|
  | v4 Turbo, `pcm_24000` | 92–107 ms | 122–137 ms |
  | v4 Turbo, MP3 | 105 ms | 185 ms |
  | Flash v2.5 | 139 ms | 190 ms |

  - With "[sighs]", v4 Turbo makes the sigh audible at 95 ms and the first word comes at 841 ms. Flash reads the tag aloud.
  - v4 Turbo on the `stream-input` socket: rejected with HTTP 400.
- **M5. Bedrock ConverseStream, `us.anthropic.claude-haiku-5-5` from us-east-1.**
  - Prompt built with `controller.instructions()` and `step()`: 2,631 input tokens, of which 1,958 are cached system text. 1 warm-up and 5 runs per configuration.

  | Configuration | Time to first token, median |
  |---|---|
  | New client per call, as the plugin does | 1,045 ms |
  | One reused client | 716 ms |
  | No cache point | 633 ms |
  | 39-token prompt | 675 ms |
  | `effort=low` | 692 ms |
  | Adaptive thinking | 693 ms |
  | After 20 s idle, keep-alive 12 s (default) | 975 ms |
  | After 20 s idle, keep-alive 120 s | 734 ms |

  - Rejected (ValidationException): `performanceConfig` latency optimised; `serviceTier` priority.
  - AccessDenied (IAM): the `eu.` and `global.` profiles.
- **M6. OpenAI** (`api.openai.com`).
  - Decisions: 31 questions 398 ms (server 318 ms, 5,064 input tokens); 8 questions 271 ms (server 122 ms, 1,426 tokens). `eu.api.openai.com` returned 503 with this key; it needs an EU data-residency project [43].
  - `gpt-6-luna` through the Responses API, reasoning `none`, 1.8k input tokens, time to first token: Standard 730 ms, `service_tier="fast"` 380 ms.
- **M7. Network round trips (TCP connect) from the Mac:**

  | Host | Round trip |
  |---|---|
  | LiveKit Cloud | 26 ms |
  | `agent-gateway.livekit.cloud` | 16–17 ms |
  | `api.elevenlabs.io` (europe-west4) | 16 ms |
  | `api.openai.com` | 61 ms |
  | `bedrock-runtime.us-east-1` | 106 ms (TLS done at 227–279 ms) |
  | `bedrock-runtime.eu-central-1` | 44 ms |

The benchmark scripts were one-off and are not kept in the repo. Their inputs are the case file, the controller and the `.env` keys.

## 10. Risks, caveats, open questions

- **Small, clean samples.** M1–M4 used one synthetic sentence with digital silence after it. Real microphones, noisy rooms and longer turns may behave differently, and agent-side numbers inside Docker were not re-measured.
- **The two unexplained gaps** (≈0.6 s from VAD end to the final in the agent; ≈0.5 s from the agent to the ear) carry most of the uncertainty in §8. Step 0 settles them before money is spent on step 3.
- **Split turns.** Both a short ElevenLabs VAD threshold (§2 A) and a lower Silero silence (§2 D) make it more likely that a pause splits one student turn into two. The controller would then step twice: an extra `State.turn`, labels computed on fragments, and possibly a missed or extra unlock. Watch the LiveKit warning and the turn logs.
- **Repetition.** An onset sound on every turn will sound canned. Ration it as §6 describes.
- **Data flows.**
  - `gpt-6-luna` as the reply model sends the full interview text to OpenAI.
  - LiveKit Inference models make LiveKit, and the model vendor behind it, processors of that content.
  - Deepgram would be a new sub-processor.
  - ADR-0009 already defers privacy (ADR-0003); each of these widens it.
- **Docs and code disagree.**
  - ElevenLabs' changelog calls `turn_prediction` the default; the API reference says `manual` [28].
  - ElevenLabs' TTS-vs-TTD guide says v4 is not supported on Text to Dialogue; the API reference and the measurement say it is [33].
  - The plugin docstrings give outdated VAD defaults [8:75–83].

## 11. Implemented, and measured (2026-11-28)

**What changed** (`agent/trainr_agent/main.py`, `controller.py`, `timing.py`; `src/trainr/ingest.py`, `timeline.py`; `server/trainr_server/worker.py`; `web/src/components/interview-room.tsx`):

- **Step 0, instrumentation.**
  - Each student turn now logs: `vad_end_delay`, `eot_detection_delay`, `eot_prediction_s` and `labels_wait_s`.
  - Each patient turn logs:
    - `response_delay_s`, the time to the first sound;
    - `content_delay_s`, the time to the first word;
    - `reply`: when the playing reply was started, when its plan was ready, when its first token came, and whether it ran on a guessed plan.
  - The page logs the patient track's jitter-buffer and playout delays when the interview ends.
- **Step 1, plumbing.**
  - One Bedrock client with a 120 s keep-alive, warmed during calibration.
  - ElevenLabs commits on its own 0.25 s VAD.
  - The words so far are labelled at the end of speech.
  - TTS output is PCM.
  - `local_fallback=False`; Silero at 0.25 s.
  - `BEDROCK_REGION`, for the EU profile once IAM allows it.
- **Step 2, sounds.**
  - The controller picks an onset:
    - a sigh the first time the patient tells a `pause` fact (F07, F09) or delivers the risk cue;
    - otherwise an in-breath at most every fifth reply, never before an identity answer, a goodbye or a plain "no".
  - Both clips are rendered in the case voice at calibration: in-breath 0.74 s, sigh 0.78 s.
  - The labels are no longer awaited in `on_user_turn_completed`.
  - Grading:
    - the patient log carries `onset_s`;
    - ingest snaps the words, not the breath, and keeps `onset_start`;
    - the Timeline no longer counts a student carrying on within 1 s of a patient who cut in within 1 s as an Interruption (GLOSSARY updated);
    - the controller no longer lowers openness for that case.
- **Step 3, the words.**
  - A preflight transcript at VAD end starts the reply then.
  - The reply runs on the newest labels while the final ones arrive, and is released only if the plan is the same.
  - Preemptive generation retries up to 5 times and covers turns up to 30 s.
- **Found while measuring.** With the final ≈0.55 s after speech, the old `min_delay` of 0.4 s ended turns at the first full stop. In the smoke voice, the pause between sentences was 0.46–0.56 s. `min_delay` is now 0.7 s; the reply still starts at VAD end, so this only delays commit and the onset clip.
- **Not done:** the switch to `gpt-6-luna` (§4). It is a decision about data flow and persona quality, not a setting.

**Measured with `scripts/agent_smoke.py`** (7 scripted turns over LiveKit Cloud, agent in Docker on the Mac). The before values are the same script earlier the same day.

| | Before | After |
|---|---|---|
| Final transcript after speech | ≈1.1 s | 0.45–0.65 s |
| Turn commits | ≈1.1 s | 0.70 s (`min_delay`) |
| Reply started | at the final | 0.26–0.65 s |
| First LLM token | ≈2.2 s | 1.40–1.69 s |
| First audio at the agent (median) | 2.58 s and 3.09 s (two runs) | **1.69 s**; with an onset clip, 0.87 s |
| Heard by the smoke client (median) | ≈2.6 s (ADR-0009) | **1.95 s**; onset turn 1.00 s, its words at 2.1 s |

**What is left on the path (after):**

- **Haiku's time to first token,** 0.7–0.95 s from the start of the reply. It is now the largest share.
- **Decisions spikes.** Calls took ≈1 s on the first two turns, which held a correctly guessed reply until 1.5 s. Measured alone (`gpt-6-luna`, 31 predicates): median 0.37 s with a warm connection, 1.77 s for the first call on a new client, and 0.60 s against 0.40 s when calls are 15 s apart, because the OpenAI client drops idle connections after 5 s. Of 46 live turns, 5 took over 0.7 s, all in turns 1–2, so a 0.7 s `DECISIONS_TIMEOUT` (PR 2) would fall back to keywords on about one early turn in ten; it stays 2.5 s. The Decisions client now keeps connections 120 s and is opened by the calibration call. Over the next 28 live turns the median fell from 0.41 s to 0.33 s, turn 1 from 0.62 s to 0.45 s, and calls over 0.7 s from 3 of 34 to 1 of 28 (small samples). Still open: the smaller blocking set (§3).
- **First sentence and TTS,** ≈0.25 s.

Reaching under 1 s for the words would need `gpt-6-luna` in Fast mode (§4). Still to measure on a real browser Session:

- the as-heard gap;
- the page's new jitter-buffer figures;
- how often the guessed plan is kept.
---

## References

All accessed 2026-11-28. `site-packages` = `agent/.venv/lib/python3.12/site-packages`; line numbers refer to the installed versions named in the scope.

1. `agent/trainr_agent/main.py` — lines 37 (`DECISIONS_TIMEOUT`), 44 (VAD), 76–90 (`labels`, `plan`), 92–116 (`on_user_turn_completed`, `llm_node`), 119–122 (`_llm`), 158–167 (session), 163 (local model comment), 171–179 (partial labelling).
2. `agent/trainr_agent/controller.py` — lines 69–82 (fallback labels), 114–154 (`step`), 166–194 (`instructions`).
3. `site-packages/livekit/agents/voice/audio_recognition.py` (livekit-agents 1.9.0) — 128–133, 951–969, 1344–1382, 1384–1422, 1541–1572, 1603–1615, 1692–1758, 1864–1898.
4. `site-packages/livekit/agents/voice/turn.py` — 148–160 (endpointing defaults), 214–241 (preemptive generation options).
5. `site-packages/livekit/agents/voice/agent_activity.py` — 158–172, 2684–2688, 2898–2901, 3062–3080, 3111–3113, 3165–3212, 3953–3975, 4156–4206.
6. `site-packages/livekit/agents/inference/eot/base.py` (33–38, 200–222) and `detector.py` (45–56, 120–125).
7. `site-packages/livekit/agents/voice/room_io/_output.py` — 56, 330–341.
8. `site-packages/livekit/plugins/elevenlabs/stt.py` (1.9.0) — 75–83, 137–141, 194–201, 309–316, 680–727, 832–854, 958–982.
9. `site-packages/livekit/plugins/elevenlabs/tts.py` — 51–53, 114, 164–172, 182–190, 599–639.
10. `site-packages/livekit/agents/tokenize/blingfire.py` — 66–75.
11. `site-packages/livekit/plugins/aws/llm.py` (1.9.0) — 266–276 (cache point), 336–342 (a client per request); upstream https://github.com/livekit/agents/blob/main/livekit-plugins/livekit-plugins-aws/livekit/plugins/aws/llm.py.
12. `site-packages/aiobotocore/_constants.py` line 5 (`DEFAULT_KEEPALIVE_TIMEOUT = 12`), `config.py` 79–82 (3.10.0).
13. `site-packages/livekit/agents/voice/background_audio.py` — separate `background_audio` track.
14. `web/src/components/interview-room.tsx` — 108–112, 191–199.
15. `src/trainr/timeline.py` — 37–48 (`student_utterances`), 111–132 (Interruption and `pause_before_reply`); `src/trainr/rules.py` — 78–86 (`pause_after_cues`, 1.0 s).
16. `src/trainr/ingest.py` — 24–34.
17. `scenarios/cases/depression_risk.yaml` — `patient_agent.speech`.
18. LiveKit, "Turn detector". https://docs.livekit.io/agents/logic/turns/turn-detector.md
19. LiveKit, "Tuning turn detection". https://docs.livekit.io/agents/logic/turns/tuning.md
20. LiveKit, "Pipeline nodes and hooks" (early response, `FlushSentinel`). https://docs.livekit.io/agents/logic/nodes.md
21. LiveKit, "Audio customization" (caching synthesised audio, `say(audio=…)`). https://docs.livekit.io/agents/multimodality/audio/customization.md
22. LiveKit, "Agent deployment" and "Region endpoints". https://docs.livekit.io/deploy/admin/regions/agent-deployment.md ; https://docs.livekit.io/deploy/admin/regions/endpoints.md
23. LiveKit, "Voice pipelines". https://docs.livekit.io/agents/models/pipelines.md
24. LiveKit, "Turn detector v1.1" (blog, 2026-11-20). https://livekit.com/blog/turn-detector-v1-1
25. LiveKit, "Deepgram STT". https://docs.livekit.io/agents/models/stt/deepgram.md
26. LiveKit, "ElevenLabs STT". https://docs.livekit.io/agents/models/stt/elevenlabs.md
27. LiveKit, "GPT-Live" and "OpenAI Realtime". https://docs.livekit.io/agents/models/realtime/gpt-live.md ; https://docs.livekit.io/agents/models/realtime/openai.md
28. ElevenLabs, "Transcripts and commit strategies". https://elevenlabs.io/docs/eleven-api/guides/how-to/speech-to-text/realtime/transcripts-and-commit-strategies.md
29. ElevenLabs, changelog 2026-10-26 ("Shorter realtime silence thresholds"). https://elevenlabs.io/docs/changelog/2026/10/26.md
30. ElevenLabs, changelog 2026-11-09 (Scribe v3, v3 Live). https://elevenlabs.io/docs/changelog/2026/11/9.md
31. ElevenLabs, "Models". https://elevenlabs.io/docs/overview/models.md
32. ElevenLabs, "Eleven v4". https://elevenlabs.io/docs/overview/capabilities/text-to-speech/eleven-v4.md
33. ElevenLabs, "Text to Speech vs Text to Dialogue WebSockets"; API reference "Text to Dialogue multi-context WebSocket". https://elevenlabs.io/docs/eleven-api/guides/how-to/websockets/tts-vs-ttd-websockets.md ; https://elevenlabs.io/docs/api-reference/text-to-dialogue/ttd-multi-websocket.md
34. ElevenLabs, "Latency optimization" and "Data residency". https://elevenlabs.io/docs/eleven-api/guides/how-to/best-practices/latency-optimization.md ; https://elevenlabs.io/docs/overview/administration/data-residency.md
35. AWS, "Optimize model inference for latency". https://docs.aws.amazon.com/bedrock/latest/userguide/latency-optimized-inference.html
36. AWS, "Service tiers for optimizing performance and cost". https://docs.aws.amazon.com/bedrock/latest/userguide/service-tiers-inference.html
37. AWS, "Claude Haiku 5.5" model card. https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html
38. AWS, "Prompt caching for faster model inference". https://docs.aws.amazon.com/bedrock/latest/userguide/prompt-caching.html
39. AWS, "Geographic cross-Region inference". https://docs.aws.amazon.com/bedrock/latest/userguide/geographic-cross-region-inference.html
40. AWS, "Turn-taking controllability" (Nova 2 Sonic). https://docs.aws.amazon.com/nova/latest/nova2-userguide/sonic-turn-taking.html
41. OpenAI, "Decisions". https://developers.openai.com/api/docs/guides/decisions
42. OpenAI, "Fast mode". https://developers.openai.com/api/docs/guides/fast-mode
43. OpenAI, "Data residency". https://developers.openai.com/api/docs/guides/data-residency
44. OpenAI, "GPT-6 Luna"; LiveKit Inference model list `site-packages/livekit/agents/inference/llm.py` 292–317. https://developers.openai.com/api/docs/models/gpt-6-luna
45. MDN, `RTCRtpReceiver.jitterBufferTarget`; W3C, "Identifiers for WebRTC's Statistics API". https://developer.mozilla.org/en-US/docs/Web/API/RTCRtpReceiver/jitterBufferTarget ; https://w3c.github.io/webrtc-stats/
46. livekit-client 2.25.0, `RemoteTrack.setPlayoutDelay` (`web/node_modules/livekit-client/dist/livekit-client.esm.mjs`).
47. Stivers T, Enfield NJ, Brown P, et al. Universals and cultural variation in turn-taking in conversation. *PNAS* 2009;106(26):10587–10592. doi:10.1073/pnas.0903616106. Results, "Distribution of Turn Transitions"; Fig. 1.
48. Heldner M, Edlund J. Pauses, gaps and overlaps in conversations. *Journal of Phonetics* 2010;38(4):555–568. doi:10.1016/j.wocn.2010.08.002. §2.4, §4.2–4.3, Tables 6–7.
49. Levinson SC, Torreira F. Timing in turn-taking and its implications for processing models of language. *Frontiers in Psychology* 2015;6:731. doi:10.3389/fpsyg.2015.00731. Abstract, §6.3.
50. Roberts F, Francis AL. Identifying a temporal threshold of tolerance for silent gaps after requests. *JASA Express Letters* 2013;133(6):EL471–EL477. doi:10.1121/1.4802900. Results, Fig. 1.
51. Kendrick KH, Torreira F. The timing and construction of preference: a quantitative study. *Discourse Processes* 2015;52(4):255–289. doi:10.1080/0163853X.2014.955997. pp. 268–272.
52. Templeton EM, Chang LJ, Reynolds EA, et al. Long gaps between turns are awkward for strangers but not for friends. *Phil. Trans. R. Soc. B* 2023;378:20210471. doi:10.1098/rstb.2021.0471. Study 2.
53. Itoh T, Kitaoka N, Nishimura R. Subjective experiments on influence of response timing in spoken dialogues. *Interspeech 2009*, 1835–1838. doi:10.21437/Interspeech.2009-534. §3.1.3, Table 1.
54. Skantze G, Irfan B. Applying general turn-taking models to conversational human-robot interaction. *HRI 2025*, 859–868. arXiv:2501.08946. §VII, Table I.
55. Chiba Y, Higashinaka R. Investigating the impact of incremental processing and voice activity projection on spoken dialogue systems. *COLING 2025*, 3687–3696. https://aclanthology.org/2025.coling-main.249/ Tables 2–4, §5.2.
56. Maslych M, Katebi M, Lee C, et al. Mitigating response delays in free-form conversations with LLM-powered intelligent virtual agents. *CUI 2025*. doi:10.1145/3719160.3736636. §5.2–5.4.
57. Lala D, Inoue K, Kawahara T. Smooth turn-taking by a robot using an online continuous model to generate turn-taking cues. *ICMI 2019*, 226–234. doi:10.1145/3340555.3353727. §6–8.
58. Clark HH, Fox Tree JE. Using uh and um in spontaneous speaking. *Cognition* 2002;84(1):73–111. doi:10.1016/S0010-0277(02)00017-3. Abstract, §4.1.
59. Yang Y, Fairbairn C, Cohn JF. Detecting depression severity from vocal prosody. *IEEE Trans. Affective Computing* 2013;4(2):142–150. doi:10.1109/T-AFFC.2012.38. Table 2, §3.3.
60. Yamamoto M, Takamiya A, Sawada K, et al. Using speech recognition technology to investigate the association between timing-related speech features and depression severity. *PLoS ONE* 2020;15(9):e0238726. doi:10.1371/journal.pone.0238726. Results, Fig. 1 (medians read off the figure).
61. Seifpanahi M-S, Ghaemi T, Ghaleiha A, et al. The association between depression severity, prosody, and voice acoustic features in women with depression. *The Scientific World Journal* 2023;2023:9928446. doi:10.1155/2023/9928446. Results (no control group reported).
62. Roddy M, Harte N. Neural generation of dialogue response timings. *ACL 2020*, 2442–2452. doi:10.18653/v1/2020.acl-main.221. §4.
