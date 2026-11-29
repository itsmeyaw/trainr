// The photo figure in the call tile: web/src/components/patient-figure.tsx without React. avatar.js and photo.js are
// web/src/lib/avatar/ itself, served at lib/avatar/ next to the pages (ui/server.py, Caddyfile.ui).
import { createAvatar } from "../lib/avatar/avatar.js";
import { photoFigure } from "../lib/avatar/photo.js";
import { createSpeechEnd, figureTurn, levelDb } from "./speech-end.js";

const MOMENT_WAIT = { voice_start: 6000, voice_end: 30000 };
const loudness = (rms) => Math.min(1, Math.max(0, (20 * Math.log10(rms + 1e-9) + 50) / 30));

export function momentFrom(m) {
  if (m?.type !== "avatar_moment" || typeof m.name !== "string") return null;
  const at = m.at === "voice_start" || m.at === "voice_end" ? m.at : "now";
  return { name: m.name, at, sent: Date.now() };
}

// box: the element to draw in; avatar: the case's {frames, signals, habits}; log(type, data): the client log.
export function mountFigure(box, avatar, log) {
  const frames = avatar.frames.replace(/^\//, ""); // relative, so the pages work under a path prefix too
  const seed = Date.now() >>> 0;
  const onEvent = (e) => {
    if (e.type === "signals") log("avatar_signals", { signals: e.signals });
    else if (e.type === "behaviour") log("avatar_behaviour", { id: e.id });
  };
  const av = createAvatar(box, { seed, onEvent, figure: photoFigure(frames) });
  av.loaded.then(() => log("avatar_ready", { frames, seed }), () => log("avatar_failed", { frames }));
  let level = 0, agent = "listening", latest = null, pending = [], summarised = false;
  const speech = createSpeechEnd();
  const stops = [];
  av.run(() => level);
  av.set(avatar.signals || {});
  av.habits(avatar.habits || {});
  const visibility = () => log(document.hidden ? "avatar_hidden" : "avatar_shown");
  document.addEventListener("visibilitychange", visibility);
  stops.push(() => document.removeEventListener("visibilitychange", visibility));

  // a level meter on a track, on its own AudioContext: never to the speakers, never recorded
  const listen = (track, size, each) => {
    const ac = new AudioContext();
    const an = ac.createAnalyser();
    an.fftSize = size;
    ac.createMediaStreamSource(new MediaStream([track])).connect(an);
    const buf = new Float32Array(an.fftSize);
    let raf = 0, last = performance.now();
    const tick = (ts) => {
      const dt = Math.min(0.1, (ts - last) / 1000);
      last = ts;
      an.getFloatTimeDomainData(buf);
      each(buf, dt);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    stops.push(() => { cancelAnimationFrame(raf); void ac.close(); });
  };

  return {
    patientAudio(track) {
      listen(track, 512, (buf) => {
        let sum = 0;
        for (const x of buf) sum += x * x;
        level = loudness(Math.sqrt(sum / buf.length));
      });
    },
    studentMic(track) {
      listen(track, 1024, (buf, dt) => {
        speech.step(levelDb(buf), dt);
        if (agent === "speaking") speech.reset();
        av.turn(figureTurn(agent, speech.state, speech.silence));
      });
    },
    state(next) {
      const was = agent;
      agent = next;
      if (next === "speaking") speech.reset();
      av.turn(figureTurn(next, speech.state, speech.silence));
      const now = Date.now(), due = [];
      pending = pending.filter((m) => {
        if (now > m.until) return false;
        if (next === "speaking" && m.at === "voice_start") return !due.push(m.name);
        if (next === "speaking") m.heard = true;
        else if (was === "speaking" && m.heard) return !due.push(m.name);
        return true;
      });
      for (const name of due) av.play(name);
    },
    update(u) {
      latest = u;
      av.set(u.signals, { glide: u.glide });
      if (u.habits) av.habits(u.habits);
    },
    moment(m) {
      const speaking = agent === "speaking";
      if (m.at === "now" || (m.at === "voice_start" && speaking)) av.play(m.name);
      else pending.push({ name: m.name, at: m.at, until: m.sent + MOMENT_WAIT[m.at], heard: speaking });
    },
    live() { av.resetSummary(); },
    summary() {
      if (summarised) return;
      summarised = true;
      log("avatar_summary", av.summary);
    },
    stop() {
      stops.forEach((f) => f());
      av.stop();
    },
    get latest() { return latest; },
  };
}
