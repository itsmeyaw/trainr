"use client";

import { useEffect, useRef, useState } from "react";
import type { CaseAvatar } from "@/lib/api";
import { createAvatar, MOMENTS } from "@/lib/avatar/avatar.js";
import { photoFigure } from "@/lib/avatar/photo.js";
import { createSpeechEnd, figureTurn, levelDb } from "@/lib/avatar/speech-end";

// The Patient as a photo whose gaze, face and posture follow the case's avatar signals. There is no lip-sync:
// the mouth only opens with the loudness of the Patient's audio. The turn follows the agent's state (thinking: about
// to reply, the gaze leaves the Student first), but the end of the Student's speech is found here from their own
// microphone, about a second before the agent thinks, so the figure reacts as the Student stops (lib/avatar/speech-end).

// Loudness 0..1 from the RMS of the audio: -50 dBFS is silence, -20 dBFS and above is fully open.
const loudness = (rms: number) => Math.min(1, Math.max(0, (20 * Math.log10(rms + 1e-9) + 50) / 30));

// An irritated or angry Cue is on its way (the agent's avatar_moment message): the figure acts it out as the
// Patient's voice starts (MOMENTS in lib/avatar/avatar.js). `at` makes a repeat of the same emotion a new moment.
export type Moment = { emotion: string; at: number };
// A moment whose reply never starts (cut off, or not played) is dropped after this long.
const MOMENT_WAIT = 6000;

export function PatientFigure({
  avatar,
  state,
  audio,
  mic,
  moment,
}: {
  avatar: CaseAvatar;
  state: string;
  audio: MediaStreamTrack | null;
  mic: MediaStreamTrack | null; // the Student's microphone, only listened to here: it goes nowhere
  moment?: Moment | null;
}) {
  const box = useRef<HTMLDivElement>(null);
  const figure = useRef<ReturnType<typeof createAvatar> | null>(null);
  const level = useRef(0);
  const agent = useRef(state);
  const pending = useRef<{ id: string; until: number } | null>(null);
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
  }, [frames, signals, habits]);

  useEffect(() => {
    agent.current = state;
    if (state === "speaking") speech.reset();
    figure.current?.turn(figureTurn(state, speech.state, speech.silence));
    const m = pending.current;
    if (state === "speaking" && m) {
      pending.current = null;
      if (Date.now() < m.until) figure.current?.play(m.id);
    }
  }, [frames, state, speech]);

  useEffect(() => {
    const id = moment && MOMENTS[moment.emotion as keyof typeof MOMENTS];
    if (!moment || !id) return;
    if (agent.current === "speaking") figure.current?.play(id);
    else pending.current = { id, until: moment.at + MOMENT_WAIT };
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
