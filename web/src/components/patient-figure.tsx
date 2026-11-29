"use client";

import { useEffect, useRef, useState } from "react";
import type { CaseAvatar } from "@/lib/api";
import { createAvatar } from "@/lib/avatar/avatar.js";
import { photoFigure } from "@/lib/avatar/photo.js";
import { createSpeechEnd, figureTurn, levelDb } from "@/lib/avatar/speech-end";

// The Patient as a photo whose gaze, face and posture follow the case's avatar signals. There is no lip-sync:
// the mouth only opens with the loudness of the Patient's audio. The turn follows the agent's state (thinking: about
// to reply, the gaze leaves the Student first), but the end of the Student's speech is found here from their own
// microphone, about a second before the agent thinks, so the figure reacts as the Student stops (lib/avatar/speech-end).

// The agent's message on trainr.avatar (agent/trainr_agent/avatar.py): the face for the patient's openness now. It
// replaces the case's signals and habits it names; `glide` s to get there, so the face opens up gradually.
export type FigureUpdate = { signals: Record<string, number>; habits: Record<string, number> | null; glide: number };
// A one-off behaviour from the agent (avatar.py: moments): `name` is an id of BEHAVIOURS in lib/avatar/avatar.js,
// played now, when the Patient's voice next starts, or when it next stops. `sent` makes a repeat a new moment.
export type Moment = { name: string; at: "now" | "voice_start" | "voice_end"; sent: number };
// A moment whose voice never starts (the reply was cut, or never played) is dropped after this long, never played late.
const MOMENT_WAIT = { voice_start: 6000, voice_end: 30000 };

// Loudness 0..1 from the RMS of the audio: -50 dBFS is silence, -20 dBFS and above is fully open.
const loudness = (rms: number) => Math.min(1, Math.max(0, (20 * Math.log10(rms + 1e-9) + 50) / 30));

export function PatientFigure({
  avatar,
  state,
  audio,
  mic,
  update,
  moment,
}: {
  avatar: CaseAvatar;
  state: string;
  audio: MediaStreamTrack | null;
  mic: MediaStreamTrack | null; // the Student's microphone, only listened to here: it goes nowhere
  update?: FigureUpdate | null;
  moment?: Moment | null;
}) {
  const box = useRef<HTMLDivElement>(null);
  const figure = useRef<ReturnType<typeof createAvatar> | null>(null);
  const level = useRef(0);
  const agent = useRef(state);
  const latest = useRef<FigureUpdate | null>(null);
  const pending = useRef<{ name: string; at: "voice_start" | "voice_end"; until: number; heard: boolean }[]>([]);
  const [speech] = useState(createSpeechEnd);
  const { frames, signals, habits } = avatar;

  useEffect(() => {
    if (!box.current) return;
    const av = createAvatar(box.current, { figure: photoFigure(frames) });
    av.run(() => level.current);
    figure.current = av;
    return () => {
      av.stop();
      figure.current = null;
    };
  }, [frames]);

  // Separate from the effect above, so that a new but equal signals object does not restart the figure.
  useEffect(() => {
    figure.current?.set(signals);
    figure.current?.habits(habits ?? {});
    const u = latest.current; // the case's values again (a new figure, or a new avatar object): keep the agent's on top
    if (u) {
      figure.current?.set(u.signals);
      if (u.habits) figure.current?.habits(u.habits);
    }
  }, [frames, signals, habits]);

  useEffect(() => {
    if (!update) return;
    latest.current = update;
    figure.current?.set(update.signals, { glide: update.glide });
    if (update.habits) figure.current?.habits(update.habits);
  }, [update]);

  useEffect(() => {
    const was = agent.current;
    agent.current = state;
    if (state === "speaking") speech.reset();
    figure.current?.turn(figureTurn(state, speech.state, speech.silence));
    const now = Date.now(), due: string[] = [];
    pending.current = pending.current.filter((m) => {
      if (now > m.until) return false;
      if (state === "speaking" && m.at === "voice_start") return !due.push(m.name);
      if (state === "speaking") m.heard = true;
      else if (was === "speaking" && m.heard) return !due.push(m.name); // the line it follows is over
      return true;
    });
    for (const name of due) figure.current?.play(name);
  }, [frames, state, speech]);

  useEffect(() => {
    if (!moment) return;
    const speaking = agent.current === "speaking";
    if (moment.at === "now" || (moment.at === "voice_start" && speaking)) figure.current?.play(moment.name);
    else pending.current.push({ name: moment.name, at: moment.at, until: moment.sent + MOMENT_WAIT[moment.at], heard: speaking });
  }, [moment]);

  useEffect(() => {
    if (!mic) return;
    const ac = new AudioContext();
    const analyser = ac.createAnalyser();
    analyser.fftSize = 1024;
    ac.createMediaStreamSource(new MediaStream([mic])).connect(analyser); // not to the speakers, not recorded
    const buf = new Float32Array(analyser.fftSize);
    let raf = 0, last = performance.now();
    const tick = (ts: number) => {
      const dt = Math.min(0.1, (ts - last) / 1000);
      last = ts;
      analyser.getFloatTimeDomainData(buf);
      speech.step(levelDb(buf), dt);
      if (agent.current === "speaking") speech.reset(); // the Patient's turn: what the Student says now is no turn
      figure.current?.turn(figureTurn(agent.current, speech.state, speech.silence));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
      speech.reset();
      void ac.close();
    };
  }, [mic, speech]);

  useEffect(() => {
    if (!audio) return;
    const ac = new AudioContext();
    const analyser = ac.createAnalyser();
    analyser.fftSize = 512;
    ac.createMediaStreamSource(new MediaStream([audio])).connect(analyser);
    const buf = new Float32Array(analyser.fftSize);
    let raf = 0;
    const tick = () => {
      analyser.getFloatTimeDomainData(buf);
      let sum = 0;
      for (const x of buf) sum += x * x;
      level.current = loudness(Math.sqrt(sum / buf.length));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
      level.current = 0;
      void ac.close();
    };
  }, [audio]);

  return <div ref={box} className="absolute inset-0" />;
}
