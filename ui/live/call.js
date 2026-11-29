// The live call for call.html when a Session is open (?session=<id>): web/src/components/interview-room.tsx without
// React. Same capture settings, stereo Recording, Calibration and client log, because `trainr ingest` reads them
// (kit/web/index.html). call.html keeps the look; this file only joins the room, records and reports back through `ui`.
import { createUploader } from "./uploader.js";
import { playRoomTone, ROOM_TONE } from "./room-tone.js";
import { mountFigure, momentFrom } from "./figure.js";

const { Room, RoomEvent, Track, VideoPresets } = window.LivekitClient;
const MIMES = ["video/webm;codecs=vp9,opus", "video/webm;codecs=vp8,opus", "video/webm"];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const signal = (msg) => new TextEncoder().encode(msg);

/* ui (from call.html):
   session            GET /api/sessions/{id}
   tile, figureBox, notesBox   elements: the patient tile, where the photo figure draws, the notes paper
   calibrate(now)     runs Vippy's calibration (the patient's face); returns [{target, t_start, t_end, x, y}] on the clock `now`
   state(s)           vippyState.show / hide, as call.html words them: "connecting" | "waiting" | null
   speaking(on), caption(text), selfView(track), needSound(allow), reconnecting(on), startCountdown(ms)
   saving({sent, total, retrying, error}, why), failed(message, retry), flushNotes() -> Promise<boolean>, done()
*/
export function startCall(ui) {
  const { session } = ui;
  const id = session.id;
  const c = session.case;
  const ac = ui.ac; // made in the click on "Start the call", so the browser lets the audio start

  const log = { session: id, case: session.case_id, user_agent: navigator.userAgent, events: [], calibration: [] };
  let t0 = null; // recorder start, performance clock (ms)
  const now = () => (performance.now() - (t0 ?? 0)) / 1000; // seconds on the Recording's clock
  const ev = (type, data = {}) => log.events.push({ t: t0 === null ? null : now(), type, ...data });
  const tone = ROOM_TONE.on ? playRoomTone(ac) : null;
  tone?.ready.then((on) => on && ev("room_tone_start", { gain_db: ROOM_TONE.gainDb }), (e) => ev("room_tone_failed", { error: e.message }));

  const merger = ac.createChannelMerger(2);
  const dest = ac.createMediaStreamDestination();
  merger.connect(dest);
  const tap = (track, ch) => ac.createMediaStreamSource(new MediaStream([track])).connect(merger, 0, ch);

  const room = new Room({
    adaptiveStream: false,
    dynacast: false,
    disconnectOnPageLeave: false,
    publishDefaults: { simulcast: false, videoCodec: "vp8", videoEncoding: { maxBitrate: 3_000_000, maxFramerate: 30 }, dtx: false, red: false },
  });
  let upload = { sent: 0, total: 0, retrying: false, error: null };
  let why = "ended";
  const uploader = createUploader(
    (seq, slice) => fetch(`/api/sessions/${encodeURIComponent(id)}/recording?seq=${seq}`, { method: "POST", body: slice, signal: AbortSignal.timeout(60_000) }),
    (s) => { upload = s; if (ending) ui.saving(s, why); },
  );
  const players = [];
  const figure = c.avatar ? mountFigure(ui.figureBox, c.avatar, ev) : null;
  let rec = null, patient = false, patientAudio = null, tapped = false, ending = false, dead = false, live = false;

  const layout = () => {
    const b = ui.tile.getBoundingClientRect();
    log.layout = {
      patient_tile: { x: b.x + window.screenX, y: b.y + window.screenY, w: b.width, h: b.height },
      window: { w: window.innerWidth, h: window.innerHeight },
      screen: { w: window.screen.width, h: window.screen.height },
      dpr: window.devicePixelRatio,
    };
    ev("layout", log.layout);
  };
  const resize = new ResizeObserver(layout);

  function teardown() {
    dead = true;
    resize.disconnect();
    if (rec && rec.state !== "inactive") rec.stop();
    void room.disconnect();
    players.forEach((el) => el.remove());
    figure?.stop();
    if (ac.state !== "closed") void ac.close();
  }

  async function end(reason = "ended") {
    if (ending || dead) return;
    ending = true;
    why = reason;
    ui.saving(upload, why);
    if (tone?.stop()) ev("room_tone_stop");
    try {
      figure?.summary();
      if (rec && rec.state !== "inactive") {
        ev("finish", { why });
        const r = rec;
        const stopped = new Promise((resolve) => (r.onstop = resolve));
        r.stop();
        await stopped; // the last slice is queued before onstop
      }
      resize.disconnect();
      const report = await patientAudio?.getRTCStatsReport().catch(() => undefined);
      report?.forEach((s) => {
        if (s.type === "inbound-rtp" && s.jitterBufferEmittedCount)
          ev("patient_audio", {
            jitter_buffer_s: s.jitterBufferDelay / s.jitterBufferEmittedCount,
            jitter_target_s: s.jitterBufferTargetDelay / s.jitterBufferEmittedCount,
            jitter_minimum_s: s.jitterBufferMinimumDelay / s.jitterBufferEmittedCount,
          });
        if (s.type === "media-playout" && s.totalSamplesCount) ev("patient_playout", { playout_s: s.totalPlayoutDelay / s.totalSamplesCount });
      });
      await uploader.drain();
      if (upload.error) throw new Error(upload.error);
      await window.trainr.putClientLog(log);
      await room.localParticipant.publishData(signal("end"), { reliable: true, topic: "trainr" }).catch(() => {});
      await room.disconnect();
      if (!(await ui.flushNotes())) throw new Error("Your notes could not be saved.");
      // A retry after a lost response finds the Session already in the note phase.
      await window.trainr.endInterview().catch(async (e) => {
        const d = await window.trainr.session();
        if (d.status === "interview") throw e;
      });
      teardown();
      ui.done();
    } catch (e) {
      ending = false; // "Try again" runs the remaining steps
      ui.failed(e.message, () => end(why));
    }
  }

  room.on(RoomEvent.TrackSubscribed, (track, publication) => {
    patient = true;
    if (track.kind === Track.Kind.Audio) {
      players.push(document.body.appendChild(track.attach()));
      if (publication.trackName === "patient_filler") {
        tap(track.mediaStreamTrack, 1); // breaths and "um"s: heard, so recorded too, in the Patient's channel
      } else if (!tapped) {
        tap(track.mediaStreamTrack, 1); // right channel = the Patient as heard
        patientAudio = track;
        tapped = true;
        figure?.patientAudio(track.mediaStreamTrack);
      }
    }
  });
  const agentState = () => {
    const states = [...room.remoteParticipants.values()].map((p) => p.attributes["lk.agent.state"]);
    ui.speaking(states.includes("speaking"));
    figure?.state(states.find(Boolean) ?? "listening");
  };
  room.on(RoomEvent.ParticipantAttributesChanged, agentState);
  room.on(RoomEvent.ParticipantDisconnected, agentState);
  room.on(RoomEvent.DataReceived, (payload, _from, _kind, topic) => {
    if (topic !== "trainr.avatar" || !figure) return;
    try {
      const m = JSON.parse(new TextDecoder().decode(payload));
      if (m.type === "avatar" && m.signals && typeof m.signals === "object") {
        figure.update({ signals: m.signals, habits: m.habits ?? null, glide: Number(m.glide) || 0 });
      } else {
        const mo = momentFrom(m);
        if (mo) figure.moment(mo);
      }
    } catch {
      // not a message for the figure
    }
  });
  room.registerTextStreamHandler("lk.transcription", async (reader, { identity }) => {
    if (identity === room.localParticipant.identity) return; // captions show the Patient only
    let text = "";
    try {
      for await (const chunk of reader) {
        text += chunk;
        ui.caption(text);
      }
    } catch {
      // the call ended mid-line
    }
  });
  room.on(RoomEvent.AudioPlaybackStatusChanged, () => {
    if (!room.canPlaybackAudio) ui.needSound(() => room.startAudio());
  });
  room.on(RoomEvent.Reconnecting, () => { ev("reconnecting"); ui.reconnecting(true); });
  room.on(RoomEvent.Reconnected, () => { ev("reconnected"); ui.reconnecting(false); });

  async function run() {
    ui.state("connecting");
    const { url, token } = await window.trainr.connect();
    if (dead) return;
    await room.connect(url, token);
    room.on(RoomEvent.Disconnected, () => void end("dropped")); // dropped for good: keep what was recorded
    const mic = await room.localParticipant.setMicrophoneEnabled(true, {
      echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1,
    });
    const cam = await room.localParticipant.setCameraEnabled(true, { resolution: VideoPresets.h720.resolution, frameRate: 30 });
    if (dead) { mic?.track?.stop(); cam?.track?.stop(); return; }
    if (!mic?.track || !cam?.track) throw new Error("The camera or microphone did not start.");
    const micTrack = mic.track.mediaStreamTrack;
    const camTrack = cam.track.mediaStreamTrack;
    ui.selfView(cam.track);
    tap(micTrack, 0); // left channel = the Student's microphone, raw
    figure?.studentMic(micTrack);
    log.mic_settings = micTrack.getSettings();
    log.camera_settings = camTrack.getSettings();
    log.audio_context = { sampleRate: ac.sampleRate, baseLatency: ac.baseLatency, outputLatency: ac.outputLatency };

    ui.state("waiting");
    while (!patient) {
      await sleep(200);
      if (dead || ending) return;
    }
    ui.state(null);

    const stream = new MediaStream([camTrack, dest.stream.getAudioTracks()[0]]);
    const mime = MIMES.find((m) => MediaRecorder.isTypeSupported(m));
    const r = new MediaRecorder(stream, { mimeType: mime, videoBitsPerSecond: 2_500_000, audioBitsPerSecond: 256_000 });
    rec = r;
    r.ondataavailable = (e) => { if (e.data.size) uploader.push(e.data); };
    await new Promise((resolve) => {
      r.onstart = () => { t0 = performance.now(); resolve(); };
      r.start(5000);
    });
    log.mime = mime;
    ev("recording_started");
    layout();
    resize.observe(ui.tile);

    log.calibration = await ui.calibrate(now);
    if (dead || ending) return;

    log.interview_start = now() + 0.5;
    await room.localParticipant.publishData(signal("begin"), { reliable: true, topic: "trainr" });
    ev("begin_sent");
    figure?.live();
    live = true;
    ui.startCountdown(500 + c.door_note.interview_minutes * 60_000);
  }

  run().catch((e) => {
    teardown();
    // A browser error's name says what failed, such as NotAllowedError. An API error's name is just "Error".
    ui.failed(e.name && e.name !== "Error" ? `${e.name}: ${e.message}` : e.message, null);
  });

  return { end, teardown, get live() { return live; } };
}
