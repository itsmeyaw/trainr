"use client";

import { ArrowLeftIcon, CheckIcon, LoaderCircleIcon, TriangleAlertIcon, XIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useLayoutEffect, useState } from "react";
import { toast } from "sonner";
import { AppHeader, Page, SessionHeader } from "@/components/app-header";
import { DoorNote } from "@/components/door-note";
import { DrillView } from "@/components/drill-result";
import { InterviewRoom } from "@/components/interview-room";
import { MomentsCard } from "@/components/moments";
import { NoteForm } from "@/components/note-form";
import { PatientDebrief } from "@/components/patient-debrief";
import { Report } from "@/components/report";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type SessionDetail } from "@/lib/api";
import { cn, formatDateTime } from "@/lib/utils";

/** A centred panel under the Session's bar, for the states between the steps. */
function Holding({ children }: { children: React.ReactNode }) {
  return (
    <Page className="py-10">
      <div className="mx-auto max-w-lg">{children}</div>
    </Page>
  );
}

const Back = () => (
  <Link href="/" className={buttonVariants({ variant: "outline" })}>
    <ArrowLeftIcon data-icon="inline-start" aria-hidden />
    Dashboard
  </Link>
);

type Step = { title: string; detail?: React.ReactNode; state: "done" | "now" | "fail" | "next" };

/** Where grading has got to, as the three steps between submitting the note and reading the Report. */
function Steps({ steps }: { steps: Step[] }) {
  return (
    <ol className="space-y-3" role="status">
      {steps.map(({ title, detail, state }) => (
        <li key={title} className="flex items-start gap-3">
          <span
            className={cn(
              "grid size-5 shrink-0 place-items-center rounded-full",
              state === "done" && "bg-done text-done-foreground",
              state === "now" && "bg-primary text-primary-foreground",
              state === "fail" && "bg-danger-soft text-destructive",
              state === "next" && "border text-muted-foreground",
            )}
          >
            {state === "done" && <CheckIcon className="size-3.5" aria-hidden />}
            {state === "now" && <LoaderCircleIcon className="size-3.5 animate-spin" aria-hidden />}
            {state === "fail" && <XIcon className="size-3.5" aria-hidden />}
          </span>
          <span className="min-w-0">
            <span className={cn("block font-medium", state === "next" && "text-muted-foreground")}>{title}</span>
            {detail && <span className="block text-muted-foreground">{detail}</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}

function Grading({ session }: { session: SessionDetail }) {
  const queued = session.status === "submitted";
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h1>Grading</h1>
        </CardTitle>
        <CardDescription>Takes a few minutes. You can leave and come back.</CardDescription>
      </CardHeader>
      <CardContent>
        <Steps
          steps={[
            { title: "Submitted", detail: session.submitted_at && formatDateTime(session.submitted_at), state: "done" },
            { title: "Grading", detail: queued ? "In the queue" : "Transcribing and scoring", state: "now" },
            { title: "Report", detail: "Opens when ready", state: "next" },
          ]}
        />
      </CardContent>
    </Card>
  );
}

function GradingFailed({ session, busy, onRetry }: { session: SessionDetail; busy: boolean; onRetry: () => void }) {
  const { interview, record } = session.result;
  const errors = (
    [
      ["Interview", interview],
      ["Assessment note", record],
    ] as const
  ).flatMap(([part, r]) => (r && "error" in r ? [`${part}: ${r.error}`] : []));
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h1>Grading failed</h1>
        </CardTitle>
        <CardDescription>Your note is saved. Retry fixes a timeout, not a missing Recording.</CardDescription>
      </CardHeader>
      <CardContent>
        <Steps
          steps={[
            { title: "Submitted", detail: session.submitted_at && formatDateTime(session.submitted_at), state: "done" },
            {
              title: "Grading",
              detail: (
                <span className="block space-y-1 text-destructive">
                  {(errors.length ? errors : [session.error ?? "Unknown error."]).map((e) => (
                    <span key={e} className="block break-words whitespace-pre-wrap">
                      {e}
                    </span>
                  ))}
                </span>
              ),
              state: "fail",
            },
            { title: "Report", detail: "Not available", state: "next" },
          ]}
        />
      </CardContent>
      <CardFooter className="gap-3">
        <Button onClick={onRetry} disabled={busy}>
          Retry grading
        </Button>
        <Back />
      </CardFooter>
    </Card>
  );
}

export function SessionView({ id }: { id: string }) {
  const [session, setSession] = useState<SessionDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [joining, setJoining] = useState(false); // past the door note: camera check and call run in this tab
  const [busy, setBusy] = useState(false);

  // Runs again when the page is shown after navigating away (Next keeps it mounted but hidden).
  useEffect(() => {
    api.session(id).then(setSession, (e: Error) => setLoadError(e.message));
  }, [id]);
  // Hiding the page ends a call in this tab (the room tears it down), so it comes back as interrupted.
  useLayoutEffect(() => () => setJoining(false), []);

  const status = session?.status;
  useEffect(() => {
    if (status !== "submitted" && status !== "grading") return;
    const timer = setInterval(() => api.session(id).then(setSession, () => {}), 3000);
    return () => clearInterval(timer);
  }, [id, status]);

  const act = (call: () => Promise<SessionDetail>) => {
    setBusy(true);
    call()
      .then(setSession, (e: Error) => toast.error(e.message))
      .finally(() => setBusy(false));
  };

  if (loadError)
    return (
      <>
        <AppHeader />
        <Holding>
          <Alert variant="destructive">
            <TriangleAlertIcon aria-hidden />
            <AlertTitle>Could not load this Session</AlertTitle>
            <AlertDescription>{loadError}</AlertDescription>
            <div className="col-start-2 mt-3 flex gap-2">
              <Button variant="outline" onClick={() => window.location.reload()}>
                Try again
              </Button>
              <Back />
            </div>
          </Alert>
        </Holding>
      </>
    );
  if (!session)
    return (
      <>
        <AppHeader />
        <Page>
          <p className="text-muted-foreground">Loading…</p>
        </Page>
      </>
    );

  if (session.drill) return <DrillView session={session} onUpdate={setSession} />;

  switch (session.status) {
    case "created":
      return joining ? (
        <InterviewRoom session={session} onEnded={setSession} />
      ) : (
        <DoorNote c={session.case} onContinue={() => setJoining(true)} />
      );
    case "interview":
      return (
        <>
          <SessionHeader c={session.case} stage="interview" />
          <Holding>
            <Card>
              <CardHeader>
                <CardTitle>
                  <h1>Interview interrupted</h1>
                </CardTitle>
                <CardDescription>It can&apos;t be resumed. You can still write your note. The Interview may not be graded.</CardDescription>
              </CardHeader>
              <CardFooter className="gap-3">
                <Button onClick={() => act(() => api.endInterview(id))} disabled={busy}>
                  Go to the note
                </Button>
                <Back />
              </CardFooter>
            </Card>
          </Holding>
        </>
      );
    case "note":
      return <NoteForm session={session} onSubmitted={setSession} />;
    case "submitted":
    case "grading":
      return (
        <>
          <SessionHeader c={session.case} stage="report">
            <Back />
          </SessionHeader>
          <Holding>
            <Grading session={session} />
          </Holding>
          <Page className="pt-0">
            <MomentsCard sessionId={id} />
            {/* ready at once: no model is called (GLOSSARY: Debrief) */}
            <PatientDebrief id={id} />
          </Page>
        </>
      );
    case "done":
      return <Report session={session} />;
    case "failed":
      return (
        <>
          <SessionHeader c={session.case} stage="report">
            <Back />
          </SessionHeader>
          <Holding>
            <GradingFailed session={session} busy={busy} onRetry={() => act(() => api.regrade(id))} />
          </Holding>
          <Page className="pt-0">
            <PatientDebrief id={id} />
          </Page>
        </>
      );
  }
}
