"use client";

import { CheckIcon } from "lucide-react";
import Link from "next/link";
import { Fragment } from "react";
import type { Case } from "@/lib/api";
import { cn } from "@/lib/utils";

/** The bar on every page but the call: the wordmark, then whatever the page puts beside it. */
export function AppHeader({ children }: { children?: React.ReactNode }) {
  return (
    <header className="sticky top-0 z-30 border-b bg-card">
      <div className="flex h-14 items-center gap-4 px-4 sm:px-6">{children ?? <Wordmark />}</div>
    </header>
  );
}

function Wordmark({ guard }: { guard?: string }) {
  return (
    <Link
      href="/"
      onClick={(e) => {
        if (guard && !window.confirm(guard)) e.preventDefault();
      }}
      className="shrink-0 font-heading text-base font-semibold tracking-tight"
    >
      trainr
    </Link>
  );
}

export const STAGES = [
  { id: "door", label: "Door note" },
  { id: "interview", label: "Interview" },
  { id: "note", label: "Assessment note" },
  { id: "report", label: "Report" },
] as const;
export type Stage = (typeof STAGES)[number]["id"];

/** One Session's bar: who the Patient is, the four steps of the Case with their time limits, and the page's own actions.
 * `guard` asks before the wordmark leaves a timed step. */
export function SessionHeader({ c, stage, guard, children }: { c: Case; stage: Stage; guard?: string; children?: React.ReactNode }) {
  const current = STAGES.findIndex((s) => s.id === stage);
  const minutes: Partial<Record<Stage, number>> = {
    interview: c.door_note.interview_minutes,
    note: c.door_note.note_minutes,
  };
  return (
    <AppHeader>
      <Wordmark guard={guard} />
      <span className="hidden h-5 w-px shrink-0 bg-border lg:block" aria-hidden />
      <p className="hidden min-w-0 flex-1 truncate lg:block">
        <span className="font-medium">{c.identity.name}</span>
        <span className="text-muted-foreground"> · {c.title}</span>
      </p>
      <ol aria-label="Steps" className={cn("ml-auto items-center gap-2 lg:ml-0", children ? "hidden md:flex" : "flex")}>
        {STAGES.map((s, i) => (
          <Fragment key={s.id}>
            {i > 0 && <li aria-hidden className={cn("h-px w-4 xl:w-6", i <= current ? "bg-primary/40" : "bg-border")} />}
            <li aria-current={i === current ? "step" : undefined} className="flex items-center gap-2 whitespace-nowrap">
              <span
                className={cn(
                  "grid size-5 shrink-0 place-items-center rounded-full text-xs font-medium tabular-nums",
                  i < current && "bg-accent text-accent-foreground",
                  i === current && "bg-primary text-primary-foreground",
                  i > current && "border text-muted-foreground",
                )}
              >
                {i < current ? <CheckIcon className="size-3" aria-hidden /> : i + 1}
              </span>
              <span className={cn(i === current ? "font-medium" : "hidden md:inline", i > current && "text-muted-foreground")}>
                {s.label}
                {i < current && <span className="sr-only"> (done)</span>}
              </span>
              {minutes[s.id] && i >= current && (
                <span className="hidden text-xs text-muted-foreground tabular-nums xl:inline">{minutes[s.id]} min</span>
              )}
            </li>
          </Fragment>
        ))}
      </ol>
      {children && <div className="ml-auto flex shrink-0 items-center gap-3 md:ml-6">{children}</div>}
    </AppHeader>
  );
}
