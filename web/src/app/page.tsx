"use client";

import { ChevronRightIcon, TriangleAlertIcon } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore, useTransition } from "react";
import { toast } from "sonner";
import { AppHeader, Page } from "@/components/app-header";
import { useCountdown } from "@/components/countdown";
import { Grade, LevelMark, Pill, type Tone } from "@/components/marks";
import { Section } from "@/components/section";
import { Segmented } from "@/components/segmented";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  API,
  api,
  DIFFICULTIES,
  mySessions,
  type Case,
  type Difficulty,
  type Failed,
  type NextStep,
  type SessionDetail,
  type Status,
} from "@/lib/api";
import { cn, formatClock, formatDateTime, parseUtc } from "@/lib/utils";

const STATUS: Record<Status, [string, Tone]> = {
  created: ["Not started", "none"],
  interview: ["Interview", "mid"],
  note: ["Writing note", "mid"],
  submitted: ["Waiting", "none"],
  grading: ["Grading", "none"],
  done: ["Report ready", "good"],
  failed: ["Grading failed", "low"],
};
const LEVEL = "trainr.difficulty"; // the last difficulty this browser picked
const savedLevel = (): Difficulty => {
  const v = localStorage.getItem(LEVEL);
  return DIFFICULTIES.find((d) => d.value === v)?.value ?? "normal";
};
const onStorage = (cb: () => void) => {
  window.addEventListener("storage", cb);
  return () => window.removeEventListener("storage", cb);
};
const SESSION_COLS = "grid-cols-[minmax(0,1fr)_auto] sm:grid-cols-[minmax(0,1fr)_7rem_7rem_1rem]";

const graded = <T extends object>(r: T | Failed | undefined): T | null => (r && !("error" in r) ? r : null);

// The patient, plus the label that tells apart two Cases with the same patient.
const caseName = (c: Case) => (c.label ? `${c.identity.name} · ${c.label}` : c.identity.name);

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
    created: ["Not joined yet.", "Open door note"],
    interview: ["Interview interrupted.", "Open"],
    note: [left ? `Note open, ${formatClock(left)} left.` : "Note open.", "Continue note"],
    submitted: ["Waiting for grading.", "Open"],
    grading: ["Being graded.", "Open"],
  };
  const [line, action] = text[s.status] ?? [];
  if (!line) return null;
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-primary/20 bg-accent px-4 py-3">
      <Portrait c={s.case} className="size-8" />
      <p className="min-w-0 flex-1">
        <span className="font-medium">{caseName(s.case)}</span>
        <span className="text-accent-foreground"> · {line}</span>
      </p>
      <Link href={`/sessions/${s.id}`} className={buttonVariants()}>
        {action}
        <ChevronRightIcon data-icon="inline-end" aria-hidden />
      </Link>
    </div>
  );
}

function FocusList({ title, steps }: { title: string; steps: NextStep[] }) {
  if (!steps.length) return null;
  return (
    <div className="space-y-1.5">
      <h3 className="caps text-muted-foreground">{title}</h3>
      <ul className="space-y-1.5">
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
      <Grade grade={grade} className="size-6 text-xs" />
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
  const saved = useSyncExternalStore(onStorage, savedLevel, () => "normal" as Difficulty);
  const [picked, setPicked] = useState<Difficulty | null>(null);
  const difficulty = picked ?? saved;
  const pick = (d: string) => {
    setPicked(d as Difficulty);
    localStorage.setItem(LEVEL, d);
  };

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
        const s = await api.createSession(caseId, difficulty);
        router.push(`/sessions/${s.id}`);
      } catch (e) {
        toast.error((e as Error).message);
      }
    });

  const unfinished = sessions?.find((s) => s.status !== "done" && s.status !== "failed");
  const latest = sessions?.find((s) => s.status === "done");
  const iv = graded(latest?.result.interview);
  const rc = graded(latest?.result.record);
  const manyCases = new Set(sessions?.map((s) => s.case_id)).size > 1;

  return (
    <>
      <AppHeader tab="practise" />
      <Page className="space-y-4">
        <h1 className="sr-only">Dashboard</h1>

        {error && (
          <Alert variant="destructive">
            <TriangleAlertIcon aria-hidden />
            <AlertTitle>Could not reach the trainr server</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        {unfinished && <Resume s={unfinished} />}

        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <div className="space-y-4">
            <Section
              title="Cases"
              action={<Segmented name="difficulty" label="Difficulty" value={difficulty} options={DIFFICULTIES} onChange={pick} />}
            >
              {!cases && !error && <p className="text-muted-foreground">Loading…</p>}
              <ul className="-mx-4 -mb-4 divide-y border-t">
                {cases?.map((c) => (
                  <li key={c.id} className="flex items-center gap-3 px-4 py-3">
                    <Portrait c={c} className="size-10" />
                    <h3 className="min-w-0 flex-1 font-sans text-md font-medium">
                      {c.identity.name}, {c.identity.age}
                      {c.label && <span className="font-normal text-muted-foreground"> · {c.label}</span>}
                    </h3>
                    <Button variant={unfinished ? "outline" : "default"} onClick={() => start(c.id)} disabled={starting}>
                      Start
                      <ChevronRightIcon data-icon="inline-end" aria-hidden />
                    </Button>
                  </li>
                ))}
              </ul>
            </Section>

            <Section title="Sessions">
              {sessions?.length === 0 && <p className="text-muted-foreground">None yet.</p>}
              {!!sessions?.length && (
                <div className="-mx-4 -mb-4 border-t">
                  <div
                    aria-hidden
                    className={cn("caps hidden gap-x-4 border-b px-4 py-1.5 text-muted-foreground sm:grid", SESSION_COLS)}
                  >
                    <span>Date</span>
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
                              "grid items-center gap-x-4 gap-y-2 px-4 py-2 outline-none hover:bg-muted/50 focus-visible:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset",
                              SESSION_COLS,
                            )}
                          >
                            <span className="min-w-0">
                              <span className="block tabular-nums">{formatDateTime(s.created_at)}</span>
                              {manyCases && <span className="block truncate text-xs text-muted-foreground">{caseName(s.case)}</span>}
                            </span>
                            {s.status === "done" ? (
                              <>
                                <GradeCell label="Interview" grade={s.interview_grade} overall={graded(s.result.interview)?.overall} />
                                <span className="justify-self-end sm:justify-self-start">
                                  <GradeCell label="Note" grade={s.record_grade} overall={graded(s.result.record)?.overall} />
                                </span>
                              </>
                            ) : (
                              // Until it is graded, the status takes the place of both grades.
                              <span className="justify-self-end sm:col-span-2 sm:justify-self-start">
                                <Pill tone={tone}>{label}</Pill>
                              </span>
                            )}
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
            className="lg:sticky lg:top-17"
            title="Practise next"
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
              <p className="text-muted-foreground">Your first Report lists what to practise.</p>
            )}
          </Section>
        </div>
      </Page>
    </>
  );
}
