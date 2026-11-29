"use client";

// A Drill (server/trainr_server/drills.py): the patient says one line of an earlier Interview again, in the same state,
// and the student has two minutes. Not recorded and never graded, so unlike interview-room.tsx there is no camera,
// Recording, Calibration or client log, and the browser's own echo cancellation makes headphones optional.
import {
  ArrowLeftIcon,
  ChevronRightIcon,
  LoaderCircleIcon,
  PhoneOffIcon,
  TimerIcon,
  TriangleAlertIcon,
} from "lucide-react";
import { Room, RoomEvent, Track } from "livekit-client";
import Image from "next/image";
import Link from "next/link";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Page, SessionHeader } from "@/components/app-header";
import { useCountdown } from "@/components/countdown";
import { PatientFigure, type AvatarLog, type Moment } from "@/components/patient-figure";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { API, api, type SessionDetail } from "@/lib/api";
import { cn, formatClock } from "@/lib/utils";

type Phase = "intro" | "connecting" | "waiting" | "listening" | "live" | "ending";

const STATUS: Record<Exclude<Phase, "intro">, string> = {
  connecting: "Connecting…",
  waiting: "Coming back to this moment…",
  listening: "Listen",
  live: "Your turn",
  ending: "Ending…",
};
const NO_VOICE_MS = 15_000; // the patient says its line within seconds of "begin"; past this the Drill did not start
const noLog: AvatarLog = () => {}; // a Drill keeps no client log
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const signal = (msg: "begin" | "end") => new TextEncoder().encode(msg);
// Captions drop ElevenLabs audio tags such as "[sighs]", including one still arriving.
const caption = (text: string) =>
  text
    .replace(/\[[^\]]*\]?/g, "")
    .replace(/\s+/g, " ")
    .trim();

function TrackVideo({ track, className }: { track: Track; className?: string }) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const el = ref.current!;
    track.attach(el);
    return () => void track.detach(el);
  }, [track]);
  return <video ref={ref} autoPlay muted playsInline className={className} />;
}

export function DrillRoom({ session, onEnded }: { session: SessionDetail; onEnded: (s: SessionDetail) => void }) {
  const { id, case: c } = session;
  const drill = session.drill!;
  const [phase, setPhase] = useState<Phase>("intro");
  const [error, setError] = useState<string | null>(null);
  const [mute, setMute] = useState(false); // the browser blocked the patient's audio until a click
  const [patientVideo, setPatientVideo] = useState<Track | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [agent, setAgent] = useState("listening"); // lk.agent.state of the patient, for the photo figure
  const [patientAudio, setPatientAudio] = useState<MediaStreamTrack | null>(null);
  const [studentAudio, setStudentAudio] = useState<MediaStreamTrack | null>(null);
  const [moment, setMoment] = useState<Moment | null>(null); // the agent's cue to act out an anger moment
  const [lines, setLines] = useState({ patient: "", student: "" });
  const [deadline, setDeadline] = useState<number | null>(null);
  const call = useRef<{
    room: Room;
    end: () => Promise<void>;
    teardown: () => void;
  } | null>(null);
  const left = useCountdown(deadline, () => void call.current?.end());

  // Leaving the page ends the call (Next keeps a left page mounted but hidden, so this runs on hide too); shown
  // again, the page starts from the intro and the Session, reloaded, says the try was interrupted.
  useEffect(() => () => call.current?.teardown(), []);
  useLayoutEffect(
    () => () => {
      setPhase("intro");
      setDeadline(null);
      setPatientAudio(null);
      setStudentAudio(null);
    },
    [],
  );

  function start() {
    const room = new Room({ adaptiveStream: false, dynacast: false });
    void room.startAudio(); // in the click, so the browser lets the patient play
    setPhase("connecting");
    run(room).catch((e: Error) => {
      call.current?.teardown();
      setPhase("intro");
      setError(`${e.name}: ${e.message}`);
    });
  }

  async function run(room: Room) {
    const players: HTMLMediaElement[] = [];
    let audio = false;
    let spoke = false; // the patient has begun its opening line
    let live = false;
    let ending = false;
    let dead = false;

    const teardown = () => {
      dead = true;
      void room.disconnect();
      players.forEach((el) => el.remove());
    };
    async function end() {
      if (ending || dead) return;
      ending = true;
      setPhase("ending");
      await room.localParticipant.publishData(signal("end"), { reliable: true, topic: "trainr" }).catch(() => {});
      teardown();
      try {
        onEnded(await api.endDrill(id));
      } catch {
        onEnded(await api.session(id)); // ended already, e.g. by a lost response
      }
    }
    call.current = { room, end, teardown };

    room.on(RoomEvent.TrackSubscribed, (track, publication) => {
      if (track.kind === Track.Kind.Audio) {
        players.push(document.body.appendChild(track.attach())); // a plain <audio>, as echo cancellation expects
        audio = true;
        // the voice, not the filler sounds, opens the photo figure's mouth (as in interview-room.tsx)
        if (publication.trackName !== "patient_filler") setPatientAudio((a) => a ?? track.mediaStreamTrack);
      } else if (track.kind === Track.Kind.Video) {
        setPatientVideo((v) => v ?? track);
      }
    });
    room.on(RoomEvent.TrackUnsubscribed, (track) => setPatientVideo((v) => (v === track ? null : v)));
    room.on(RoomEvent.AudioPlaybackStatusChanged, () => setMute(!room.canPlaybackAudio));
    // The clock starts when the opening line has been said: speaking, then anything else, once.
    const agentState = () => {
      const states = [...room.remoteParticipants.values()].map((p) => p.attributes["lk.agent.state"]);
      const now = states.includes("speaking");
      setSpeaking(now);
      setAgent(states.find(Boolean) ?? "listening");
      if (now) spoke = true;
      else if (spoke && !live) {
        live = true;
        setPhase("live");
        setDeadline(Date.now() + drill.max_seconds * 1000);
      }
    };
    room.on(RoomEvent.ParticipantAttributesChanged, agentState);
    room.on(RoomEvent.ParticipantDisconnected, agentState);
    room.on(RoomEvent.DataReceived, (payload, _from, _kind, topic) => {
      if (topic !== "trainr.avatar") return; // the agent's messages to the figure (agent/trainr_agent/main.py)
      try {
        const m = JSON.parse(new TextDecoder().decode(payload));
        if (m.type === "avatar_moment" && typeof m.emotion === "string") setMoment({ emotion: m.emotion, at: Date.now() });
      } catch {
        // not ours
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
    room.on(RoomEvent.Disconnected, () => void end()); // dropped, or the patient's time ran out
    const mic = await room.localParticipant.setMicrophoneEnabled(true); // browser defaults: echo cancellation on
    if (mic?.track) setStudentAudio(mic.track.mediaStreamTrack); // the photo figure reacts when the student stops
    setPhase("waiting");
    // An uninterruptible line must not play into a muted page: "begin" only once the patient can be heard.
    while (!audio || !room.canPlaybackAudio) {
      setMute(audio && !room.canPlaybackAudio);
      await sleep(200);
      if (dead || ending) return;
    }
    await room.localParticipant.publishData(signal("begin"), {
      reliable: true,
      topic: "trainr",
    });
    setPhase("listening");
    await sleep(NO_VOICE_MS);
    if (!spoke && !dead && !ending) {
      setError("The patient did not come back to this moment. Try again in a minute.");
      void end();
    }
  }

  if (phase === "intro")
    return (
      <>
        <SessionHeader c={c} stage="report">
          <Link href={`/sessions/${drill.parent_id}`} className={buttonVariants({ variant: "outline" })}>
            <ArrowLeftIcon data-icon="inline-start" aria-hidden />
            Report
          </Link>
        </SessionHeader>
        <Page className="py-10">
          <Card className="mx-auto max-w-lg">
            <CardHeader>
              <CardTitle>
                <h1>Try this moment again</h1>
              </CardTitle>
              <CardDescription>
                Same patient, same point. {Math.round(drill.max_seconds / 60)} minutes. Practice, not graded.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="caps text-muted-foreground">Just before</p>
              <ul className="space-y-1.5">
                {drill.context.map(([role, text], i) => (
                  <li key={i}>
                    <span className="font-medium">{role === "user" ? "You" : c.identity.name.split(" ")[0]}:</span>{" "}
                    {text}
                  </li>
                ))}
              </ul>
              <p className="caps text-muted-foreground">The patient says again</p>
              <p className="border-l-2 pl-3 italic">{drill.line}</p>
              {error && (
                <Alert variant="destructive">
                  <TriangleAlertIcon aria-hidden />
                  <AlertTitle>Could not start</AlertTitle>
                  <AlertDescription>{error}</AlertDescription>
                </Alert>
              )}
            </CardContent>
            <CardFooter>
              <Button onClick={start}>
                Start
                <ChevronRightIcon data-icon="inline-end" aria-hidden />
              </Button>
            </CardFooter>
          </Card>
        </Page>
      </>
    );

  const waiting = phase === "connecting" || phase === "waiting";
  return (
    <div className="fixed inset-0 z-50 grid grid-rows-[auto_1fr] bg-background text-foreground">
      <header className="flex h-12 items-center gap-3 border-b bg-card px-4">
        <span className="font-heading text-md font-medium">{c.identity.name}</span>
        <span role="status" className={cn("flex items-center gap-2 text-sm", phase !== "listening" && "text-muted-foreground")}>
          <span
            aria-hidden
            className={cn("size-2 rounded-full", phase === "live" ? "bg-success" : "animate-pulse bg-muted-foreground/50")}
          />
          {STATUS[phase]}
        </span>
        <span className="text-sm text-muted-foreground">Practice, not graded</span>
        <div className="ml-auto flex items-center gap-2">
          {left !== null && (
            <span
              role="timer"
              className={cn(
                "inline-flex h-8 items-center gap-1.5 rounded-lg border bg-card px-2.5 text-sm tabular-nums",
                left <= 20_000 && "border-destructive/30 bg-danger-soft font-medium text-destructive",
              )}
            >
              <TimerIcon className="size-3.5" aria-hidden />
              {formatClock(left)}
            </span>
          )}
          <Button variant="destructive" onClick={() => void call.current?.end()} disabled={phase === "ending"}>
            <PhoneOffIcon aria-hidden />
            End
          </Button>
        </div>
      </header>
      <div className="grid min-h-0 bg-background p-2">
        <div
          className={cn(
            "relative grid min-h-0 place-items-center overflow-hidden rounded-xl bg-foreground text-background ring-primary transition-shadow",
            speaking && "ring-4",
          )}
        >
          {patientVideo ? (
            <TrackVideo track={patientVideo} className="size-full object-contain" />
          ) : c.avatar ? (
            <PatientFigure
              avatar={c.avatar}
              state={agent}
              audio={patientAudio}
              mic={studentAudio}
              live={phase === "live"}
              log={noLog}
              moment={moment}
            />
          ) : c.portrait ? (
            <Image src={API + c.portrait} alt={`Photo of ${c.identity.name}`} fill unoptimized className="object-cover" />
          ) : (
            <span className="text-lg">{c.identity.name}</span>
          )}
          {waiting && (
            <div className="absolute inset-0 grid place-items-center bg-foreground/70 backdrop-blur-xs">
              <p className="flex items-center gap-2 text-lg font-medium text-white">
                <LoaderCircleIcon className="size-6 animate-spin" aria-hidden />
                {STATUS[phase]}
              </p>
            </div>
          )}
          <div className="absolute inset-x-6 bottom-4 flex flex-col items-center gap-1 text-center">
            {lines.patient && <p className="rounded-md bg-black/70 px-3 py-1 text-lg text-white">{lines.patient}</p>}
            {lines.student && (
              <p className="rounded-md bg-black/50 px-3 py-1 text-sm text-white/80">You: {lines.student}</p>
            )}
          </div>
          {mute && (
            <Button className="absolute top-4" onClick={() => void call.current?.room.startAudio()}>
              Allow sound
            </Button>
          )}
        </div>
      </div>
      {error && (
        <Alert variant="destructive" className="fixed top-16 left-1/2 z-[60] w-full max-w-lg -translate-x-1/2">
          <TriangleAlertIcon aria-hidden />
          <AlertTitle>Drill stopped</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
    </div>
  );
}
