"use client";

// "Try a moment again": the Moments of an Interview whose note is in, that a Drill can go back to
// (server/trainr_server/drills.py). Practice only: nothing here changes a grade (docs/adr/0010).
import { RotateCcwIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Pill } from "@/components/marks";
import { Section } from "@/components/section";
import { Button } from "@/components/ui/button";
import { api, type CheckStatus, type DrillResult, type Moment, type Moments, type Outcome } from "@/lib/api";

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** One line on what the patient did after the cue line. */
export function followed(o: Outcome | null, minutes: number): string {
  if (!o) return "Not measured.";
  const told = o.told.map((f) => f.text.replace(/\.$/, "").toLowerCase());
  const head = told.length
    ? `Next ${minutes} min, the patient told you: ${told.join("; ")}.`
    : `Next ${minutes} min, the patient told you nothing new.`;
  return o.opened.length ? head : `${head} What they keep back until asked directly stayed back.`;
}

/** The Interview Report's view of this cue: a check to avoid that happened, or a wanted one not met. */
function missed(checks: Record<string, CheckStatus>): boolean {
  return Object.entries(checks).some(([id, s]) =>
    /\.(missed|block)$/.test(id) ? s === "present" : /\.(direct|ack)$/.test(id) && s === "absent",
  );
}

export function tryLine(r: DrillResult | null): string {
  if (!r) return "Still being measured.";
  if (!r.ok) return "Could not be measured.";
  const n = r.after?.told.length ?? 0;
  return `The patient told you ${n === 1 ? "1 new fact" : `${n} new facts`}.`;
}

function Row({ sessionId, m, minutes, canStart }: { sessionId: string; m: Moment; minutes: number; canStart: boolean }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const start = () => {
    setBusy(true);
    api
      .createDrill(sessionId, m.turn_id)
      .then(
        (d) => router.push(`/sessions/${d.id}`),
        (e: Error) => toast.error(e.message),
      )
      .finally(() => setBusy(false));
  };
  return (
    <li className="space-y-2 border-b pb-3 last:border-0 last:pb-0">
      <div className="flex flex-wrap items-center gap-2">
        <Pill tone={m.kind === "Risk" ? "low" : "none"}>{m.kind} cue</Pill>
        {m.at_s !== null && <span className="font-mono text-xs text-muted-foreground">{clock(m.at_s)}</span>}
        {missed(m.checks) && <Pill tone="low">Missed</Pill>}
        <Button variant="outline" size="sm" className="ml-auto" onClick={start} disabled={busy || !canStart}>
          <RotateCcwIcon data-icon="inline-start" aria-hidden />
          Try again
        </Button>
      </div>
      <p className="border-l-2 pl-3 italic">{m.line}</p>
      <p className="text-muted-foreground">{followed(m.before, minutes)}</p>
      {m.drills.length > 0 && (
        <ol className="list-decimal space-y-1 pl-5">
          {m.drills.map((d) => (
            <li key={d.id}>
              <Link href={`/sessions/${d.id}`} className="text-primary underline-offset-4 hover:underline">
                {d.status === "done" ? tryLine(d.result) : "Interrupted."}
              </Link>
            </li>
          ))}
        </ol>
      )}
    </li>
  );
}

export function MomentsCard({ sessionId }: { sessionId: string }) {
  const [data, setData] = useState<Moments | null>(null);
  useEffect(() => {
    api.moments(sessionId).then(setData, () => setData(null));
  }, [sessionId]);
  if (!data || (!data.enabled && data.why !== "replay") || !data.moments.length) return null;
  const minutes = Math.round(data.seconds / 60);
  return (
    <Section
      title={`Try a moment again · ${minutes} min, not graded`}
      action={
        <span className="text-muted-foreground tabular-nums">
          {data.used} of {data.limit} used
        </span>
      }
    >
      {data.reason && <p className="text-destructive">{data.reason}</p>}
      <ul className="space-y-3">
        {data.moments.map((m) => (
          <Row
            key={m.turn_id}
            sessionId={sessionId}
            m={m}
            minutes={minutes}
            canStart={data.enabled && data.used < data.limit}
          />
        ))}
      </ul>
    </Section>
  );
}
