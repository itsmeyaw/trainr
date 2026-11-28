"use client";

import { useEffect, useRef } from "react";
import type { CaseAvatar } from "@/lib/api";
import { createAvatar } from "@/lib/avatar/avatar.js";
import { photoFigure } from "@/lib/avatar/photo.js";

// The Patient as a photo whose gaze, face and posture follow the case's avatar signals. There is no lip-sync:
// the mouth only opens with the loudness of the Patient's audio.
const TURN: Record<string, "listening" | "waiting" | "speaking"> = {
  listening: "listening",
  thinking: "waiting", // about to reply: the gaze leaves the Student first
  speaking: "speaking",
};

// Loudness 0..1 from the RMS of the audio: -50 dBFS is silence, -20 dBFS and above is fully open.
const loudness = (rms: number) => Math.min(1, Math.max(0, (20 * Math.log10(rms + 1e-9) + 50) / 30));

export function PatientFigure({
  avatar,
  state,
  audio,
}: {
  avatar: CaseAvatar;
  state: string;
  audio: MediaStreamTrack | null;
}) {
  const box = useRef<HTMLDivElement>(null);
  const figure = useRef<ReturnType<typeof createAvatar> | null>(null);
  const level = useRef(0);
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
    figure.current?.turn(TURN[state] ?? "listening");
  }, [frames, state]);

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
