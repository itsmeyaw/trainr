"use client";

import { ArrowRightIcon, ChevronRightIcon, ClockIcon, TriangleAlertIcon } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { toast } from "sonner";
import { AppHeader } from "@/components/app-header";
import { useCountdown } from "@/components/countdown";
import { Grade, LevelMark, Pill, type Tone } from "@/components/marks";
import { Section } from "@/components/section";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { API, api, mySessions, type Case, type Failed, type NextStep, type SessionDetail, type Status } from "@/lib/api";
import { cn, formatClock, formatDateTime, parseUtc } from "@/lib/utils";

const STATUS: Record<Status, [string, Tone]> = {
  created: ["Not started", "none"],
  interview: ["Interview", "mid"],
  note: ["Writing note", "mid"],
  submitted: ["Waiting for grading", "none"],
  grading: ["Grading", "none"],
  done: ["Report ready", "good"],
  failed: ["Grading failed", "low"],
};
const SESSION_COLS = "grid-cols-[minmax(0,1fr)_auto] sm:grid-cols-[minmax(0,1fr)_9rem_6.5rem_6.5rem_1rem]";

const graded = <T extends object>(r: T | Failed | undefined): T | null => (r && !("error" in r) ? r : null);

function Portrait({ c, className }: { c: Case; className?: string }) {
  return (
    <span className={cn("relative block shrink-0 overflow-hidden rounded-lg bg-muted", className)}>
      {c.portrait && <Image src={API + c.portrait} alt="" fill unoptimized className="object-cover" />}
    </span>
  );
}

/** The unfinished Session a Student would pick up first. */
function Resume({ s }: { s: SessionDetail }) {
  const left = useCountdown(
    s.status === "note" && s.interview_ended_at ? parseUtc(s.interview_ended_at) + s.case.door_note.note_minutes * 60_000 : null,
    () => {},
  );
  const text: Partial<Record<Status, [string, string]>> = {
    created: ["You have not joined the Interview yet.", "Open the door note"],
    interview: ["The Interview was interrupted.", "Open the Session"],
    note: [left ? `Your assessment note is open, ${formatClock(left)} left.` : "Your assessment note is open.", "Continue the note"],
    submitted: ["Your Session is waiting to be graded.", "Open the Session"],
    grading: ["Your Session is being graded.", "Open the Session"],
  };
  const [line, action] = text[s.status] ?? [];
  if (!line) return null;
  return (
    <div className="flex flex-wrap items-center gap-4 rounded-xl border border-primary/25 bg-accent px-5 py-4">
      <Portrait c={s.case} className="size-10" />
      <div className="min-w-0 flex-1">
        <p className="font-medium">
          {s.case.identity.name} · {s.case.title}
        </p>
        <p className="text-accent-foreground">{line}</p>
      </div>
      <Link href={`/sessions/${s.id}`} className={buttonVariants({ size: "lg" })}>
        {action}
        <ArrowRightIcon data-icon="inline-end" aria-hidden />
      </Link>
    </div>
  );
}

function FocusList({ title, steps }: { title: string; steps: NextStep[] }) {
  if (!steps.length) return null;
  return (
    <div className="space-y-2">
      <h3 className="font-sans text-xs font-medium text-muted-foreground">{title}</h3>
      <ul className="space-y-2">
        {steps.map((s) => (
          <li key={s.criterion} className="flex items-center justify-between gap-3">
            <span className="min-w-0">{s.name}</span>
            <LevelMark level={s.level} />
          </li>
        ))}
      </ul>
    </div>
  );
}

function GradeCell({ label, grade, overall }: { label: string; grade: string | null; overall?: number | null }) {
  return (
    <span className="flex items-center gap-2">
      <span className="text-xs text-muted-foreground sm:sr-only">{label}</span>
      <Grade grade={grade} />
      {overall != null && <span className="text-muted-foreground tabular-nums">{overall.toFixed(2)}</span>}
    </span>
  );
}

export default function Home() {
  const router = useRouter();
  const [cases, setCases] = useState<Case[] | null>(null);
  const [sessions, setSessions] = useState<SessionDetail[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, startTransition] = useTransition();

  useEffect(() => {
    // a Session that no longer exists (e.g. after the database was reset) just drops out of the list
    const mine = Promise.all(mySessions().map((id) => api.session(id).catch(() => null)));
    Promise.all([api.cases(), mine]).then(
      ([c, s]) => {
        setCases(c);
        setSessions(s.filter((x) => x !== null));
      },
      (e: Error) => setError(e.message),
    );
  }, []);

  const start = (caseId: string) =>
    startTransition(async () => {
      try {
        const s = await api.createSession(caseId);
        router.push(`/sessions/${s.id}`);
      } catch (e) {
        toast.error((e as Error).message);
      }
    });

  const unfinished = sessions?.find((s) => s.status !== "done" && s.status !== "failed");
  const latest = sessions?.find((s) => s.status === "done");
  const iv = graded(latest?.result.interview);
  const rc = graded(latest?.result.record);
  const minutes = cases?.[0]?.door_note;
  const manyCases = new Set(sessions?.map((s) => s.case_id)).size > 1;

  return (
    <>
      <AppHeader />
      <main className="mx-auto w-full max-w-6xl space-y-6 px-4 py-8 sm:px-6">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight">Practise a psychiatric consultation</h1>
          <p className="max-w-3xl text-muted-foreground">
            Read the door note, hold a {minutes?.interview_minutes ?? 15}-minute video Interview with the Patient, then write
            your assessment note in {minutes?.note_minutes ?? 15} minutes. Each Session gets a Report on both.
          </p>
        </div>

        {error && (
          <Alert variant="destructive">
            <TriangleAlertIcon aria-hidden />
            <AlertTitle>Could not reach the trainr server</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {unfinished && <Resume s={unfinished} />}

        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <div className="space-y-6">
            <Section title="Cases">
              {!cases && !error && <p className="text-muted-foreground">Loading…</p>}
              <ul className="-mx-5 -mb-5 divide-y border-t">
                {cases?.map((c) => {
                  const runs = sessions?.filter((s) => s.case_id === c.id) ?? [];
                  return (
                    <li key={c.id} className="flex flex-wrap items-center gap-4 px-5 py-4 sm:flex-nowrap">
                      <Portrait c={c} className="size-14" />
                      <div className="min-w-0 flex-1 space-y-1">
                        <h3 className="text-md font-semibold">{c.title}</h3>
                        <p className="text-muted-foreground">
                          {c.identity.name}, {c.identity.age} · {c.door_note.service}
                        </p>
                        <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
                          <span className="inline-flex items-center gap-1">
                            <ClockIcon className="size-3" aria-hidden />
                            Interview {c.door_note.interview_minutes} min · note {c.door_note.note_minutes} min
                          </span>
                          <span>{c.referral.urgency[0].toUpperCase() + c.referral.urgency.slice(1)} referral</span>
                          {runs.length > 0 && (
                            <span>
                              {runs.length} {runs.length === 1 ? "Session" : "Sessions"}
                            </span>
                          )}
                        </p>
                      </div>
                      <Button
                        size="lg"
                        variant={unfinished ? "outline" : "default"}
                        onClick={() => start(c.id)}
                        disabled={starting}
                        className="w-full sm:w-auto"
                      >
                        Start consultation
                      </Button>
                    </li>
                  );
                })}
              </ul>
            </Section>

            <Section title="Your Sessions" description="Sessions you started in this browser.">
              {sessions?.length === 0 && <p className="text-muted-foreground">No Sessions yet.</p>}
              {!!sessions?.length && (
                <div className="-mx-5 -mb-5 border-t">
                  <div
                    aria-hidden
                    className={cn("hidden gap-x-4 border-b px-5 py-2.5 text-xs font-medium text-muted-foreground sm:grid", SESSION_COLS)}
                  >
                    <span>Date</span>
                    <span>Status</span>
                    <span>Interview</span>
                    <span>Note</span>
                  </div>
                  <ul className="divide-y">
                    {sessions.map((s) => {
                      const [label, tone] = STATUS[s.status];
                      return (
                        <li key={s.id}>
                          <Link
                            href={`/sessions/${s.id}`}
                            className={cn(
                              "grid items-center gap-x-4 gap-y-2 px-5 py-3 outline-none hover:bg-muted/50 focus-visible:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset",
                              SESSION_COLS,
                            )}
                          >
                            <span className="min-w-0">
                              <span className="block tabular-nums">{formatDateTime(s.created_at)}</span>
                              {manyCases && <span className="block truncate text-xs text-muted-foreground">{s.case.title}</span>}
                            </span>
                            <span className="justify-self-end sm:justify-self-start">
                              <Pill tone={tone}>{label}</Pill>
                            </span>
                            <GradeCell label="Interview" grade={s.interview_grade} overall={graded(s.result.interview)?.overall} />
                            <span className="justify-self-end sm:justify-self-start">
                              <GradeCell label="Note" grade={s.record_grade} overall={graded(s.result.record)?.overall} />
                            </span>
                            <ChevronRightIcon className="hidden size-4 text-muted-foreground sm:block" aria-hidden />
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}
            </Section>
          </div>

          <Section
            className="lg:sticky lg:top-20"
            title="Practise next"
            description={
              latest && (
                <>
                  From your latest Report, <span className="whitespace-nowrap">{formatDateTime(latest.created_at)}</span>
                </>
              )
            }
            action={
              latest && (
                <Link href={`/sessions/${latest.id}`} className="text-sm font-medium text-primary hover:underline">
                  Open
                </Link>
              )
            }
          >
            {iv || rc ? (
              <>
                <FocusList title="Interview" steps={iv?.priorities ?? []} />
                <FocusList title="Assessment note" steps={rc?.next_steps ?? []} />
              </>
            ) : (
              <p className="text-muted-foreground">Your first Report lists the three things most worth practising.</p>
            )}
          </Section>
        </div>
      </main>
    </>
  );
}
