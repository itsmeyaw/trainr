"use client";

// The interview, ported from the recording kit (kit/web/index.html): the same capture settings, stereo Recording,
// Calibration and client log, because `trainr ingest` reads them.
import { Room, RoomEvent, Track, VideoPresets, type RemoteTrack } from "livekit-client";
import {
  ArrowLeftIcon,
  CaptionsIcon,
  CaptionsOffIcon,
  LoaderCircleIcon,
  PhoneOffIcon,
  RotateCcwIcon,
  TriangleAlertIcon,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { toast } from "sonner";
import { Countdown, useCountdown } from "@/components/countdown";
import { PatientFigure, momentFrom, type AvatarLog, type FigureHandle, type FigureUpdate, type Moment } from "@/components/patient-figure";
import { Setup } from "@/components/setup";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Progress, ProgressLabel } from "@/components/ui/progress";
import { Textarea } from "@/components/ui/textarea";
import { SAVE_LABEL, SAVE_SHORT, useAutosave } from "@/hooks/use-autosave";
import { API, api, postRecording, type ClientLog, type SessionDetail } from "@/lib/api";
import { playRoomTone, ROOM_TONE } from "@/lib/room-tone";
import { createUploader, type UploadState } from "@/lib/uploader";
import { cn } from "@/lib/utils";

type Phase = "setup" | "connecting" | "waiting" | "calibrating" | "live" | "ending" | "failed";

const STATUS: Record<Exclude<Phase, "setup">, string> = {
  connecting: "Connecting…",
  waiting: "Waiting for the Patient…",
  calibrating: "Calibrating",
  live: "Live",
  ending: "Ending…",
  failed: "Not connected",
};
const MIMES = ["video/webm;codecs=vp9,opus", "video/webm;codecs=vp8,opus", "video/webm"];
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const signal = (msg: "begin" | "end") => new TextEncoder().encode(msg);
// Captions drop ElevenLabs audio tags such as "[sighs]", including one still arriving.
const caption = (text: string) => text.replace(/\[[^\]]*\]?/g, "").replace(/\s+/g, " ").trim();

function TrackVideo({ track, className }: { track: Track; className?: string }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const el = ref.current!;
    track.attach(el);
    return () => void track.detach(el);
  }, [track]);
  return <video ref={ref} autoPlay muted playsInline className={className} />;
}

export function InterviewRoom({ session, onEnded }: { session: SessionDetail; onEnded: (s: SessionDetail) => void }) {
  const { id, case: c } = session;
  const [phase, setPhase] = useState<Phase>("setup");
  const [error, setError] = useState<string | null>(null);
  const [patientVideo, setPatientVideo] = useState<Track | null>(null);
  const [figureUpdate, setFigureUpdate] = useState<FigureUpdate | null>(null); // the agent's latest, on trainr.avatar
  const [moment, setMoment] = useState<Moment | null>(null); // and its latest one-off behaviour
  const [selfVideo, setSelfVideo] = useState<Track | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [agent, setAgent] = useState("listening"); // lk.agent.state of the Patient
  const [patientAudio, setPatientAudio] = useState<MediaStreamTrack | null>(null);
  const [studentAudio, setStudentAudio] = useState<MediaStreamTrack | null>(null);
  const [lines, setLines] = useState({ patient: "", student: "" });
  const [captions, setCaptions] = useState(false); // off by default, as in a real interview
  const [target, setTarget] = useState<{ text: string; x: number; y: number } | null>(null);
  const [deadline, setDeadline] = useState<number | null>(null);
  const [upload, setUpload] = useState<UploadState | null>(null);
  const [scratchpad, setScratchpad] = useState(session.note.scratchpad ?? "");
  const tile = useRef<HTMLDivElement>(null);
  const notes = useRef<HTMLTextAreaElement>(null);
  const call = useRef<{ end: () => Promise<void>; teardown: () => void } | null>(null);
  const logEvent = useRef<AvatarLog | null>(null); // the call's ev(), once it runs
  const figure = useRef<FigureHandle | null>(null);
  const avatarLog = useCallback<AvatarLog>((type, data) => logEvent.current?.(type, data), []);

  const saveScratchpad = useCallback(
    (text: string) => api.putNote(id, { ...session.note, scratchpad: text }),
    [id, session.note],
  );
  const autosave = useAutosave(saveScratchpad);
  const left = useCountdown(
    deadline,
    () => void call.current?.end(),
    () => toast.warning("Two minutes left in the Interview."),
  );

  // Leaving the page ends the call, so the camera never keeps running unseen.
  useEffect(() => () => call.current?.teardown(), []);
  useEffect(() => {
    if (phase === "setup" || phase === "failed") return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [phase]);

  // Runs in the click on "Join the Interview", so the browser lets the audio start.
  function join() {
    const ac = new AudioContext({ sampleRate: 48000 });
    void ac.resume();
    setPhase("connecting");
    run(ac).catch((e: Error) => {
      call.current?.teardown();
      // A browser error's name says what failed, such as NotAllowedError. An API error's name is just "Error".
      setError(e.name && e.name !== "Error" ? `${e.name}: ${e.message}` : e.message);
      setPhase("failed");
    });
  }

  async function run(ac: AudioContext) {
    const log: ClientLog = {
      session: id,
      case: session.case_id,
      user_agent: navigator.userAgent,
      events: [],
      calibration: [],
    };
    let t0: number | null = null; // recorder start, performance clock (ms)
    const now = () => (performance.now() - (t0 ?? 0)) / 1000; // seconds on the Recording's clock
    const ev = (type: string, data = {}) => log.events.push({ t: t0 === null ? null : now(), type, ...data });
    logEvent.current = ev; // the photo figure writes its avatar_* events here
    // The Patient's room behind their voice, from the click on "Join" (it needs that gesture, like `ac`) to the end.
    const tone = ROOM_TONE.on ? playRoomTone(ac) : null;
    tone?.ready.then(
      (on) => on && ev("room_tone_start", { gain_db: ROOM_TONE.gainDb }),
      (e: Error) => ev("room_tone_failed", { error: e.message }),
    );

    const merger = ac.createChannelMerger(2);
    const dest = ac.createMediaStreamDestination();
    merger.connect(dest);
    const tap = (track: MediaStreamTrack, ch: number) =>
      ac.createMediaStreamSource(new MediaStream([track])).connect(merger, 0, ch);

    const room = new Room({
      adaptiveStream: false,
      dynacast: false,
      // Our beforeunload prompt guards the call; a reload leaves the Session in the interview (shown as interrupted).
      disconnectOnPageLeave: false,
      publishDefaults: {
        simulcast: false,
        videoCodec: "vp8",
        videoEncoding: { maxBitrate: 3_000_000, maxFramerate: 30 },
        dtx: false,
        red: false,
      },
    });
    const uploader = createUploader((seq, slice) => postRecording(id, seq, slice), setUpload);
    const players: HTMLMediaElement[] = [];
    let rec: MediaRecorder | null = null;
    let patient = false;
    let patientAudio: RemoteTrack | null = null;
    let tapped = false;
    let ending = false;
    let dead = false;

    const layout = () => {
      const b = tile.current?.getBoundingClientRect();
      if (!b) return;
      log.layout = {
        patient_tile: { x: b.x + window.screenX, y: b.y + window.screenY, w: b.width, h: b.height },
        window: { w: window.innerWidth, h: window.innerHeight },
        screen: { w: window.screen.width, h: window.screen.height },
        dpr: window.devicePixelRatio,
      };
      ev("layout", log.layout);
    };
    const resize = new ResizeObserver(layout);

    const teardown = () => {
      dead = true;
      resize.disconnect();
      if (rec && rec.state !== "inactive") rec.stop();
      void room.disconnect();
      players.forEach((el) => el.remove());
      if (ac.state !== "closed") void ac.close();
    };

    async function end() {
      if (ending || dead) return;
      ending = true;
      setError(null);
      setPhase("ending");
      if (tone?.stop()) ev("room_tone_stop");
      try {
        figure.current?.summary(); // what the photo figure drew, before the log is uploaded
        if (rec && rec.state !== "inactive") {
          ev("finish");
          const r = rec;
          const stopped = new Promise((resolve) => (r.onstop = resolve));
          r.stop();
          await stopped; // the last slice is queued before onstop
        }
        resize.disconnect();
        // how long the browser held the Patient's audio before playing it (docs/research/11-voice-latency.md §5)
        const report = await patientAudio?.getRTCStatsReport().catch(() => undefined);
        report?.forEach((s) => {
          if (s.type === "inbound-rtp" && s.jitterBufferEmittedCount)
            ev("patient_audio", {
              jitter_buffer_s: s.jitterBufferDelay / s.jitterBufferEmittedCount,
              jitter_target_s: s.jitterBufferTargetDelay / s.jitterBufferEmittedCount,
              jitter_minimum_s: s.jitterBufferMinimumDelay / s.jitterBufferEmittedCount,
            });
          if (s.type === "media-playout" && s.totalSamplesCount)
            ev("patient_playout", { playout_s: s.totalPlayoutDelay / s.totalSamplesCount });
        });
        await uploader.drain();
        await api.putClientLog(id, log);
        await room.localParticipant.publishData(signal("end"), { reliable: true, topic: "trainr" }).catch(() => {});
        await room.disconnect();
        if (!(await autosave.flush())) throw new Error("Your notes could not be saved.");
        // A retry after a lost response finds the Session already in the note phase.
        const detail = await api.endInterview(id).catch(async (e) => {
          const d = await api.session(id);
          if (d.status === "interview") throw e;
          return d;
        });
        onEnded(detail);
      } catch (e) {
        ending = false; // "Try again" runs the remaining steps
        setError((e as Error).message);
      }
    }

    call.current = { end, teardown };

    room.on(RoomEvent.TrackSubscribed, (track, publication) => {
      patient = true;
      if (track.kind === Track.Kind.Audio) {
        // Plays the Patient; Chrome also needs the element for WebAudio to receive remote audio.
        players.push(document.body.appendChild(track.attach()));
        if (publication.trackName === "patient_filler") {
          // the Patient's breaths and "um"s while a reply is prepared (agent/trainr_agent/fillers.py): heard, so
          // recorded too, in the right channel, where Web Audio sums them with the voice
          tap(track.mediaStreamTrack, 1);
        } else if (!tapped) {
          tap(track.mediaStreamTrack, 1); // right channel = the Patient as heard
          patientAudio = track;
          tapped = true;
          setPatientAudio(track.mediaStreamTrack); // its loudness opens the photo figure's mouth
        }
      } else if (track.kind === Track.Kind.Video) {
        setPatientVideo((v) => v ?? track); // the talking avatar
      }
    });
    room.on(RoomEvent.TrackUnsubscribed, (track) => setPatientVideo((v) => (v === track ? null : v)));
    const agentState = () => {
      const states = [...room.remoteParticipants.values()].map((p) => p.attributes["lk.agent.state"]);
      setSpeaking(states.includes("speaking"));
      setAgent(states.find(Boolean) ?? "listening");
    };
    room.on(RoomEvent.ParticipantAttributesChanged, agentState);
    room.on(RoomEvent.ParticipantDisconnected, agentState);
    room.on(RoomEvent.DataReceived, (payload, _from, _kind, topic) => {
      if (topic !== "trainr.avatar") return; // the agent's messages to the figure (agent/trainr_agent/avatar.py)
      try {
        const m = JSON.parse(new TextDecoder().decode(payload));
        if (m.type === "avatar" && m.signals && typeof m.signals === "object") {
          setFigureUpdate({ signals: m.signals, habits: m.habits ?? null, glide: Number(m.glide) || 0 });
        } else {
          const mo = momentFrom(m);
          if (mo) setMoment(mo);
        }
      } catch {
        // not a message for the figure
      }
    });
    room.registerTextStreamHandler("lk.transcription", async (reader, { identity }) => {
      const who = identity === room.localParticipant.identity ? "student" : "patient";
      let text = "";
      try {
        for await (const chunk of reader) {
          text += chunk;
          setLines((l) => ({ ...l, [who]: caption(text) }));
        }
      } catch {
        // the call ended mid-line
      }
    });

    const { url, token } = await api.connect(id);
    if (dead) return;
    await room.connect(url, token);
    room.on(RoomEvent.Disconnected, () => void end()); // dropped mid-call: keep what was recorded
    const mic = await room.localParticipant.setMicrophoneEnabled(true, {
      echoCancellation: false,
      noiseSuppression: false,
      autoGainControl: false,
      channelCount: 1,
    });
    const cam = await room.localParticipant.setCameraEnabled(true, {
      resolution: VideoPresets.h720.resolution,
      frameRate: 30,
    });
    if (dead) {
      mic?.track?.stop();
      cam?.track?.stop();
      return;
    }
    if (!mic?.track || !cam?.track) throw new Error("The camera or microphone did not start.");
    const micTrack = mic.track.mediaStreamTrack;
    const camTrack = cam.track.mediaStreamTrack;
    setSelfVideo(cam.track);
    tap(micTrack, 0); // left channel = the Student's microphone, raw
    setStudentAudio(micTrack); // the photo figure reacts when the Student stops speaking
    log.mic_settings = micTrack.getSettings();
    log.camera_settings = camTrack.getSettings();
    log.audio_context = { sampleRate: ac.sampleRate, baseLatency: ac.baseLatency, outputLatency: ac.outputLatency };

    setPhase("waiting");
    while (!patient) {
      await sleep(200);
      if (dead || ending) return;
    }

    const stream = new MediaStream([camTrack, dest.stream.getAudioTracks()[0]]);
    const mime = MIMES.find((m) => MediaRecorder.isTypeSupported(m));
    const r = new MediaRecorder(stream, { mimeType: mime, videoBitsPerSecond: 2_500_000, audioBitsPerSecond: 256_000 });
    rec = r;
    r.ondataavailable = (e) => {
      if (e.data.size) uploader.push(e.data);
    };
    await new Promise<void>((resolve) => {
      r.onstart = () => {
        t0 = performance.now();
        resolve();
      };
      r.start(5000);
    });
    log.mime = mime;
    ev("recording_started");
    layout();
    resize.observe(tile.current!);

    setPhase("calibrating");
    const pt = tile.current!.getBoundingClientRect();
    const nb = notes.current!.getBoundingClientRect();
    const targets: [string, string, number, number][] = [
      ["camera", "Look at your camera", window.innerWidth / 2, 22],
      ["patient", "Look at the Patient's face", pt.x + pt.width / 2, pt.y + pt.height / 2],
      ["notes", "Look at your notes", nb.x + nb.width / 2, nb.y + nb.height / 2],
    ];
    for (const [name, text, x, y] of targets) {
      flushSync(() => setTarget({ text, x, y }));
      await new Promise(requestAnimationFrame);
      const start = now();
      await sleep(4000);
      if (dead || ending) break;
      log.calibration.push({ target: name, t_start: start, t_end: now() });
    }
    setTarget(null);
    if (dead || ending) return;

    log.interview_start = now() + 0.5;
    await room.localParticipant.publishData(signal("begin"), { reliable: true, topic: "trainr" });
    ev("begin_sent");
    setDeadline(Date.now() + 500 + c.door_note.interview_minutes * 60_000);
    setPhase("live");
  }

  if (phase === "setup") return <Setup c={c} onJoin={join} />;

  const initials = c.identity.name
    .split(/\s+/)
    .map((w) => w[0])
    .join("");
  const percent = upload?.total ? (upload.sent / upload.total) * 100 : 0;
  return (
    <div className="fixed inset-0 z-50 grid grid-rows-[auto_1fr] bg-background text-foreground">
      <header className="flex h-12 items-center gap-3 border-b bg-card px-4">
        <span className="font-heading text-md font-medium">{c.identity.name}</span>
        <span role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
          <span
            aria-hidden
            className={cn(
              "size-2 rounded-full",
              phase === "live" ? "bg-success" : phase === "failed" ? "bg-destructive" : "animate-pulse bg-muted-foreground/50",
            )}
          />
          {STATUS[phase]}
        </span>
        <div className="ml-auto flex items-center gap-2">
          <Button
            variant="outline"
            aria-pressed={captions}
            onClick={() => setCaptions((on) => !on)}
            className="aria-pressed:border-primary/40 aria-pressed:bg-accent aria-pressed:text-accent-foreground"
          >
            {captions ? <CaptionsIcon aria-hidden /> : <CaptionsOffIcon aria-hidden />}
            Captions
          </Button>
          <Countdown left={left} />
          <Button
            variant="destructive"
            onClick={() => void call.current?.end()}
            disabled={phase === "calibrating" || phase === "ending" || phase === "failed"}
          >
            <PhoneOffIcon aria-hidden />
            End interview
          </Button>
        </div>
      </header>

      <div className="grid min-h-0 grid-cols-[1fr_minmax(16rem,22rem)] gap-2 bg-background p-2">
        <div
          ref={tile}
          className={cn(
            "relative grid min-h-0 place-items-center overflow-hidden rounded-xl bg-foreground text-background ring-primary transition-shadow",
            speaking && "ring-4",
          )}
        >
          {patientVideo ? (
            <TrackVideo track={patientVideo} className="size-full object-contain" />
          ) : c.avatar ? (
            <>
              <PatientFigure
                avatar={c.avatar}
                state={agent}
                audio={patientAudio}
                mic={studentAudio}
                live={phase === "live"}
                log={avatarLog}
                update={figureUpdate}
                moment={moment}
                handleRef={figure}
              />
              <span className="absolute top-3 left-3 rounded-md bg-black/60 px-2 py-1 text-sm text-white">
                {c.identity.name}
              </span>
            </>
          ) : c.portrait ? (
            <>
              <Image src={API + c.portrait} alt={`Photo of ${c.identity.name}`} fill unoptimized className="object-cover" />
              <span className="absolute top-3 left-3 rounded-md bg-black/60 px-2 py-1 text-sm text-white">
                {c.identity.name}
              </span>
            </>
          ) : (
            <div className="flex flex-col items-center gap-3">
              <div className="grid size-40 place-items-center rounded-full bg-background/10 text-5xl" aria-hidden>
                {initials}
              </div>
              <span className="text-lg">{c.identity.name}</span>
            </div>
          )}
          {(phase === "connecting" || phase === "waiting" || phase === "failed") && (
            // Until the Patient is there, cover the tile with its status, because the photo alone looks like a live call.
            <div className="absolute inset-0 grid place-items-center bg-foreground/70 backdrop-blur-xs">
              <div className="flex flex-col items-center gap-2 px-6 text-center text-white">
                {phase === "failed" ? (
                  <PhoneOffIcon className="size-6" aria-hidden />
                ) : (
                  <LoaderCircleIcon className="size-6 animate-spin" aria-hidden />
                )}
                <p className="text-lg font-medium">
                  {phase === "failed"
                    ? "Not connected"
                    : phase === "waiting"
                      ? `Waiting for ${c.identity.name} to join…`
                      : "Connecting…"}
                </p>
                {phase === "failed" && <p className="text-sm text-white/75">The Interview has not started.</p>}
              </div>
            </div>
          )}
          {selfVideo && (
            <TrackVideo
              track={selfVideo}
              className="absolute top-3 right-3 w-48 -scale-x-100 rounded-lg shadow-lg ring-2 ring-white/80"
            />
          )}
          <div className="absolute inset-x-6 bottom-4 flex flex-col items-center gap-1 text-center">
            {captions && lines.patient && (
              <p className="rounded-md bg-black/70 px-3 py-1 text-lg text-white">{lines.patient}</p>
            )}
            {captions && lines.student && (
              <p className="rounded-md bg-black/50 px-3 py-1 text-sm text-white/80">You: {lines.student}</p>
            )}
          </div>
        </div>

        <div className="flex min-h-0 flex-col gap-2 rounded-xl border bg-card p-3">
          <Label htmlFor="scratchpad">Notes</Label>
          <Textarea
            id="scratchpad"
            ref={notes}
            value={scratchpad}
            disabled={phase === "connecting"}
            onChange={(e) => {
              setScratchpad(e.target.value);
              autosave.schedule(e.target.value);
            }}
            placeholder="What you hear. You will see these again in your note."
            className="flex-1 resize-none field-sizing-fixed"
          />
          <p className="text-xs text-muted-foreground" aria-live="polite">
            {autosave.state === "error" ? SAVE_LABEL.error : SAVE_SHORT[autosave.state]}
          </p>
        </div>
      </div>

      {error && phase !== "ending" && (
        <Alert variant="destructive" className="fixed top-16 left-1/2 z-[60] w-full max-w-lg -translate-x-1/2">
          <TriangleAlertIcon aria-hidden />
          <AlertTitle>Could not start the Interview</AlertTitle>
          <AlertDescription>
            {error}. Reload to try again.
          </AlertDescription>
          <div className="col-start-2 mt-3 flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => window.location.reload()}>
              <RotateCcwIcon data-icon="inline-start" aria-hidden />
              Reload the page
            </Button>
            <Link href="/" className={buttonVariants({ variant: "outline" })}>
              <ArrowLeftIcon data-icon="inline-start" aria-hidden />
              Dashboard
            </Link>
          </div>
        </Alert>
      )}

      {target && (
        <div className="fixed inset-0 z-[60] bg-foreground/90 text-white">
          <div
            className="absolute size-9 rounded-full bg-highlight shadow-[0_0_0_10px_color-mix(in_oklch,var(--highlight)_30%,transparent)]"
            style={{ left: target.x - 18, top: target.y - 18 }}
          />
          <p
            role="status"
            className="absolute -translate-x-1/2 text-2xl whitespace-nowrap"
            style={{ left: target.x, top: target.y + 40 }}
          >
            {target.text}
          </p>
        </div>
      )}

      {phase === "ending" && (
        <div className="fixed inset-0 z-[60] grid place-items-center bg-foreground/40 p-4">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>
                <h2>Saving the Recording</h2>
              </CardTitle>
              <CardDescription>Keep this page open.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Progress value={percent}>
                <ProgressLabel>
                  Uploaded {upload?.sent ?? 0} of {upload?.total ?? 0} parts
                </ProgressLabel>
              </Progress>
              {upload?.retrying && <p className="text-muted-foreground">Connection lost, retrying…</p>}
              {upload?.error && <p className="text-destructive">{upload.error}</p>}
              {error && (
                <Alert variant="destructive">
                  <AlertTitle>Could not finish saving</AlertTitle>
                  <AlertDescription className="space-y-2">
                    <p>{error}</p>
                    <Button variant="outline" onClick={() => void call.current?.end()}>
                      Try again
                    </Button>
                  </AlertDescription>
                </Alert>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}
