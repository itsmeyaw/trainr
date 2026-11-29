"use client";

// What a Drill shows: what the patient did (at once, from the controller replay) and the Report's own checks for the
// cue (a few seconds later). Practice only: no level, no grade (docs/adr/0010).
import { ArrowLeftIcon, LoaderCircleIcon, RotateCcwIcon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Page, SessionHeader } from "@/components/app-header";
import { DrillRoom } from "@/components/drill-room";
import { look, StatusIcon } from "@/components/report";
import { Section } from "@/components/section";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type DrillCheck, type Outcome, type SessionDetail } from "@/lib/api";

const OPENNESS = ["guarded", "brief", "opening up", "open"];

function Column({ title, o }: { title: string; o: Outcome | null }) {
  return (
    <div className="space-y-2">
      <p className="caps text-muted-foreground">{title}</p>
      {!o ? (
        <p className="text-muted-foreground">Not measured.</p>
      ) : (
        <>
          {o.told.length ? (
            <ul className="space-y-2">
              {o.told.map((f) => (
                <li key={f.id}>
                  <p>{f.text}</p>
                  <p className="border-l-2 pl-3 text-muted-foreground italic">{f.line}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p>Told you nothing new.</p>
          )}
          <p>
            {!o.opened.length
              ? "What the patient keeps back until asked directly stayed back."
              : o.told.some((f) => o.opened.includes(f.id))
                ? "Told you what they keep back until asked directly."
                : "Began to tell you what they keep back, but that reply was cut off."}
          </p>
          <p className="text-muted-foreground">
            Openness: {OPENNESS[o.openness[0]]} → {OPENNESS[o.openness[1]]}, over{" "}
            {o.student_turns === 1 ? "1 turn" : `${o.student_turns} turns`} of yours.
          </p>
          {o.fallback > 0 && (
            <p className="text-xs text-muted-foreground">
              {o.fallback === 1 ? "1 turn" : `${o.fallback} turns`} labelled by the keyword fallback: openness may not
              follow what you said.
            </p>
          )}
        </>
      )}
    </div>
  );
}

function Check({ k }: { k: DrillCheck }) {
  const negative = k.polarity < 0;
  const l = look(k.status, negative);
  // as in the Report: a check to avoid, or one that could not be judged, says so in words
  const tag = negative ? (l.tone === "none" ? "To avoid" : l.label) : l.tone === "none" ? l.label : null;
  return (
    <li className="grid grid-cols-[1.5rem_minmax(0,1fr)] gap-x-3">
      <StatusIcon l={l} className="mt-0.5" />
      <div className="min-w-0 space-y-1.5">
        <p>
          {k.text}
          {tag && <span className="ml-2 text-xs whitespace-nowrap text-muted-foreground">{tag}</span>}
          {k.before && (
            <span className="ml-2 text-xs whitespace-nowrap text-muted-foreground">
              Interview: {look(k.before, negative).label}
            </span>
          )}
        </p>
        {k.quotes.map((q) => (
          <p key={q} className="border-l-2 pl-3 text-muted-foreground italic">
            {q}
          </p>
        ))}
        {k.note && <p className="text-xs leading-relaxed text-muted-foreground">{k.note}</p>}
      </div>
    </li>
  );
}

function Again({ session }: { session: SessionDetail }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const d = session.drill!;
  const again = () => {
    setBusy(true);
    api
      .createDrill(d.parent_id, d.turn_id)
      .then(
        (x) => router.push(`/sessions/${x.id}`),
        (e: Error) => toast.error(e.message),
      )
      .finally(() => setBusy(false));
  };
  return (
    <Button onClick={again} disabled={busy}>
      <RotateCcwIcon data-icon="inline-start" aria-hidden />
      Try again
    </Button>
  );
}

function Frame({ session, children }: { session: SessionDetail; children: React.ReactNode }) {
  return (
    <>
      <SessionHeader c={session.case} stage="report">
        <Link href={`/sessions/${session.drill!.parent_id}`} className={buttonVariants({ variant: "outline" })}>
          <ArrowLeftIcon data-icon="inline-start" aria-hidden />
          Report
        </Link>
      </SessionHeader>
      {children}
    </>
  );
}

export function DrillResult({ session }: { session: SessionDetail }) {
  const [s, setS] = useState(session);
  const r = s.result.drill;
  const waiting = !r || r.checks.status === "running";
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => api.session(s.id).then(setS, () => {}), 1500);
    return () => clearInterval(timer);
  }, [s.id, waiting]);
  const d = s.drill!;
  const minutes = Math.round(d.max_seconds / 60);
  return (
    <Frame session={s}>
      <Page className="space-y-4">
        <div className="flex flex-wrap items-start gap-4">
          <div className="min-w-0 flex-1 space-y-1">
            <h1 className="font-heading text-lg font-medium">Your try · practice, not graded</h1>
            <p className="border-l-2 pl-3 italic">{d.line}</p>
          </div>
          <Again session={s} />
        </div>
        {!r ? (
          <p className="flex items-center gap-2 text-muted-foreground" role="status">
            <LoaderCircleIcon className="size-4 animate-spin" aria-hidden /> Reading back what the patient did…
          </p>
        ) : (
          <>
            {!r.ok && (
              <Alert variant="destructive">
                <TriangleAlertIcon aria-hidden />
                <AlertTitle>This try could not be measured</AlertTitle>
                <AlertDescription>{r.problems.join("; ")}. The exchange is below.</AlertDescription>
              </Alert>
            )}
            <div className="grid items-start gap-4 lg:grid-cols-2">
              <Section title="What the patient did">
                <div className="grid gap-6 md:grid-cols-2">
                  <Column title={`Interview, next ${minutes} min`} o={r.before} />
                  <Column title="This try" o={r.after} />
                </div>
              </Section>
              {r.checks.status !== "off" && (
                <Section title={`Checks for this cue${r.checks.criterion ? ` (${r.checks.criterion})` : ""}`}>
                  {r.checks.status === "running" ? (
                    <p className="flex items-center gap-2 text-muted-foreground" role="status">
                      <LoaderCircleIcon className="size-4 animate-spin" aria-hidden /> Checking…
                    </p>
                  ) : r.checks.status === "done" ? (
                    <ul className="space-y-3">
                      {r.checks.items.map((k) => (
                        <Check key={k.id} k={k} />
                      ))}
                    </ul>
                  ) : r.checks.status === "none" ? (
                    <p className="text-muted-foreground">You said nothing after the line.</p>
                  ) : (
                    <p className="text-muted-foreground">Could not be run this time.</p>
                  )}
                </Section>
              )}
            </div>
            <Section title="Exchange">
              <ul className="space-y-1.5">
                {r.turns.map((t, i) => (
                  <li key={i}>
                    <span className="font-medium">
                      {t.speaker === "student" ? "You" : s.case.identity.name.split(" ")[0]}:
                    </span>{" "}
                    {t.text}
                    {t.interrupted && <span className="text-muted-foreground"> (cut off)</span>}
                  </li>
                ))}
              </ul>
            </Section>
            <p className="text-muted-foreground">
              Here you already knew the cue. To practise noticing it,{" "}
              <Link href="/" className="text-primary underline-offset-4 hover:underline">
                start a new Interview
              </Link>{" "}
              with the other Jordan.
            </p>
          </>
        )}
      </Page>
    </Frame>
  );
}

/** A Drill's page: the room before and during the try, the result after it. */
export function DrillView({ session, onUpdate }: { session: SessionDetail; onUpdate: (s: SessionDetail) => void }) {
  if (session.status === "created") return <DrillRoom session={session} onEnded={onUpdate} />;
  if (session.status === "done") return <DrillResult session={session} />;
  return (
    <Frame session={session}>
      <Page className="py-10">
        <Card className="mx-auto max-w-lg">
          <CardHeader>
            <CardTitle>
              <h1>Try interrupted</h1>
            </CardTitle>
            <CardDescription>The page was left during the Drill, so the call can&apos;t be resumed.</CardDescription>
          </CardHeader>
          <CardFooter>
            <Again session={session} />
          </CardFooter>
        </Card>
      </Page>
    </Frame>
  );
}
