"use client";

import { CheckIcon } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { Fragment } from "react";
import type { Case } from "@/lib/api";
import { cn } from "@/lib/utils";

/** The bar on every page but the call: the wordmark, then whatever the page puts beside it. */
export function AppHeader({ tab, children }: { tab?: Tab; children?: React.ReactNode }) {
  return (
    <header className="sticky top-0 z-30 border-b bg-card">
      <div className="flex h-12 items-center gap-4 px-6">
        {children ?? (
          <>
            <Wordmark />
            <Tabs here={tab} />
          </>
        )}
      </div>
    </header>
  );
}

const TABS = [
  { id: "practise", href: "/", label: "Practise" },
  { id: "generate", href: "/cases/new", label: "Generate a patient" },
] as const;
type Tab = (typeof TABS)[number]["id"];

/** The app's two places: practising on Cases, and generating new ones. */
function Tabs({ here }: { here?: Tab }) {
  return (
    <nav aria-label="Main" className="flex h-full items-stretch gap-1">
      {TABS.map((t) => (
        <Link
          key={t.href}
          href={t.href}
          aria-current={t.id === here ? "page" : undefined}
          className="flex items-center border-b-2 border-transparent px-2 text-sm font-medium text-muted-foreground outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring/50 aria-[current=page]:border-primary aria-[current=page]:text-foreground"
        >
          {t.label}
        </Link>
      ))}
    </nav>
  );
}

/** A page's content, edge to edge under the header. */
export function Page({ className, children }: { className?: string; children: React.ReactNode }) {
  return <main className={cn("w-full flex-1 px-6 py-5", className)}>{children}</main>;
}

function Wordmark({ guard }: { guard?: string }) {
  return (
    <Link
      href="/"
      onClick={(e) => {
        if (guard && !window.confirm(guard)) e.preventDefault();
      }}
      className="flex shrink-0 items-center gap-2 font-heading text-base font-semibold tracking-tight"
    >
      <Image src="/vippy.svg" alt="" width={28} height={28} priority />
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

/** One Session's bar: who the Patient is, the four steps of the Case, and the page's own actions.
 * `guard` asks before the wordmark leaves a timed step. */
export function SessionHeader({ c, stage, guard, children }: { c: Case; stage: Stage; guard?: string; children?: React.ReactNode }) {
  const current = STAGES.findIndex((s) => s.id === stage);
  return (
    <AppHeader>
      <Wordmark guard={guard} />
      <span className="hidden h-4 w-px shrink-0 bg-border lg:block" aria-hidden />
      <p className="hidden min-w-0 flex-1 truncate font-medium lg:block">{c.identity.name}</p>
      <ol aria-label="Steps" className={cn("ml-auto items-center gap-2 lg:ml-0", children ? "hidden md:flex" : "flex")}>
        {STAGES.map((s, i) => (
          <Fragment key={s.id}>
            {i > 0 && <li aria-hidden className={cn("h-px w-4 xl:w-6", i <= current ? "bg-primary/40" : "bg-border")} />}
            <li aria-current={i === current ? "step" : undefined} className="flex items-center gap-1.5 whitespace-nowrap">
              <span
                className={cn(
                  "grid size-[18px] shrink-0 place-items-center rounded-full text-2xs font-medium tabular-nums",
                  i < current && "bg-done text-done-foreground",
                  i === current && "bg-primary text-primary-foreground",
                  i > current && "border text-muted-foreground",
                )}
              >
                {i < current ? <CheckIcon className="size-3" aria-hidden /> : i + 1}
              </span>
              <span className={cn(i === current ? "font-medium" : "hidden md:inline", i !== current && "text-muted-foreground")}>
                {s.label}
                {i < current && <span className="sr-only"> (done)</span>}
              </span>
            </li>
          </Fragment>
        ))}
      </ol>
      {children && <div className="ml-auto flex shrink-0 items-center gap-2 md:ml-6">{children}</div>}
    </AppHeader>
  );
}
