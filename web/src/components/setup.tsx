"use client";

import { useEffect, useRef, useState } from "react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { Progress, ProgressLabel } from "@/components/ui/progress";

// The same raw microphone the call records, so the meter shows what the Recording will hear.
const CONSTRAINTS = {
  video: { width: 1280, height: 720 },
  audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
};

export function Setup({ onJoin }: { onJoin: () => void }) {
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
    <Card className="mx-auto max-w-2xl">
      <CardHeader>
        <CardTitle>
          <h1>Camera and microphone check</h1>
        </CardTitle>
        <CardDescription>Check that the Patient will see and hear you clearly before you join.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {error && (
          <Alert variant="destructive">
            <AlertTitle>Could not use your camera or microphone</AlertTitle>
            <AlertDescription>
              {error}. Allow this site to use them in your browser settings, then reload the page.
            </AlertDescription>
          </Alert>
        )}
        <video
          ref={video}
          autoPlay
          muted
          playsInline
          aria-label="Your camera"
          className="aspect-video w-full -scale-x-100 rounded-lg bg-muted object-cover"
        />
        <div className="space-y-1.5">
          <Progress value={level}>
            <ProgressLabel>Microphone level</ProgressLabel>
          </Progress>
          <p className="text-muted-foreground">Speak and check that the bar moves.</p>
        </div>
        <Label className="items-start leading-normal font-normal">
          <Checkbox checked={headphones} onCheckedChange={setHeadphones} className="mt-1" />
          <span>
            <span className="block font-medium">I am wearing wired headphones</span>
            <span className="block text-muted-foreground">
              The Patient&apos;s voice must not reach your microphone, or it echoes into the Recording. Bluetooth
              headphones add a delay.
            </span>
          </span>
        </Label>
        <p className="text-muted-foreground">
          Switch off any camera effects in your operating system, such as eye contact correction, background blur or
          portrait mode (macOS: Control Centre → Video Effects; Windows: Studio Effects).
        </p>
      </CardContent>
      <CardFooter>
        <Button size="lg" onClick={onJoin} disabled={!ready || !headphones}>
          Join consultation
        </Button>
      </CardFooter>
    </Card>
  );
}
