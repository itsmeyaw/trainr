"use client";

import { useEffect, useState } from "react";
import { Section } from "@/components/section";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { api, type Debrief, type DebriefTurn, type LockedFact } from "@/lib/api";
import { cn } from "@/lib/utils";

// The Debrief: the server writes every sentence (server/trainr_server/debrief.py); this only lays them out.

const STATUS: Record<LockedFact["status"], string> = { opened: "Opened", hinted: "Said as a hint", locked: "Stayed locked" };
const HEIGHT = ["h-2", "h-4", "h-6", "h-8"]; // guarded … open

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

function Exchange({ t }: { t: DebriefTurn }) {
  return (
    <div className="space-y-1 border-l-2 pl-3 text-muted-foreground">
      <p>
        <span className="font-medium text-foreground">You{t.at !== null && ` (${clock(t.at)})`}:</span>{" "}
        <span className="italic">{t.student}</span>
      </p>
      {t.then.map((x) => (
        <p key={x.turn}>
          <span className="font-medium text-foreground">You (turn {x.turn}):</span>{" "}
          <span className="italic">{x.student}</span>
        </p>
      ))}
      {t.patient && (
        <p>
          <span className="font-medium text-foreground">Patient:</span> <span className="italic">{t.patient}</span>
          {t.cut_off && " …"}
        </p>
      )}
      {t.reply_note && <p className="text-xs">{t.reply_note}</p>}
    </div>
  );
}

function FactCard({ f, all }: { f: LockedFact; all: LockedFact[] }) {
  const below = all.filter((g) => g.after[0] === f.id);
  return (
    <li className="space-y-2">
      <div className="space-y-2 rounded-lg border p-3">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline">{STATUS[f.status]}</Badge>
          {f.red_flag && <Badge variant="outline">Red flag</Badge>}
        </div>
        <p className="font-medium">{f.text}</p>
        {f.words && <p className="text-muted-foreground italic">&ldquo;{f.words}&rdquo;</p>}
        <p className="text-sm text-muted-foreground">{f.rule}</p>
        {f.why && <p>{f.why}</p>}
        {f.touches.length > 0 && (
          <ol className="space-y-3">
            {f.touches.map((t, i) => (
              <li key={i} className="space-y-1.5">
                <p>{t.text}</p>
                <Exchange t={t} />
              </li>
            ))}
          </ol>
        )}
      </div>
      {below.length > 0 && (
        <ul className="ml-4 space-y-3 border-l pl-4">
          {below.map((g) => (
            <FactCard key={g.id} f={g} all={all} />
          ))}
        </ul>
      )}
    </li>
  );
}

function Openness({ o }: { o: NonNullable<Debrief["openness"]> }) {
  const level = (name: string) => o.scale.findIndex((l) => l.name === name);
  return (
    <div className="space-y-3">
      <h3 className="font-medium">How open the Patient was</h3>
      <p className="text-sm text-muted-foreground">{o.caption}</p>
      <p className="text-sm text-muted-foreground">{o.rules}</p>
      <div className="flex h-9 items-end gap-1 border-b pb-px" role="img" aria-label={`Openness after each turn: ${o.levels.join(", ")}`}>
        {o.levels.map((name, i) => (
          <div
            key={i}
            title={`Turn ${i + 1}: ${name}${o.keywords[i] ? `. ${o.keyword_turn}` : ""}`}
            className={cn("w-3 rounded-t-sm", HEIGHT[level(name)], o.keywords[i] ? "bg-primary/30" : "bg-primary")}
          />
        ))}
      </div>
      <dl className="grid grid-cols-[max-content_1fr] gap-x-3 gap-y-0.5 text-sm">
        {o.scale.map((l) => (
          <div key={l.name} className="contents">
            <dt className="font-medium">{l.name}</dt>
            <dd className="text-muted-foreground">{l.meaning}</dd>
          </div>
        ))}
      </dl>
      {o.keywords.some(Boolean) && <p className="text-xs text-muted-foreground">Lighter bars: {o.keyword_turn}</p>}
      {o.moments.length > 0 && (
        <ol className="space-y-3">
          {o.moments.map((m) => (
            <li key={m.turn} className="space-y-1.5">
              <p>{m.text}</p>
              <Exchange t={m} />
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

// inReport: the Record tab exists, so the page can point to it.
export function PatientDebrief({ id, inReport = false }: { id: string; inReport?: boolean }) {
  const [d, setD] = useState<Debrief | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.debrief(id).then(setD, (e: Error) => setError(e.message));
  }, [id]);

  if (error) return <p className="text-muted-foreground">The Patient&apos;s side could not be loaded: {error}</p>;
  if (!d) return null;
  const roots = d.locked.filter((f) => !d.locked.some((g) => g.id === f.after[0]));
  return (
    <Section title="The Patient's side">
      <p className="text-muted-foreground">{d.intro}</p>
      {d.notices.map((n) => (
        <Alert key={n}>
          <AlertDescription>{n}</AlertDescription>
        </Alert>
      ))}
      {d.locked.length > 0 && (
        <div className="space-y-3">
          <h3 className="font-medium">What the Patient kept back</h3>
          <ul className="space-y-3">
            {roots.map((f) => (
              <FactCard key={f.id} f={f} all={d.locked} />
            ))}
          </ul>
        </div>
      )}
      {d.openness && <Openness o={d.openness} />}
      {inReport && d.check !== "empty" && (
        <p className="text-sm text-muted-foreground">
          What else the Interview asked about is in the Report&apos;s Record tab, under &ldquo;Asked in the Interview&rdquo;.
        </p>
      )}
    </Section>
  );
}
