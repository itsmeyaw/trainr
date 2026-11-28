"use client";

import { Loader2Icon } from "lucide-react";
import { useEffect, useLayoutEffect, useState } from "react";
import { toast } from "sonner";
import { DoorNote } from "@/components/door-note";
import { InterviewRoom } from "@/components/interview-room";
import { NoteForm } from "@/components/note-form";
import { PatientDebrief } from "@/components/patient-debrief";
import { Report } from "@/components/report";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type SessionDetail } from "@/lib/api";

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
      <Alert variant="destructive">
        <AlertTitle>Could not load this Session</AlertTitle>
        <AlertDescription>{loadError}</AlertDescription>
      </Alert>
    );
  if (!session) return <p className="text-muted-foreground">Loading…</p>;

  switch (session.status) {
    case "created":
      return joining ? (
        <InterviewRoom session={session} onEnded={setSession} />
      ) : (
        <DoorNote c={session.case} onContinue={() => setJoining(true)} />
      );
    case "interview":
      return (
        <Card className="mx-auto max-w-xl">
          <CardHeader>
            <CardTitle>
              <h1>The consultation was interrupted</h1>
            </CardTitle>
            <CardDescription>
              The page was reloaded or left during the Interview, so the call cannot be resumed. You can still write your
              note and get a Report on it; the Interview itself may not be graded.
            </CardDescription>
          </CardHeader>
          <CardFooter>
            <Button onClick={() => act(() => api.endInterview(id))} disabled={busy}>
              Go to the note
            </Button>
          </CardFooter>
        </Card>
      );
    case "note":
      return <NoteForm session={session} onSubmitted={setSession} />;
    case "submitted":
    case "grading":
      return (
        <div className="mx-auto max-w-3xl space-y-6">
          <Card className="mx-auto max-w-xl">
            <CardHeader>
              <CardTitle>
                <h1>Grading your Session</h1>
              </CardTitle>
              <CardDescription>
                Grading usually takes a few minutes. This page updates by itself, or you can come back later.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex items-center gap-2 text-muted-foreground" role="status">
              <Loader2Icon className="size-4 animate-spin" aria-hidden />
              {session.status === "grading" ? "Grading the Interview and the Record…" : "Waiting in the queue…"}
            </CardContent>
          </Card>
          {/* ready at once: no model is called (GLOSSARY: Debrief) */}
          <PatientDebrief id={id} />
        </div>
      );
    case "done":
      return <Report session={session} />;
    case "failed":
      return (
        <div className="mx-auto max-w-xl space-y-4">
          <Alert variant="destructive">
            <AlertTitle>Grading failed</AlertTitle>
            <AlertDescription className="whitespace-pre-wrap">{session.error ?? "Unknown error."}</AlertDescription>
          </Alert>
          <Button onClick={() => act(() => api.regrade(id))} disabled={busy}>
            Retry grading
          </Button>
          <PatientDebrief id={id} />
        </div>
      );
  }
}
