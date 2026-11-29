"use client";

import { CameraIcon, CheckIcon, ChevronRightIcon, LoaderCircleIcon, XIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Page, SessionHeader } from "@/components/app-header";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Progress, ProgressLabel } from "@/components/ui/progress";
import type { Case } from "@/lib/api";

// The same raw microphone the call records, so the meter shows what the Recording will hear.
const CONSTRAINTS = {
  video: { width: 1280, height: 720 },
  audio: { echoCancellation: process.env.NEXT_PUBLIC_MIC_ECHO_CANCEL === "on", noiseSuppression: false, autoGainControl: false },
};

export function Setup({ c, onJoin }: { c: Case; onJoin: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [level, setLevel] = useState(0);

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
      <Page>
        <div className="space-y-4">
          <h1 className="text-lg">Camera check</h1>
          {error && (
            <Alert variant="destructive">
              <CameraIcon aria-hidden />
              <AlertTitle>Camera or microphone blocked</AlertTitle>
              <AlertDescription>{error}. Allow them in your browser settings, then reload.</AlertDescription>
            </Alert>
          )}
          <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <Card className="gap-3 px-4">
              <div className="relative overflow-hidden rounded-lg bg-foreground">
                <video ref={video} autoPlay muted playsInline aria-label="Your camera" className="aspect-video max-h-[calc(100vh-12rem)] w-full -scale-x-100 object-contain" />
                {!ready && !error && (
                  <span className="absolute inset-0 grid place-items-center text-sm text-background/80">
                    <LoaderCircleIcon className="size-5 animate-spin" aria-hidden />
                  </span>
                )}
              </div>
              <Progress value={level} className="gap-2 [&_[data-slot=progress-track]]:h-1.5">
                <ProgressLabel>Microphone</ProgressLabel>
                <span className="ml-auto text-xs text-muted-foreground">Speak to test</span>
              </Progress>
            </Card>
            <div className="space-y-3">
              <Card className="gap-3 px-4">
                <p className="flex items-start gap-3">
                  <span
                    className={
                      ready
                        ? "grid size-5 shrink-0 place-items-center rounded-full bg-done text-done-foreground"
                        : "grid size-5 shrink-0 place-items-center rounded-full border text-muted-foreground"
                    }
                  >
                    {ready ? (
                    <CheckIcon className="size-3" aria-hidden />
                  ) : error ? (
                    <XIcon className="size-3 text-destructive" aria-hidden />
                  ) : (
                    <LoaderCircleIcon className="size-3 animate-spin" aria-hidden />
                  )}
                  </span>
                  <span>
                    <span className="block font-medium">Camera and microphone</span>
                    <span className="block text-muted-foreground">{ready ? "Working" : error ? "Not available" : "Waiting for permission"}</span>
                  </span>
                </p>
              </Card>
              <Button size="lg" className="w-full" onClick={onJoin} disabled={!ready}>
                Join
                <ChevronRightIcon data-icon="inline-end" aria-hidden />
              </Button>
              {!ready && <p className="text-xs text-muted-foreground">Needs a working camera.</p>}
            </div>
          </div>
        </div>
      </Page>
    </>
  );
}
