"use client";

import { CameraIcon, CheckIcon, LoaderCircleIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { SessionHeader } from "@/components/app-header";
import { Section } from "@/components/section";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Progress, ProgressLabel } from "@/components/ui/progress";
import type { Case } from "@/lib/api";

// The same raw microphone the call records, so the meter shows what the Recording will hear.
const CONSTRAINTS = {
  video: { width: 1280, height: 720 },
  audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
};

export function Setup({ c, onJoin }: { c: Case; onJoin: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [level, setLevel] = useState(0);
  const [headphones, setHeadphones] = useState(false);

  useEffect(() => {
    let stream: MediaStream | undefined;
    let ac: AudioContext | undefined;
    let frame = 0;
    let cancelled = false;
    navigator.mediaDevices
      .getUserMedia(CONSTRAINTS)
      .then((s) => {
        if (cancelled) return s.getTracks().forEach((t) => t.stop());
        stream = s;
        if (video.current) video.current.srcObject = s;
        ac = new AudioContext();
        void ac.resume();
        const meter = ac.createAnalyser();
        ac.createMediaStreamSource(s).connect(meter);
        const buf = new Float32Array(meter.fftSize);
        const tick = () => {
          meter.getFloatTimeDomainData(buf);
          const rms = Math.sqrt(buf.reduce((sum, x) => sum + x * x, 0) / buf.length);
          setLevel(Math.min(100, Math.round(Math.sqrt(rms) * 150)));
          frame = requestAnimationFrame(tick);
        };
        tick();
        setReady(true);
      })
      .catch((e: Error) => setError(`${e.name}: ${e.message}`));
    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
      stream?.getTracks().forEach((t) => t.stop());
      void ac?.close();
    };
  }, []);

  return (
    <>
      <SessionHeader c={c} stage="interview" />
      <main className="mx-auto w-full max-w-5xl space-y-6 px-4 py-8 sm:px-6">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight">Camera and microphone check</h1>
          <p className="text-muted-foreground">Check that {c.identity.name} will see and hear you clearly before you join.</p>
        </div>
        {error && (
          <Alert variant="destructive">
            <CameraIcon aria-hidden />
            <AlertTitle>Could not use your camera or microphone</AlertTitle>
            <AlertDescription>
              {error}. Allow this site to use them in your browser settings, then reload the page.
            </AlertDescription>
          </Alert>
        )}
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
          <Section title="Your camera" description={ready ? "This is what the Patient will see." : "Waiting for your camera…"}>
            <div className="relative overflow-hidden rounded-lg bg-foreground">
              <video ref={video} autoPlay muted playsInline aria-label="Your camera" className="aspect-video w-full -scale-x-100 object-cover" />
              {!ready && !error && (
                <span className="absolute inset-0 grid place-items-center text-sm text-background/80">
                  <LoaderCircleIcon className="size-5 animate-spin" aria-hidden />
                </span>
              )}
            </div>
            <div className="space-y-1.5">
              <Progress value={level} className="[&_[data-slot=progress-track]]:h-2">
                <ProgressLabel>Microphone level</ProgressLabel>
              </Progress>
              <p className="text-xs text-muted-foreground">Speak and check that the bar moves.</p>
            </div>
          </Section>
          <div className="space-y-4">
            <Section title="Before you join">
              <ul className="space-y-4">
                <li className="flex items-start gap-3">
                  <span
                    className={
                      ready
                        ? "grid size-5 shrink-0 place-items-center rounded-full bg-accent text-accent-foreground"
                        : "grid size-5 shrink-0 place-items-center rounded-full border text-muted-foreground"
                    }
                  >
                    {ready ? <CheckIcon className="size-3" aria-hidden /> : <LoaderCircleIcon className="size-3 animate-spin" aria-hidden />}
                  </span>
                  <span>
                    <span className="block font-medium">Camera and microphone</span>
                    <span className="block text-muted-foreground">{ready ? "Working." : error ? "Not available." : "Waiting for permission."}</span>
                  </span>
                </li>
                <li>
                  <Label className="items-start gap-3 leading-normal font-normal">
                    <span className="grid size-5 shrink-0 place-items-center">
                      <Checkbox checked={headphones} onCheckedChange={setHeadphones} />
                    </span>
                    <span>
                      <span className="block font-medium">I am wearing wired headphones</span>
                      <span className="block text-muted-foreground">
                        The Patient&apos;s voice must not reach your microphone, or it echoes into the Recording. Bluetooth
                        headphones add a delay.
                      </span>
                    </span>
                  </Label>
                </li>
                <li className="border-t pt-4 text-muted-foreground">
                  Switch off camera effects such as eye contact correction, background blur or portrait mode. On macOS, open
                  Control Centre, then Video Effects. On Windows, open Studio Effects.
                </li>
              </ul>
            </Section>
            <Button size="lg" className="h-10 w-full" onClick={onJoin} disabled={!ready || !headphones}>
              Join the Interview
            </Button>
            <p className="text-xs text-muted-foreground">
              {!ready || !headphones
                ? "Joining needs a working camera and the headphones box ticked."
                : "When you join, follow the prompts: look at your camera, the Patient and your notes, 4 seconds each."}
            </p>
          </div>
        </div>
      </main>
    </>
  );
}
