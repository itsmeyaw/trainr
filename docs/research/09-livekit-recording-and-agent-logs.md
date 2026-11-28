# 09 — LiveKit recording, egress and agent logs for trainr

**Researched: 2026-11-28**

**Scope.** How to capture one trainr session on LiveKit so the scorer gets:

- the doctor's camera (≥720p, ≥25 fps) and unprocessed microphone as separate tracks;
- the patient agent's audio plus a per-utterance log timed as the doctor heard it;
- the doctor's screen layout and a gaze-calibration segment;
- one common clock (≲100 ms).

It covers Egress, the JS client SDK, LiveKit Agents (Python and Node), clock alignment and a proof-of-concept recipe. Versions current on 2026-11-28: LiveKit server 1.13.11, Egress 1.15.0, `livekit-client` 2.25.0, `livekit-agents` 1.9.0, `@livekit/agents` 1.11.0 [7][30]. Sources are docs.livekit.io (pages rendered 2026-11-28), LiveKit source code and release notes on GitHub, livekit.com/pricing and W3C specs. I called no LiveKit API. **UNVERIFIED** = not confirmed from a primary source; "opinion" = my recommendation.

---

## TL;DR

1. **New unified Egress API.** `StartEgress` takes one source — `template` (Chrome-rendered room layout), `web` (any URL) or `media` (SDK tracks, no browser) — plus outputs and storage. The five `Start*Egress` calls are deprecated; self-hosting needs server ≥ 1.13.5 [1][2].
2. **Doctor video: `MediaSource` + `PASSTHROUGH`** — no video re-encode (VP8/VP9 → WebM, H.264 → MP4). Egress requests the top layer [9] but records only what the browser sends: **publish the camera with simulcast off** (VP8, 720p30, ~3 Mbps).
3. **Egress always re-encodes audio** (stereo Opus, 48 kHz), fills gaps with silence and time-stretches to correct drift [2][7][8] — fine for timing, not for voice-quality measures.
4. **Conversation audio:** one audio-only `MediaSource` with `AudioConfig` routes puts the agent left and the doctor right on one server timeline [2][3].
5. **Server time ≠ heard time.** Agent timestamps mark when frames reach the agent's own track; network delivery is excluded [23][29]. → **Record a local stereo file in the doctor's browser** (raw mic L, agent as played R), so interruptions and latencies come from one clock without network bias.
6. **Sync metadata:** egress `started_at`/`ended_at` (Unix ns, egress host) in `FileInfo` and a `{egress_id}.json` manifest [2][8]; agent `created_at` (Unix s; Node ms) [29][31]; browser `performance.timeOrigin + now()`. Align via RPC clock pings plus audio cross-correlation (§4).
7. **Utterance log:** `conversation_item_added` yields `ChatMessage`s with `interrupted`, text truncated to what "the user heard", and per-turn timestamps and latencies [20][21][23]. `ctx.make_session_report()` exports everything, also self-hosted [23]. Session-level `metrics_collected` is deprecated [20].
8. **Agent insights (Cloud only)** keeps agent-side audio (OGG Opus, user/agent channels, after noise cancellation), transcripts, traces and metrics for 30 days, exportable via dashboard, CLI or API [24][26] — for debugging, not as the recording of record.
9. **Processing off:** browser `echoCancellation`, `noiseSuppression`, `autoGainControl`, `voiceIsolation` = `false` [16]; agent-side Krisp/ai-coustics doesn't affect Egress [15][24]; agent `aec_warmup_duration=None` (default: barge-ins ignored for the first 3 s of agent speech) [29].
10. **Cost:** on Cloud (Ship, after included minutes) ~$0.001/min passthrough and $0.005/min audio-only; the free Build plan allows 2 concurrent egresses, i.e. one session at a time [12][13]. Self-hosted Egress is free but needs Redis and ~4 CPU / 4 GB per instance [11].

---

## Egress options

| Type (API) | Records | Video re-encoded? | Formats | Quality control | Sync metadata | Fit for trainr |
|---|---|---|---|---|---|---|
| `TemplateSource` (was RoomComposite) | Server-rendered room layout, mixed audio. Stops with the room | Yes | MP4, OGG (audio-only), HLS, RTMP/SRT, JPEG | preset/`advanced` (default H.264 720p30 3 Mbps). Tiles may get downsized layers | `FileInfo` + manifest | Low: not the doctor's real screen, tiles downscaled, audio mixed. Review video only |
| `WebSource` (was Web) | Any URL in Chrome | Yes | Same | Same | `started_at` = pipeline start | No |
| `MediaSource.participant_video` + `audio` (was Participant) | One participant's camera/screen + routed audio. Handles mutes | Yes (H.264) | MP4, OGG, HLS, RTMP/SRT, WebSocket (audio) | width/height/fps/bitrate | A/V synced by the sync engine | Medium: one A/V file, but re-encoded |
| `MediaSource.video_track_id` + `audio` (was TrackComposite) | One video track + routed audio. Tracks must already be published | Yes | Same | Same | Same | Medium |
| `MediaSource` + `PASSTHROUGH` (was Track) | Exactly one track → one file | **No** (audio → stereo Opus/OGG) | H.264→MP4, VP8/VP9→WebM, audio→OGG | Whatever the browser publishes | `FileInfo` + manifest. PTS from RTP (variable frame rate) | **High: doctor camera** |
| `MediaSource` audio-only + `AudioConfig.routes` | Selected tracks, participants or kinds, mixed into L, R or both | n/a | OGG (example), MP3. MP4/AAC **UNVERIFIED** | `audio_bitrate` (default 128 kbps) | One timeline for all routed tracks | **High: agent L / doctor R** |
| Auto egress (`CreateRoom.egress.room/participant/tracks`) | Composite, every participant or every track, automatically | Per type | Per type | Per type | One manifest per file | Zero-code fallback. Per-track files have separate time zeros |
| WebSocket stream | Live `pcm_s16le` audio, 48 kHz | n/a | PCM | — | Arrival only | Live analysis only |

Sources: [1]–[6], [8], [35].

---

## Details

### 1. Egress

**Sources and outputs.** `MediaSource` takes either `video_track_id` or `participant_video`, plus an `audio` field (`AudioConfig`) [2].

- Each `AudioRoute` matches a `track_id`, `participant_identity` or `participant_kind`, and mixes the match into `AUDIO_CHANNEL_LEFT`, `RIGHT` or `BOTH`.
- The first matching route wins.
- `capture_all` sends unmatched audio to both channels.

`PASSTHROUGH` needs exactly one track and one `FileOutput` with `file_type` unset, and allows no stream, segment or image outputs [2][3]. Transcoded requests allow one file, one stream and one segment output plus any number of image outputs [5]. Auto egress is still configured on `CreateRoom` [6].

**Video quality.** Egress joins as an `EGRESS` participant and subscribes only to the tracks it needs [1]; its Go SDK requests `VideoQuality_HIGH` by default, while composites request per-cell dimensions [8][9]. `adaptiveStream` (a browser-subscriber option) and Dynacast (pauses unconsumed layers) don't limit Egress [14][16].

- **The publisher is the real limit.** With default simulcast (h180 and h360 below the top layer [16]), a congested uplink makes the browser send a lower layer, which Egress records (libwebrtc behaviour, **UNVERIFIED** for current Chrome). Without simulcast the single layer degrades gradually per `degradationPreference` (camera default `maintain-framerate`) [16].
- **Passthrough keeps whatever arrives**: RTP-timed variable frame rate, gaps after loss or mutes, mid-stream resolution changes. Prefer VP8/WebM; resolution changes in H.264/MP4 passthrough are an **UNVERIFIED** risk. Egress ≥ 1.14 re-requests missing keyframes [7].

**Audio.** All audio, passthrough included, is decoded and re-encoded as stereo Opus, so a mono source becomes two identical channels [2][4]. Decoding runs at 48 kHz [8]. The docs give a 44.1 kHz `audio_frequency` default [2], which presumably applies only to AAC/MP3 (**UNVERIFIED**). Since v1.14 the sync engine fills gaps with silence and corrects drift with "audio tempo control" (GStreamer `pitch`). v1.15 fixed A/V drift in mixed audio [7][8].

**Timing metadata.** `EgressInfo`, `FileInfo`, `SegmentsInfo` and `ImagesInfo` carry `started_at`, `ended_at` and `duration`, all int64 ns [2].

- **What `started_at` means.** For `MediaSource` egress it is the egress host's wall-clock time when the first packet of any captured track arrived [8][9].
- **Shared timeline.** Tracks in one egress share a timeline built from RTCP sender-report NTP times plus an estimate of one-way delay [9]. The SFU re-stamps sender reports sent to subscribers with its own clock unless it is in passthrough mode [10]. Which mode is the default is **UNVERIFIED**.
- **Manifest.** On `COMPLETE` or `LIMIT_REACHED`, Egress uploads `{egress_id}.json` next to the output, with `egress_id`, room, `started_at`/`ended_at`, publisher and track identifiers, `files[]` and per-image timestamps [8].
- **Final values.** `ListEgress` shows only active egresses [2]; read final values from the manifest or the `egress_ended` webhook [12].

**Storage.** `StorageConfig` is set per request or per output. S3 accepts `session_token` (temporary credentials) and `force_path_style` (non-AWS stores); `assume_role_arn` is Enterprise-only on Cloud [13]. Cloud has no local storage, and the bucket's region decides data residency [2][5].

**Cloud vs self-hosted.**

| Plan | Included / month | Concurrent egresses | Then: video / audio-only / track egress |
|---|---|---|---|
| Build (free) | 60 transcode + 60 track-egress min | 2 | — |
| Ship | 600 + 600 min | 100 | $0.02 / $0.005 / $0.001 per min |
| Scale | 8,000 + 8,000 min | 500 | $0.015 / $0.004 / $0.001 per min |

- **Cloud** [12][13]: file outputs stop after 3 h with `LIMIT_REACHED`. Passthrough is presumably billed as track egress (**UNVERIFIED**).
- **Self-hosted** [7][11]: Egress is a separate service plus Redis. Plan about 4 CPU / 4 GB per instance; composites use 2–6 CPU. Run v1.15 or later.

**Pitfalls.**

- Requests by track ID need the track already published [6]. Start Egress before calibration.
- Files upload only at the end. Since v1.14, an egress that loses the room is marked failed but still uploads what it has [7].
- Server-side subscription managers must skip `EGRESS` participants [1].

### 2. Doctor web client (`livekit-client` 2.25)

**Microphone.** `AudioCaptureOptions` offers `echoCancellation`, `noiseSuppression`, `autoGainControl`, `voiceIsolation`, `channelCount`, `sampleRate`, `latency` and `processor` [16]. `voiceIsolation` is experimental and overrides `noiseSuppression` where supported.

LiveKit recommends keeping AEC and noise suppression on [15]. trainr turns them off and requires wired headphones instead.

- Frontend Krisp runs only if you add `@livekit/krisp-noise-filter` [15].
- Agent-side noise cancellation filters only the agent's own copy of the input. LiveKit names Egress as the way to get audio "before noise cancellation" [24].
- Publishing defaults for mono audio: DTX and RED on, preset `music` (48 kbps). `musicHighQuality` is 96 kbps [16][17].
- Set `dtx:false` and 96 kbps, and log `getSettings()`.
- OS or headset signal processing stays outside the browser's control (**UNVERIFIED** per platform).

**Camera.** `h720` is 1280×720 at 1.7 Mbps and 30 fps; `h1080` is 3 Mbps [17]. The default codec is VP8. `backupCodec` matters only for VP9, AV1 and H.265 [16].

- Opinion: 720p30 at about 3 Mbps, VP8, `simulcast:false`.
- Every 2 s, log `LocalVideoTrack.getSenderStats()`: `frameWidth`, `frameHeight`, `framesPerSecond`, `qualityLimitationReason`, `qualityLimitationDurations` and `targetBitrate` [16].

**When the agent's audio actually plays.** No public SDK event reports it: `TrackEvent.AudioPlaybackStarted` is `@internal` and only signals that the `<audio>` element's `play()` succeeded (autoplay detection), not per-utterance playout [16][17]. The agent's `playback_started` and `started_speaking_at` fire when frames reach its own track; `playback_latency` "doesn't account for network delivery to the client" [29]. Browser signals:

- **`getSynchronizationSources()`**: per-frame delivery time on the `performance` clock plus `rtpTimestamp` [32]. The SDK has no public receiver accessor [16]; reachability **UNVERIFIED**.
- **`inbound-rtp` stats**: `totalAudioEnergy`, `jitterBufferDelay`, `concealedSamples`, `estimatedPlayoutTimestamp` (the sender's — here the SFU's — NTP "current time") [33][16].
- **`lk.transcription` text stream**: synced to agent playout and truncated on interruption. With `use_tts_aligned_transcript` and `json_format`, chunks carry `start_time`/`end_time` relative to the turn start — per word for Cartesia, ElevenLabs, Rime and Speechify, per sentence otherwise [22].

Most robust: tap the received track into the local recording (§5) and detect onsets offline. Bluetooth adds ~100–300 ms output latency (**UNVERIFIED**): require wired headphones and log `AudioContext.outputLatency`.

**Layout and calibration.** Run fullscreen. At start and on every resize (`ResizeObserver`), log the patient tile's `getBoundingClientRect()`, `devicePixelRatio`, viewport and screen size, and window position. The overlay shows three targets for ~6 s each — a camera marker at the top edge, the patient tile, the notes area — and logs `t_on` at the first `requestAnimationFrame` after drawing. Add one "pa" or clap as an A/V sync check.

**Local recording vs egress for the doctor's video (opinion).**

| | Egress passthrough | Local `MediaRecorder` + upload |
|---|---|---|
| Quality | Same as the WebRTC stream (~3 Mbps). Degrades on a poor uplink or busy CPU | Network-independent (e.g. VP9 at 6–8 Mbps). Still CPU-bound, because a second encoder runs |
| Timing | Server timeline, RTP PTS | Browser clock, container PTS |
| Complexity | One API call, nothing to upload | 0.5–1.5 GB per 20 min to upload, crash/resume logic, codec support varies by browser |

Make egress the default, and record both in the pilot to compare them. The effect of WebRTC bitrate on AU and gaze accuracy is still an open question [36].

Audio is different: always record it locally. The file is small, captured before the network, and timed as the doctor heard it. Chrome can even record PCM (`audio/webm;codecs=pcm`) [34].

### 3. LiveKit Agents (Python 1.9, Node 1.11)

Python events carry `created_at = time.time()` in seconds. Node's `ChatMessage.createdAt` is `Date.now()` in milliseconds [29][31].

| Event | Key fields | Use |
|---|---|---|
| `user_input_transcribed` | `transcript`, `is_final`, `speaker_id`, `language` | Agent STT (not the scorer's ASR) |
| `user_state_changed` | `new_state`; **`speech_timestamp`** = "Unix time of user speech start or end, often backdated" | Doctor onsets as the agent saw them (after uplink) |
| `agent_state_changed` | `initializing`/`idle`/`listening`/`thinking`/`speaking`; mirrored to the `lk.agent.state` attribute | Visible in the client too |
| `speech_created` | `source`, `speech_handle` (`id`, `interrupted`, `chat_items`, `add_done_callback`) | Utterance ↔ message link |
| `conversation_item_added` | `ChatMessage`: `id`, `role`, text, `interrupted`, `created_at`, `metrics` | Main utterance log |
| `overlapping_speech` | `is_interruption`, `overlap_started_at`, `detection_delay`, `probability` | Backchannel vs barge-in |
| `agent_false_interruption` | `resumed` | Agent resumed after a false barge-in |
| `session.output.audio` `playback_started`/`playback_finished` | `playback_position` (s), `interrupted`, `synchronized_transcript` | Where the cut happened (low-level, undocumented) |

`ChatMessage.metrics` holds `started_speaking_at`, `stopped_speaking_at`, `transcription_delay`, `end_of_turn_delay`, `llm_node_ttft`, `tts_node_ttfb`, `e2e_latency` and `playback_latency`. `overlapping_speech` requires adaptive interruption handling. Sources: [20][23][29].

**Docs conflict.** The turns guide uses a `user_interruption_detected` event [21]. The events reference and a search of the Python source show only `overlapping_speech` [20][29].

**Interruptions.** The agent stops and truncates its history to "only the portion of the speech that the user heard" [21]. The cut comes from agent-side playback [29], so it may keep in-flight words the doctor never heard (my inference), and the full intended text isn't stored — log `say()` texts and the `TimedString`s in `transcription_node` if needed [22]. Adaptive interruption handling (default on Cloud and in dev mode with an STT) may treat short overlaps as backchannels and keep talking, and after a false interruption the agent may resume [21]. Freeze these settings per study; the session report records them [23].

**Export.**

- `session.history.to_dict(exclude_timestamp=False)`. Timestamps are excluded by default [29].
- `ctx.make_session_report().to_dict()`, called in `on_session_end`, returns IDs, history, all events, options, `audio_recording_path` and `audio_recording_started_at`. It runs in-process, so it also works self-hosted [23][29]. In Node, use `ctx.makeSessionReport()`.

**Observability (LiveKit Cloud).** Agent insights needs a project setting and Agents ≥ 1.3.0 (Python) or ≥ 1.0.18 (Node). It doesn't work with self-hosted media servers [24].

- **What gets recorded.** `record=` on `session.start()` switches audio, transcript, traces and logs on or off. The choice is fixed at session start [25].
- **The ZIP download** holds `traces.json`, `logs.json`, `metrics.json`, `chat_history.json` and `audio.oga`. The audio has user and agent on separate channels, is recorded after noise cancellation, and agent audio stops at interruptions [24].
- **API and CLI.** The Cloud API and `lk analytics` return transcripts with per-message `startedSpeakingAt`, `stoppedSpeakingAt`, `interrupted` and latencies. They also return a signed recording URL with `recordingStartedAt` [26].
- **Retention and scope.** Data is kept for 30 days [24]. Agent insights is a separate pipeline from Egress [28].

**Latency.** Per-turn `e2e_latency` runs from user end-of-speech to agent response start, both measured at the agent. Its stages are STT delay, end-of-turn, LLM TTFT, TTS TTFB, tool calls and realtime TTFT [23][27]. Realtime models leave `llm_node_ttft` and `tts_node_ttfb` empty [23]. The latency the doctor perceives is roughly `e2e_latency` + uplink + downlink + jitter buffers (my inference). Measure it on the local file instead.

### 4. Clock alignment

| Stream | Clock | Notes |
|---|---|---|
| Egress files | Media PTS; t=0 ≙ `started_at` (egress host, ns) | Tracks inside one egress share an RTCP-SR/OWD timeline [9] |
| Agent | Host `time.time()` (s) / `Date.now()` (ms) | Insights: `recordingStartedAt` [26] |
| Browser | `performance.timeOrigin + now()` (ms) | `AudioContext.getOutputTimestamp()` maps audio time onto it; WebRTC SSRC timestamps use it [32] |

**Method (opinion).**

1. **Conversation timeline = the local stereo file.** Both channels are mixed in one `AudioContext`, so they share one sample clock. The remaining bias is the input path plus the output path (device and browser buffering), about 20–60 ms with wired headsets (**UNVERIFIED**). Log `baseLatency` and `outputLatency`.
2. **Client ↔ agent: RPC clock pings** (`performRpc` / `register_rpc_method` [19]). Ping at start, every 60 s and at the end. Keep the minimum-RTT sample and fit offset plus drift. The error is at most RTT/2.
3. **Egress ↔ local.** Cross-correlate the doctor channel: local L against `conversation.ogg` R. The lag includes the uplink delay.
   - **Video** follows from the `started_at` difference between E1 and E2. Both are server clocks, and their agreement is **UNVERIFIED**, so check it with the "pa" or clap marker.
   - **Frame metadata** (experimental) is an alternative: a `userTimestamp` in µs on each published frame. Whether Egress keeps it is **UNVERIFIED** [18].
4. **Agent utterances ↔ local.** Map each utterance with the RPC offset, then snap it to its onset in local R. The residual is the per-utterance downlink delay; keep it as a QC metric.

Expected precision is 1–10 ms between audio streams and about one frame for video (**UNVERIFIED** until the pilot), well inside ≲100 ms. Without snapping, the agent log is off from what the doctor heard by the network delay, about 50–250 ms (**UNVERIFIED**).

---

## 5. Recommended capture recipe

**Flow.**

1. The backend creates the room and the token, and dispatches the agent with the session ID `sid`.
2. The client publishes the mic and camera.
3. The agent starts its `session`, which publishes the agent audio.
4. The agent starts E1 (camera passthrough) and E2 (agent L / doctor R). Once both are `ACTIVE`, it sets the participant attribute `trainr.rec=on`.
5. The client starts the local recorder, the clock pings and calibration, then calls RPC `trainr.begin`.
6. The agent plays the patient.
7. At the end, the client uploads, and the agent stops the egresses and writes its report.

**Client (TypeScript).** Helpers and imports are omitted. Create the `AudioContext` after a user gesture.

```ts
const now = () => performance.timeOrigin + performance.now();
const log = (ev: string, d: object = {}) => events.push({ t: now(), ev, ...d });
const room = new Room({ publishDefaults: {
  simulcast: false, videoCodec: 'vp8', videoEncoding: { maxBitrate: 3_000_000, maxFramerate: 30 },
  dtx: false, audioPreset: { maxBitrate: 96_000 } } });
await room.connect(LK_URL, token);
const micPub = await room.localParticipant.setMicrophoneEnabled(true, { echoCancellation: false,
  noiseSuppression: false, autoGainControl: false, voiceIsolation: false, channelCount: 1 });
await room.localParticipant.setCameraEnabled(true, { resolution: VideoPresets.h720.resolution });
log('mic_settings', micPub!.track!.mediaStreamTrack.getSettings());   // must show false/false/false

// local stereo file: L = raw mic, R = agent audio as played in this page
const ac = new AudioContext({ sampleRate: 48000 });
const merge = ac.createChannelMerger(2), dest = ac.createMediaStreamDestination();
merge.connect(dest);
const tap = (t: MediaStreamTrack, ch: number) => ac.createMediaStreamSource(new MediaStream([t])).connect(merge, 0, ch);
tap(micPub!.track!.mediaStreamTrack, 0);
room.on(RoomEvent.TrackSubscribed, (t, _p, who) => { if (who.isAgent && t.kind === Track.Kind.Audio) tap(t.mediaStreamTrack, 1); });
const rec = new MediaRecorder(dest.stream, { mimeType: 'audio/webm;codecs=opus', audioBitsPerSecond: 256_000 });
rec.onstart = () => log('local_rec_start', { ...ac.getOutputTimestamp(), base: ac.baseLatency, out: ac.outputLatency });
rec.ondataavailable = (e) => uploadChunk(e.data);           // presigned PUT per 5 s chunk

room.on(RoomEvent.ParticipantAttributesChanged, async (ch, p) => {
  if (!p.isAgent || ch['trainr.rec'] !== 'on') return;
  rec.start(5000);
  const ping = async () => { const t0 = now(); const a = await room.localParticipant.performRpc(
    { destinationIdentity: p.identity, method: 'trainr.clock', payload: '' }); log('clock', { t0, t1: now(), agent_s: +a }); };
  for (let i = 0; i < 10; i++) await ping();
  setInterval(ping, 60_000);
  await runCalibration(log);              // camera → tile → notes; logs calib_on/off with target rects
  await room.localParticipant.performRpc({ destinationIdentity: p.identity, method: 'trainr.begin', payload: '' });
});
new ResizeObserver(() => { const r = tile.getBoundingClientRect(); log('layout', { x: r.x, y: r.y, w: r.width,
  h: r.height, dpr: devicePixelRatio, vw: innerWidth, vh: innerHeight, sw: screen.width, sh: screen.height,
  fs: !!document.fullscreenElement }); }).observe(tile);
setInterval(async () => log('tx_video', { s: await room.localParticipant
  .getTrackPublication(Track.Source.Camera)?.videoTrack?.getSenderStats() }), 2000);
```

Also tap agent audio that was subscribed before the handler was registered, and log every `lk.transcription` segment with its receive time. If React components already registered a handler for that topic, log from inside that handler, because a topic takes one handler (**UNVERIFIED**).

**Agent (Python, `livekit-agents` 1.9, inside the `rtc_session` entrypoint).**

```python
session = AgentSession(stt=..., llm=..., tts=..., aec_warmup_duration=None, use_tts_aligned_transcript=True)
await session.start(agent=Patient(), room=ctx.room, record=False)   # True keeps a Cloud insights copy
w = jsonl(f"/data/{sid}/agent/events.jsonl")    # w(ev, **kw) appends {"t": time.time(), "ev": ev, ...}

@ctx.room.local_participant.register_rpc_method("trainr.clock")
async def _clock(_: rtc.RpcInvocationData) -> str:
    return repr(time.time())

doctor = await ctx.wait_for_participant()
cam = await first_pub(doctor, rtc.TrackSource.SOURCE_CAMERA)       # polls doctor.track_publications
await first_pub(doctor, rtc.TrackSource.SOURCE_MICROPHONE)
store = api.StorageConfig(s3=api.S3Upload(bucket=B, region="eu-central-1",
                                          access_key=K, secret=S, session_token=T))
e1 = await ctx.api.egress.start_egress(api.StartEgressRequest(room_name=sid,
    media=api.MediaSource(video_track_id=cam.sid), preset=api.EncodingOptionsPreset.PASSTHROUGH,
    outputs=[api.Output(file=api.FileOutput(filepath=f"{sid}/egress/doctor_cam"))], storage=store))
e2 = await ctx.api.egress.start_egress(api.StartEgressRequest(room_name=sid,
    media=api.MediaSource(audio=api.AudioConfig(routes=[
        api.AudioRoute(participant_kind=api.ParticipantInfo.Kind.AGENT,
                       channel=api.AudioChannel.AUDIO_CHANNEL_LEFT),
        api.AudioRoute(participant_identity=doctor.identity,
                       channel=api.AudioChannel.AUDIO_CHANNEL_RIGHT)])),
    outputs=[api.Output(file=api.FileOutput(file_type=api.EncodedFileType.OGG,
                                            filepath=f"{sid}/egress/conversation.ogg"))], storage=store))
# poll list_egress(api.ListEgressRequest(room_name=sid, active=True)) until both are EGRESS_ACTIVE, then:
await ctx.room.local_participant.set_attributes({"trainr.rec": "on"})

@session.on("conversation_item_added")
def _item(e):
    m = e.item
    if getattr(m, "type", "") == "message":
        w("item", id=m.id, role=m.role, text=m.raw_text_content, interrupted=m.interrupted,
          created_at=m.created_at, metrics=m.metrics)

session.on("agent_state_changed", lambda e: w("agent_state", new=e.new_state, at=e.created_at))
session.on("user_state_changed", lambda e: w("user_state", new=e.new_state, speech_ts=e.speech_timestamp))
session.on("overlapping_speech", lambda e: w("overlap", **e.model_dump(exclude={"speech_input", "probabilities"})))
session.output.audio.on("playback_finished", lambda e: w("playback_end", pos=e.playback_position,
                        interrupted=e.interrupted, heard=e.synchronized_transcript))
# on_session_end: stop_egress for e1 and e2, then dump ctx.make_session_report().to_dict()
```

**Session folder** (`s3://…/sessions/{sid}/`).

```text
manifest.json
egress/doctor_cam.webm   egress/EG_….json     # E1 passthrough + its egress manifest
egress/conversation.ogg  egress/EG_….json     # E2: L = agent, R = doctor (server timeline)
client/local_audio.webm  client/events.jsonl  # L = raw mic, R = agent as played; clock/layout/calib/stats
agent/events.jsonl       agent/session_report.json
derived/alignment.json                         # written by the aligner
```

```json
{ "schema": "trainr.capture/0.1", "session_id": "…", "room": {"name": "…", "sid": "RM_…"},
  "versions": {"livekit_client": "2.25.0", "livekit_agents": "1.9.0", "egress": "cloud"},
  "doctor": {"identity": "…", "user_agent": "…", "mic_label": "…", "headphones": "wired|bt|unknown"},
  "clock": {"reference": "client_perf_ms", "agent_offset_ms": 0.0, "agent_drift_ppm": 0.0, "min_rtt_ms": 0.0},
  "files": [
    {"path": "egress/doctor_cam.webm", "kind": "video", "egress_id": "EG_…", "track_id": "TR_…", "codec": "vp8",
     "started_at_ns": 0, "ended_at_ns": 0, "offset_ms": 0.0, "offset_method": "started_at+xcorr"},
    {"path": "egress/conversation.ogg", "kind": "audio", "channels": {"L": "agent", "R": "doctor"},
     "egress_id": "EG_…", "started_at_ns": 0, "offset_ms": 0.0, "offset_method": "xcorr_doctor"},
    {"path": "client/local_audio.webm", "kind": "audio", "channels": {"L": "doctor_mic_raw", "R": "agent_as_played"},
     "rec_start_ms": 0.0, "base_latency_s": 0.0, "output_latency_s": 0.0}],
  "calibration": [{"target": "camera|patient_tile|notes", "t_on_ms": 0.0, "t_off_ms": 0.0, "rect_css": [0, 0, 0, 0]}],
  "qc": {"aec_ns_agc_off": true, "pct_time_below_720p": 0.0, "min_fps": 0.0, "mic_agent_leak": false} }
```

---

## 6. Risks, caveats, open questions

- **Clocks.** LiveKit doesn't document how its Cloud egress and agent hosts are synchronised (**UNVERIFIED**). Validate every session with the "pa" or clap marker and with cross-correlation.
- **Video fidelity.** How about 3 Mbps WebRTC VP8 affects AU and gaze results, compared with local high-bitrate video, is unknown [36]. A/B both in the pilot.
- **Audio fidelity.** Egress audio has been through browser Opus (96 kbps), packet-loss concealment, re-encoding and possibly time-stretching [7][8]. Use the local file for paralinguistics. Opus at 256 kbps is still lossy; PCM costs about 460 MB per 20 min.
- **Truncation.** The agent's "heard" truncation and timestamps are agent-side (§3). The ground truth is local R.
- **Start-up order.**
  - Calibration that runs before Egress is `ACTIVE` is lost.
  - The first 3 s of agent speech are uninterruptible unless `aec_warmup_duration=None` [29].
- **Browser.**
  - PCM recording and `outputLatency` are Chromium-specific [34]. Safari has no WebM recording.
  - OS-level processing and Bluetooth latency can't be controlled. Detect mic↔agent leakage from the L/R correlation.
- **Data protection.**
  - Agent insights keeps the doctor's voice and transcripts at LiveKit for 30 days, readable by project admins [24][26]. Use `record=False` unless debugging [25].
  - HIPAA and region pinning need the Scale plan [13].
  - Egress writes to your own bucket. Choose an EU region [5].
- **Docs vs code disagree** on:
  - the interruption event name [20][21];
  - `speech_created.source`: the docs list `tool_response`, but the code's `Literal` lacks it [20][29];
  - the `audio_frequency` default [2][8].
- **To watch.** The undocumented MCAP multi-track output and `ExportReplayRequest` in protocol main might later allow one-file or after-the-fact capture [35].
- **Open questions.**
  - In passthrough, is t=0 of `started_at` the first keyframe?
  - Do `AudioConfig` routes pick up tracks published after the egress starts?
  - Which billing class does `PASSTHROUGH` fall under?
  - Will the Python `AudioOutput` events stay public?

---

## References

All accessed 2026-11-28. "n.d." = no publication date shown; LiveKit docs pages state only "rendered 2026-11-28". Source-code entries refer to the default branch as of 2026-11-28.

1. *Egress overview*. LiveKit Docs. https://docs.livekit.io/transport/media/ingress-egress/egress.md — n.d.
2. *Egress API*. LiveKit Docs. https://docs.livekit.io/reference/other/egress/api.md — n.d.
3. *Egress examples*. LiveKit Docs. https://docs.livekit.io/reference/other/egress/examples.md — n.d.
4. *Track egress*. LiveKit Docs. https://docs.livekit.io/transport/media/ingress-egress/egress/track.md — n.d.
5. *Output and streaming options*. LiveKit Docs. https://docs.livekit.io/transport/media/ingress-egress/egress/outputs.md — n.d.
6. *Participant & TrackComposite egress*; *RoomComposite & web egress*; *Auto egress*. LiveKit Docs. https://docs.livekit.io/transport/media/ingress-egress/egress/participant.md ; https://docs.livekit.io/transport/media/ingress-egress/egress/composite-recording.md ; https://docs.livekit.io/transport/media/ingress-egress/egress/autoegress.md — n.d.
7. *Releases* v1.13.0, v1.14.0, v1.14.1, v1.15.0. livekit/egress, GitHub. https://github.com/livekit/egress/releases — 2026-05-28, 2026-08-06, 2026-08-14, 2026-10-06.
8. Source: `pkg/config/manifest.go`, `pkg/config/encoding.go`, `pkg/pipeline/controller.go`, `pkg/pipeline/builder/audio.go`, `pkg/pipeline/source/sdk.go`. livekit/egress. https://github.com/livekit/egress — main, 2026-11-28.
9. Source: `publication.go`, `pkg/synchronizer/sessiontimeline.go`, `pkg/synchronizer/participantclock.go`. livekit/server-sdk-go. https://github.com/livekit/server-sdk-go — main, 2026-11-28.
10. Source: `pkg/sfu/rtpstats/rtpstats_sender.go`. livekit/livekit. https://github.com/livekit/livekit — master, 2026-11-28.
11. *Egress* (self-hosting). LiveKit Docs. https://docs.livekit.io/transport/self-hosting/egress.md — n.d.
12. *Quotas and limits*. LiveKit Docs. https://docs.livekit.io/deploy/admin/quotas-and-limits.md — n.d.
13. *Pricing* (Markdown version). LiveKit. https://livekit.com/pricing.md — n.d.
14. *Codecs and more*. LiveKit Docs. https://docs.livekit.io/transport/media/advanced.md — n.d.
15. *Noise & echo cancellation*. LiveKit Docs. https://docs.livekit.io/transport/media/noise-cancellation.md — n.d.
16. *LiveKit JS Client SDK* API reference (v2.25.0): `AudioCaptureOptions`, `TrackPublishDefaults`, `RoomOptions`, `TrackEvent`, `RemoteAudioTrack`, `LocalVideoTrack`, `VideoSenderStats`, `RemoteParticipant`. https://docs.livekit.io/reference/client-sdk-js/ — v2.25.0 released 2026-11-20.
17. Source: `src/room/track/options.ts` (`AudioPresets`, `VideoPresets`), `src/room/events.ts`, `src/room/track/Track.ts`. livekit/client-sdk-js. https://github.com/livekit/client-sdk-js — main, 2026-11-28.
18. *Frame metadata*. LiveKit Docs. https://docs.livekit.io/transport/media/frame-metadata.md — n.d.
19. *Remote procedure calls*. LiveKit Docs. https://docs.livekit.io/transport/data/rpc.md — n.d.
20. *Events and error handling*. LiveKit Docs. https://docs.livekit.io/reference/agents/events.md — n.d.
21. *Turns overview*. LiveKit Docs. https://docs.livekit.io/agents/logic/turns.md — n.d.
22. *Text and transcriptions*. LiveKit Docs. https://docs.livekit.io/agents/multimodality/text.md — n.d.
23. *Data hooks*. LiveKit Docs. https://docs.livekit.io/testing/observability/data.md — n.d.
24. *Agent insights*. LiveKit Docs. https://docs.livekit.io/testing/observability/insights.md — n.d.
25. *Session recording options*. LiveKit Docs. https://docs.livekit.io/reference/agents/session-recording-options.md — n.d.
26. *Session observability* (LiveKit Cloud API). LiveKit Docs. https://docs.livekit.io/reference/api/projects/sessions/observability.md — n.d.
27. *Session traces and metrics*. LiveKit Docs. https://docs.livekit.io/reference/agents/session-traces.md — n.d.
28. *Record audio and video*. LiveKit Docs. https://docs.livekit.io/testing/observability/recording.md — n.d.
29. Source: `voice/events.py`, `voice/io.py`, `voice/speech_handle.py`, `voice/agent_session.py`, `llm/chat_context.py`, `job.py`, `inference/interruption.py`. livekit/agents. https://github.com/livekit/agents — main, 2026-11-28.
30. Release pages: livekit-agents 1.9.0 and 1.8.10; @livekit/agents 1.11.0; livekit-client 2.25.0; LiveKit server 1.13.11. GitHub. https://github.com/livekit/agents/releases ; https://github.com/livekit/agents-js/releases ; https://github.com/livekit/client-sdk-js/releases ; https://github.com/livekit/livekit/releases — 2026-11-25, 2026-10-29, 2026-11-25, 2026-11-20, 2026-10-25.
31. Source: `agents/src/llm/chat_context.ts`. livekit/agents-js. https://github.com/livekit/agents-js — main, 2026-11-28.
32. *WebRTC: Real-Time Communication in Browsers*, § `RTCRtpContributingSource`. W3C Editor's Draft. https://w3c.github.io/webrtc-pc/ — n.d. (living draft).
33. *Identifiers for WebRTC's Statistics API* (`estimatedPlayoutTimestamp`, `jitterBufferDelay`). W3C. https://w3c.github.io/webrtc-stats/ — n.d. (living draft).
34. `MediaRecorder-isTypeSupported.html` web test (`audio/webm;codecs=pcm`). Chromium. https://chromium.googlesource.com/chromium/src/+/main/third_party/blink/web_tests/fast/mediarecorder/MediaRecorder-isTypeSupported.html — main, 2026-11-28.
35. `livekit_egress.proto`, `livekit_room.proto`. livekit/protocol. https://github.com/livekit/protocol — main, 2026-11-28.
36. trainr research: `docs/research/01-visual-nonverbal-analysis.md`; `docs/research/02-audio-paralinguistics-and-conversation.md` — 2026-11-28.
