"use client";

import {
  ArrowLeftIcon,
  CheckIcon,
  ChevronDownIcon,
  CircleHelpIcon,
  MinusIcon,
  PlayIcon,
  TriangleAlertIcon,
  XIcon,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Page, SessionHeader } from "@/components/app-header";
import { FilledDot, Grade, LevelMark, Pill, ScoreBar, type Tone } from "@/components/marks";
import { MomentsCard } from "@/components/moments";
import { PatientDebrief } from "@/components/patient-debrief";
import { Details, Section } from "@/components/section";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  api,
  DIFFICULTIES,
  recordingUrl,
  reportUrl,
  type CheckStatus,
  type Domain,
  type Evidence,
  type Failed,
  type InterviewReport,
  type InterviewResult,
  type NextStep,
  type RecordResult,
  type SessionDetail,
} from "@/lib/api";
import { cn, formatClock, formatDateTime } from "@/lib/utils";

export type Look = { label: string; tone: Tone; icon: LucideIcon | typeof FilledDot };

const CHECK: Record<CheckStatus, Look> = {
  present: { label: "Met", tone: "good", icon: CheckIcon },
  partial: { label: "Partly met", tone: "mid", icon: FilledDot },
  absent: { label: "Not met", tone: "low", icon: XIcon },
  not_observable: { label: "Not observable", tone: "none", icon: MinusIcon },
  unverified: { label: "Unverified", tone: "none", icon: CircleHelpIcon },
};
// A Check to avoid reads the other way round. It costs credit when it happened.
const AVOID: Partial<Record<CheckStatus, Look>> = {
  present: { label: "Happened", tone: "low", icon: XIcon },
  absent: { label: "Avoided", tone: "good", icon: CheckIcon },
};
export const look = (status: CheckStatus, negative = false) => (negative && AVOID[status]) || CHECK[status];

const FACT: Record<RecordResult["facts"][number]["status"], Look> = {
  documented: { label: "Recorded", tone: "good", icon: CheckIcon },
  contradicted: { label: "Contradicted", tone: "low", icon: TriangleAlertIcon },
  absent: { label: "Missing", tone: "low", icon: XIcon },
  unverified: { label: "Unverified", tone: "none", icon: CircleHelpIcon },
};
const SYMPTOM: Record<RecordResult["icd10"]["rows"][number]["status"], Look> = {
  correct: { label: "Correct", tone: "good", icon: CheckIcon },
  missed: { label: "Missed", tone: "low", icon: XIcon },
  wrong: { label: "Ticked, not present", tone: "low", icon: TriangleAlertIcon },
};
const WHO: Record<Evidence["speaker"], string> = { student: "You", patient: "Patient", event: "Measured" };

const pct = (x: number) => `${Math.round(x * 100)}%`;
const MEASURES: [string, string, (x: number) => string][] = [
  ["duration_s", "Interview length", (x) => formatClock(x * 1000)],
  ["student_talk_share", "Share of talk", pct],
  ["student_median_wpm", "Speaking rate", (x) => `${x} wpm`],
  ["median_reply_gap_s", "Pause before reply", (x) => `${x} s`],
  ["interruptions", "Interruptions", String],
  ["verbal_backchannels", "Backchannels", String],
  ["nods", "Nods", String],
  ["gaze_on_patient_share_listening", "Eye contact", pct],
];

const isFailed = (r: object | undefined): r is Failed => !!r && "error" in r;
const capitalise = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s);
const unitLabel = (u?: string) =>
  !u || u === "interview" ? null : /^C\d+$/.test(u) ? `Cue ${u.slice(1)}` : /^A\d+$/.test(u) ? `Action ${u.slice(1)}` : u;
const clock = (t: number) => formatClock(Math.floor(t) * 1000);

// The grader cites utterances and events by id, such as U005 and E003, and calls the Student "the student". Show the
// time instead, and say "you" like the rest of the page.
type Times = Map<string, number>;
const VERB: Record<string, string> = { was: "were", replies: "reply", is: "are", has: "have", does: "do" };
function plain(text: string, times: Times) {
  return capitalise(
    text
      .replace(/^(?:interruption: )?student U\d+ began while patient U\d+ was speaking/i, "you started while the Patient was speaking")
      .replace(/^pause of ([\d.]+) s after patient U\d+ before student reply U\d+/i, "a $1 s pause before your reply")
      .replace(/^gaze notes(?: ([\d.]+) s)?$/i, (_, s) => (s ? `looking at your notes for ${s} s` : "looking at your notes"))
      .replace(/^smile at [\d:.]+$/i, "smile")
      .replace(/\b[UE]\d{3}\b/g, (id) => (times.has(id) ? clock(times.get(id)!) : id))
      .replace(/\bThe student's\b/g, "Your")
      .replace(/\bthe student's\b/g, "your")
      .replace(/\bThe student\b/g, "You")
      .replace(/\bthe student\b/g, "you")
      .replace(/(^|[.!?]\s+)Student\b/g, "$1You")
      .replace(/\b(you|You) (was|replies|is|has|does)\b/g, (_, y: string, v: string) => `${y} ${VERB[v]}`),
  );
}

type Row = {
  id: string;
  name: string;
  domain: string;
  level: number | null;
  state?: string;
  anchor: string | null;
  beta?: boolean;
  safety?: boolean;
  checks: {
    id: string;
    text: string;
    status: CheckStatus;
    negative?: boolean;
    unit?: string;
    note: string;
    quotes?: string[];
    evidence?: Evidence[];
  }[];
};

/** Opens a criterion further down and brings it into view. */
function openCriterion(id: string) {
  const el = document.getElementById(`criterion-${id}`);
  if (!(el instanceof HTMLDetailsElement)) return;
  el.open = true;
  el.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
}

/** Yes or no in a table cell, as a tick or a cross. Neither is a judgement, so both stay neutral.
 * null is a question the grader could not settle, shown in words. */
function Tick({ yes }: { yes: boolean | null }) {
  if (yes === null) return <span className="text-xs text-muted-foreground">Unverified</span>;
  return yes ? (
    <span className="inline-flex">
      <CheckIcon className="size-4" aria-hidden />
      <span className="sr-only">Yes</span>
    </span>
  ) : (
    <span className="inline-flex">
      <XIcon className="size-4 text-muted-foreground/70" aria-hidden />
      <span className="sr-only">No</span>
    </span>
  );
}

const TEXT: Record<Tone, string> = { good: "text-success", mid: "text-warning", low: "text-low", none: "text-muted-foreground/70" };

export function StatusIcon({ l, className }: { l: Look; className?: string }) {
  const Icon = l.icon;
  return (
    <span title={l.label} className={cn("inline-flex", className)}>
      <Icon strokeWidth={2.5} className={cn("size-4", TEXT[l.tone])} aria-hidden />
      <span className="sr-only">{l.label}</span>
    </span>
  );
}

/** What to practise and how each Domain scored, side by side in one panel, with an optional strip across the bottom. */
function Overview({ steps, domains, bottom }: { steps: NextStep[]; domains: Domain[]; bottom?: React.ReactNode }) {
  return (
    <Card className="grid gap-0 py-0 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <section aria-labelledby="practise" className="space-y-3 p-4">
        <h2 id="practise" className="text-md">
          Practise next
        </h2>
        {steps.length ? (
          <ol className="space-y-3">
            {steps.map((s, i) => (
              <li key={s.criterion} className="grid grid-cols-[1.25rem_minmax(0,1fr)] gap-3">
                <span className="mt-px grid size-5 place-items-center rounded-full bg-accent text-2xs font-medium text-accent-foreground tabular-nums">
                  {i + 1}
                </span>
                <div className="space-y-0.5">
                  <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <a
                      href={`#criterion-${s.criterion}`}
                      onClick={(e) => {
                        e.preventDefault();
                        openCriterion(s.criterion);
                      }}
                      className="font-medium underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
                    >
                      {s.name}
                    </a>
                    <LevelMark level={s.level} />
                  </p>
                  <p className="text-muted-foreground">{s.next_step}</p>
                </div>
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-muted-foreground">Nothing below level 4.</p>
        )}
      </section>
      <section aria-labelledby="domains" className="space-y-2 border-t p-4 lg:border-t-0 lg:border-l">
        <h2 id="domains" className="text-md">
          Domains
        </h2>
        <table className="w-full">
          <thead>
            <tr className="caps text-muted-foreground">
              <th className="pb-1 text-left font-medium">Domain</th>
              <th className="pb-1 text-right font-medium">Weight</th>
              <th className="pb-1 text-right font-medium">Score</th>
            </tr>
          </thead>
          <tbody>
            {domains.map((d) => (
              <tr key={d.id}>
                <td className="py-1 pr-3">{d.name}</td>
                <td className="py-1 text-right text-muted-foreground tabular-nums">{Math.round(d.weight * 100)}%</td>
                <td className="py-1 pl-4">
                  <span className="flex items-center justify-end gap-2.5">
                    <ScoreBar score={d.score} className="w-20" />
                    <span className="w-7 text-right font-medium tabular-nums">{d.score ?? "–"}</span>
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      {bottom && <div className="border-t lg:col-span-2">{bottom}</div>}
    </Card>
  );
}

/** The Interview's measured behaviour, as one strip of numbers. */
function Measures({ measures }: { measures: InterviewResult["measures"] }) {
  const shown = MEASURES.filter(
    ([key]) => typeof measures[key] === "number" && !(key.startsWith("gaze") && measures.gaze_calibrated === false),
  );
  return (
    <section aria-labelledby="measured">
      <h3 id="measured" className="caps px-4 pt-3 text-muted-foreground">
        Measured
      </h3>
      <dl className="grid grid-cols-4 lg:grid-cols-8">
        {shown.map(([key, label, show]) => (
          <div key={key} className="flex flex-col justify-between gap-1 px-4 pt-1.5 pb-3">
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="text-md font-medium tabular-nums">{show(measures[key] as number)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function CheckDots({ checks }: { checks: Row["checks"] }) {
  const looks = checks.map((k) => look(k.status, k.negative));
  const n = (t: Tone) => looks.filter((l) => l.tone === t).length;
  const judged = looks.length - n("none");
  const summary = `${n("good")} met, ${n("mid")} partly met, ${n("low")} not met, ${n("none")} not judged`;
  // Each check is its own icon, so the summary reads without colour too.
  return (
    <span className="flex items-center gap-2" title={summary}>
      <span className="flex items-center" aria-hidden>
        {looks.map((l, i) => {
          const Icon = l.icon;
          return <Icon key={i} strokeWidth={2.5} className={cn("size-3.5", TEXT[l.tone])} />;
        })}
      </span>
      <span className="text-xs whitespace-nowrap text-muted-foreground tabular-nums" aria-hidden>
        {judged ? `${n("good")} of ${judged} met` : "Not observable"}
      </span>
      <span className="sr-only">{summary}</span>
    </span>
  );
}

function EvidenceList({ items, onSeek, times }: { items: Evidence[]; onSeek?: (t: number) => void; times: Times }) {
  return (
    <ul className="space-y-1">
      {items.map((e, i) => {
        const time = clock(e.t);
        return (
          <li key={`${e.id}-${i}`} className="flex min-w-0 items-start gap-2 text-xs">
            {onSeek ? (
              <button
                type="button"
                onClick={() => onSeek(e.t)}
                aria-label={`Play the Recording from ${time}`}
                className="inline-flex h-5 shrink-0 items-center gap-1 rounded-md border bg-card px-1.5 font-mono tabular-nums outline-none hover:border-primary/50 hover:text-primary focus-visible:ring-3 focus-visible:ring-ring/50"
              >
                <PlayIcon className="size-2.5" aria-hidden />
                {time}
              </button>
            ) : (
              <span className="inline-flex h-5 shrink-0 items-center rounded-md border px-1.5 font-mono tabular-nums">{time}</span>
            )}
            <span className="mt-0.5 w-14 shrink-0 text-muted-foreground">{WHO[e.speaker]}</span>
            <span className="mt-0.5 min-w-0">{e.speaker === "event" ? plain(e.quote, times) : `"${e.quote}"`}</span>
          </li>
        );
      })}
    </ul>
  );
}

/** Splits "Between level 3 (...) and level 5 (...)" into two labelled lines. A plain anchor gets its Level. */
function Anchor({ level, text }: { level: number | null; text: string }) {
  const m = text.match(/^Between level (\d) \([“"]([\s\S]+?)[”"]\) and level (\d) \([“"]([\s\S]+?)[”"]\)\.?$/);
  if (!m)
    return (
      <p className="text-muted-foreground">
        {level !== null && <span className="font-medium text-foreground">Level {level}: </span>}
        {text}
      </p>
    );
  return (
    <div className="space-y-1 text-muted-foreground">
      <p className="text-xs font-medium text-foreground">Level {level} lies between:</p>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1">
        <dt className="font-medium tabular-nums">{m[1]}</dt>
        <dd>{m[2]}</dd>
        <dt className="font-medium tabular-nums">{m[3]}</dt>
        <dd>{m[4]}</dd>
      </dl>
    </div>
  );
}

const COLS = "grid-cols-[2.5rem_minmax(0,1fr)]";

function CheckItem({ k, onSeek, times }: { k: Row["checks"][number]; onSeek?: (t: number) => void; times: Times }) {
  const l = look(k.status, k.negative);
  // A check to avoid, or one that could not be judged, says so in words: its mark alone reads the wrong way.
  const tag = k.negative ? (AVOID[k.status] ? l.label : "To avoid") : l.tone === "none" ? l.label : null;
  const unit = unitLabel(k.unit);
  const evidence = (k.evidence ?? []).slice(0, 4).sort((a, b) => a.t - b.t);
  return (
    <li className={cn("grid gap-x-3", COLS)}>
      <StatusIcon l={l} className="mt-0.5 justify-self-end" />
      <div className="min-w-0 space-y-1.5">
        <p>
          {k.text}
          {tag && <span className="ml-2 text-xs whitespace-nowrap text-muted-foreground">{tag}</span>}
          {unit && <span className="ml-2 text-xs whitespace-nowrap text-muted-foreground">{unit}</span>}
        </p>
        {evidence.length > 0 && <EvidenceList items={evidence} onSeek={onSeek} times={times} />}
        {k.quotes?.map((q) => (
          <p key={q} className="border-l-2 pl-3 text-muted-foreground italic">
            {q}
          </p>
        ))}
        {k.note && <p className="text-xs leading-relaxed text-muted-foreground">{plain(k.note, times)}</p>}
      </div>
    </li>
  );
}

function CriterionRow({ r, onSeek, times }: { r: Row; onSeek?: (t: number) => void; times: Times }) {
  const more = r.checks.length > 0 || !!r.anchor;
  // Every row has the same four slots, so Levels, names and check summaries line up down the list.
  const head = (
    <div className="grid grid-cols-[2.5rem_minmax(0,1fr)_auto_1rem] items-center gap-x-3 px-4 py-2 sm:grid-cols-[2.5rem_minmax(0,1fr)_9rem_1rem]">
      <span>{r.level !== null && <LevelMark level={r.level} />}</span>
      <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
        <span className="font-medium">{r.name}</span>
        {r.safety && <Pill tone="none">Safety</Pill>}
        {r.beta && <Pill tone="none">Beta</Pill>}
      </span>
      <span className="hidden justify-self-end sm:block">
        {r.level === null ? (
          <span className="text-xs text-muted-foreground">{r.state === "not_applicable" ? "Not applicable" : "Not enough evidence"}</span>
        ) : (
          r.checks.length > 0 && <CheckDots checks={r.checks} />
        )}
      </span>
      <span>
        {more && <ChevronDownIcon className="size-4 text-muted-foreground transition-transform group-open:rotate-180" aria-hidden />}
      </span>
    </div>
  );
  if (!more) return <li>{head}</li>;
  return (
    <li>
      <details id={`criterion-${r.id}`} className="group scroll-mt-32">
        <summary className="cursor-pointer list-none outline-none hover:bg-muted/50 focus-visible:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset [&::-webkit-details-marker]:hidden">
          {head}
        </summary>
        <div className="space-y-3 px-4 pt-1 pb-4">
          {r.anchor && (
            <div className={cn("grid gap-x-3", COLS)}>
              <div className="col-start-2">
                <Anchor level={r.level} text={r.anchor} />
              </div>
            </div>
          )}
          {r.checks.length > 0 && (
            <ul className="space-y-3">
              {r.checks.map((k, i) => (
                <CheckItem key={`${k.id}-${k.unit ?? i}`} k={k} onSeek={onSeek} times={times} />
              ))}
            </ul>
          )}
        </div>
      </details>
    </li>
  );
}

function Criteria({ title, domains, rows, onSeek, times }: {
  title: string;
  domains: Domain[];
  rows: Row[];
  onSeek?: (t: number) => void;
  times: Times;
}) {
  return (
    <Section title={title}>
      <div className="-mx-4 -mb-4 border-t">
        {domains.map((d) => {
          const items = rows.filter((r) => r.domain === d.id);
          if (!items.length) return null;
          return (
            <section key={d.id} aria-label={d.name}>
              <h3 className="caps flex items-baseline justify-between gap-3 border-b bg-muted/60 px-4 py-1.5 text-muted-foreground">
                <span>{d.name}</span>
                <span className="tabular-nums">{d.score === null ? "Not scored" : `${d.score} / 5`}</span>
              </h3>
              <ul className="divide-y border-b last:border-b-0">
                {items.map((r) => (
                  <CriterionRow key={r.id} r={r} onSeek={onSeek} times={times} />
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </Section>
  );
}

function NotGraded({ what, r }: { what: string; r: Failed | undefined }) {
  return (
    <Alert variant="destructive">
      <TriangleAlertIcon aria-hidden />
      <AlertTitle>{what} could not be graded</AlertTitle>
      <AlertDescription className="whitespace-pre-wrap">{r?.error ?? "No result."}</AlertDescription>
    </Alert>
  );
}

function InterviewTab({ session, r }: { session: SessionDetail; r: InterviewResult }) {
  const [detail, setDetail] = useState<InterviewReport | null>(null);
  const [detailError, setDetailError] = useState(false);
  const [times, setTimes] = useState<Times>(new Map());
  const [video, setVideo] = useState(true);
  const player = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (!session.has_report) return;
    api.interviewReport(session.id).then(setDetail, () => setDetailError(true));
    api
      .timeline(session.id)
      .then((t) => setTimes(new Map([...t.utterances, ...t.events].map((x) => [x.id, x.t_start]))), () => {});
  }, [session.id, session.has_report]);

  const seek = (t: number) => {
    const v = player.current;
    if (!v) return;
    v.currentTime = Math.max(0, t - 1);
    void v.play();
    v.scrollIntoView({ block: "nearest", behavior: "smooth" });
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches)
      v.animate([{ outline: "3px solid var(--ring)" }, { outline: "3px solid transparent" }], { duration: 700 });
  };

  const rows: Row[] = detail
    ? detail.criteria.map((c) => ({
        id: c.id,
        name: c.name,
        domain: c.domain,
        level: c.level,
        state: c.state,
        anchor: c.anchor,
        beta: c.beta,
        safety: c.safety_critical,
        checks: c.checks,
      }))
    : r.criteria.map((c) => ({ ...c, anchor: null, checks: [] }));

  return (
    <div className="space-y-4">
      {r.gates.map((g) => (
        <Alert key={g.check} variant="destructive">
          <TriangleAlertIcon aria-hidden />
          <AlertTitle>Capped at {g.cap}</AlertTitle>
          <AlertDescription>{g.reason}</AlertDescription>
        </Alert>
      ))}
      {r.quality.length > 0 && (
        <Alert>
          <TriangleAlertIcon aria-hidden />
          <AlertTitle>Recording quality</AlertTitle>
          <AlertDescription>{r.quality.map((q) => capitalise(q.replaceAll("_", " "))).join(" · ")}</AlertDescription>
        </Alert>
      )}
      <Overview steps={r.priorities} domains={r.domains} bottom={<Measures measures={r.measures} />} />
      <MomentsCard sessionId={session.id} />
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="space-y-3">
          {detailError && (
            <Alert>
              <TriangleAlertIcon aria-hidden />
              <AlertTitle>Checks could not be loaded</AlertTitle>
              <AlertDescription>
                <a href={reportUrl(session.id)} target="_blank" rel="noreferrer">
                  Open the Interview report
                </a>
              </AlertDescription>
            </Alert>
          )}
          <Criteria title="Interview" domains={r.domains} rows={rows} onSeek={video ? seek : undefined} times={times} />
        </div>
        <Section title="Recording" className="order-first lg:sticky lg:top-[8.25rem] lg:order-none">
          {video ? (
            <video
              ref={player}
              src={recordingUrl(session.id)}
              controls
              playsInline
              preload="metadata"
              onError={() => setVideo(false)}
              className="aspect-video w-full rounded-lg bg-foreground object-contain"
            />
          ) : (
            <p className="text-muted-foreground">Not available.</p>
          )}
        </Section>
      </div>
    </div>
  );
}

// The Student's own Appearance and behaviour text beside what the Patient's figure showed on screen. It changes no score.
function Observed({ session }: { session: SessionDetail }) {
  if (!session.case.avatar) return null;
  const own = session.note.sections?.mse_appearance?.trim();
  return (
    <Section
      id="observed"
      title="What the patient showed"
      description="Your note beside what the figure showed on screen. Compare the two. This is not part of the grade."
    >
      <div className="grid gap-6 md:grid-cols-2">
        <div className="space-y-2">
          <h3 className="text-sm text-muted-foreground">Your note: Appearance and behaviour</h3>
          {own ? <p className="whitespace-pre-wrap">{own}</p> : <p className="text-muted-foreground">Left empty.</p>}
        </div>
        <div className="space-y-2">
          <h3 className="text-sm text-muted-foreground">On screen, measured from the figure</h3>
          {session.observed.length ? (
            <ul className="space-y-1">
              {session.observed.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          ) : (
            <p className="text-muted-foreground">Nothing was recorded: the figure was not shown in this Interview.</p>
          )}
        </div>
      </div>
    </Section>
  );
}

type FactFilter = "all" | "absent" | "documented";

function Coverage({ facts }: { facts: RecordResult["facts"] }) {
  const [show, setShow] = useState<FactFilter>("all");
  const count = (s: FactFilter) => (s === "all" ? facts.length : facts.filter((f) => f.status === s).length);
  const filters: [FactFilter, string][] = [
    ["all", "All"],
    ["absent", "Missing"],
    ["documented", "Recorded"],
  ];
  const list = show === "all" ? facts : facts.filter((f) => f.status === show);
  return (
    <Section
      id="coverage"
      className="scroll-mt-32"
      title="Facts"
      action={
        <div role="group" aria-label="Show facts" className="inline-flex rounded-lg bg-muted p-0.5">
          {filters.map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={show === value}
              onClick={() => setShow(value)}
              className={cn(
                "h-6 rounded-md px-2.5 text-xs font-medium whitespace-nowrap tabular-nums outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                show === value ? "bg-card text-foreground shadow-xs ring-1 ring-border" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {label} {count(value)}
            </button>
          ))}
        </div>
      }
    >
      <div className="-mx-4 -mb-4 border-t">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="pl-4">Fact</TableHead>
              <TableHead>Asked</TableHead>
              <TableHead>In your note</TableHead>
              <TableHead className="pr-4">Your words</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {list.map((f) => (
              <TableRow key={f.id}>
                <TableCell className="min-w-72 pl-4 align-top whitespace-normal">
                  {f.text}
                  {f.asked_quote && (
                    <span className="mt-0.5 block text-xs text-muted-foreground italic">You asked: “{f.asked_quote}”</span>
                  )}
                </TableCell>
                <TableCell className="align-top">
                  <Tick yes={f.asked} />
                </TableCell>
                <TableCell className="align-top">
                  <StatusIcon l={FACT[f.status]} />
                </TableCell>
                <TableCell className="min-w-56 pr-4 align-top whitespace-normal text-muted-foreground italic">
                  {f.quote || <span className="not-italic">–</span>}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </Section>
  );
}

function Icd10({ icd }: { icd: RecordResult["icd10"] }) {
  return (
    <Section id="icd10" className="scroll-mt-32" title="ICD-10 checklist">
      <div className="-mx-4 border-y">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="pl-4">Symptom</TableHead>
              <TableHead>Exist</TableHead>
              <TableHead>Ticked</TableHead>
              <TableHead>Asked</TableHead>
              <TableHead className="pr-4">Result</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {icd.rows.map((row) => (
              <TableRow key={row.symptom}>
                <TableCell className="min-w-52 pl-4 whitespace-normal">{row.label}</TableCell>
                <TableCell>
                  <Tick yes={row.present} />
                </TableCell>
                <TableCell>
                  <Tick yes={row.ticked} />
                </TableCell>
                <TableCell>
                  <Tick yes={row.asked} />
                </TableCell>
                <TableCell className="pr-4">
                  <StatusIcon l={SYMPTOM[row.status]} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <Details
        rows={[
          [
            "Two weeks or more",
            <Pill key="d" tone={icd.duration_ok ? "good" : "low"} icon={icd.duration_ok ? CheckIcon : XIcon}>
              {icd.duration_ok ? "Correct" : "Not correct"}
            </Pill>,
          ],
          [
            "Your code",
            <span key="c" className="inline-flex flex-wrap items-center gap-2">
              <span className="font-mono">{icd.code ?? "None"}</span>
              <Pill tone={icd.code_accepted ? "good" : "low"}>{icd.code_accepted ? "Accepted" : "Not accepted"}</Pill>
            </span>,
          ],
          [
            "Ticks suggest",
            <span key="t" className="inline-flex flex-wrap items-center gap-2">
              <span className="font-mono">{icd.implied_code ?? "None"}</span>
              {icd.code && !icd.code_consistent && (
                <Pill tone="low" icon={TriangleAlertIcon}>
                  Doesn&apos;t match
                </Pill>
              )}
            </span>,
          ],
          [
            "Expected",
            <span key="e" className="space-y-1">
              <span className="block">
                <span className="font-mono">{icd.expected_code}</span> {icd.expected_label}
              </span>
              {icd.why && <span className="block text-xs leading-relaxed text-muted-foreground">{icd.why}</span>}
            </span>,
          ],
        ]}
      />
    </Section>
  );
}

function Risk({ risk }: { risk: RecordResult["risk"] }) {
  return (
    <Section id="risk" className="scroll-mt-32" title="Risk assessment">
      <ul className="space-y-1.5">
        {risk.items.map((i) => (
          <li key={i.text} className="flex items-start gap-2">
            <StatusIcon l={i.met ? CHECK.present : CHECK.absent} className="mt-0.5" />
            {i.text}
          </li>
        ))}
      </ul>
      <Details
        className="border-t pt-3"
        rows={[
          ["Your rating", risk.overall ? capitalise(risk.overall) : "None"],
          ["Accepted", risk.accepted_overall.map(capitalise).join(" or ")],
        ]}
      />
    </Section>
  );
}

const NO_TIMES: Times = new Map();

function RecordTab({ r }: { r: RecordResult }) {
  const rows: Row[] = r.criteria;
  return (
    <div className="space-y-4">
      {r.capped && (
        <Alert variant="destructive">
          <TriangleAlertIcon aria-hidden />
          <AlertTitle>Capped at D</AlertTitle>
          <AlertDescription>{r.cap_reason}</AlertDescription>
        </Alert>
      )}
      <Overview steps={r.next_steps} domains={r.domains} />
      <Coverage facts={r.facts} />
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Icd10 icd={r.icd10} />
        <Risk risk={r.risk} />
      </div>
      <Criteria title="Assessment" domains={r.domains} rows={rows} times={NO_TIMES} />
      {r.errors.length > 0 && (
        <Section title="Doesn't match the Interview">
          <ul className="space-y-3">
            {r.errors.map((e, i) => (
              <li key={i} className="space-y-1">
                <p className="border-l-2 border-low/40 pl-3 italic">{e.quote}</p>
                <p className="pl-3.5 text-muted-foreground">{e.problem}</p>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </div>
  );
}

/** A Grade that is also the switch for the feedback below it. */
function GradeTab({ value, label, grade, overall, warning }: {
  value: string;
  label: string;
  grade: string | null;
  overall: number | null;
  warning?: string | null;
}) {
  return (
    <TabsTrigger
      value={value}
      className="h-11 min-w-72 flex-none justify-start gap-3 rounded-lg border-transparent bg-muted px-2 text-left text-muted-foreground transition-[box-shadow,background-color] hover:bg-card hover:text-foreground data-active:bg-card data-active:text-foreground data-active:shadow-sm data-active:ring-1 data-active:ring-primary"
    >
      <Grade grade={grade} className="size-8 text-base" />
      <span className="flex min-w-0 flex-1 items-center gap-2 text-md font-medium">
        {label}
        {warning && (
          <Pill tone="low" icon={TriangleAlertIcon}>
            {warning}
          </Pill>
        )}
      </span>
      <span className="pr-1 font-normal whitespace-nowrap">
        <span className="font-heading text-lg font-medium tabular-nums">{overall === null ? "–" : overall.toFixed(2)}</span>
        <span className="text-xs text-muted-foreground"> / 5</span>
      </span>
    </TabsTrigger>
  );
}

export function Report({ session }: { session: SessionDetail }) {
  const { interview, record } = session.result;
  const iv = interview && !isFailed(interview) ? interview : null;
  const rc = record && !isFailed(record) ? record : null;
  const [tab, setTab] = useState("interview");
  return (
    <>
      <SessionHeader c={session.case} stage="report">
        <Link href="/" className={buttonVariants({ variant: "outline" })}>
          <ArrowLeftIcon data-icon="inline-start" aria-hidden />
          Dashboard
        </Link>
      </SessionHeader>
      <Page className="pt-0">
        <h1 className="sr-only">Report</h1>
        <Tabs value={tab} onValueChange={(v) => setTab(String(v))} className="gap-4">
          <div className="sticky top-12 z-20 -mx-6 flex items-center gap-4 border-b bg-background px-6 py-2.5">
            <TabsList className="h-auto gap-2 bg-transparent p-0 group-data-horizontal/tabs:h-auto">
              <GradeTab
                value="interview"
                label="Interview"
                grade={iv?.grade ?? null}
                overall={iv?.overall ?? null}
                warning={iv?.gates.length ? `Capped at ${iv.gates[0].cap}` : null}
              />
              <GradeTab
                value="record"
                label="Assessment note"
                grade={rc?.grade ?? null}
                overall={rc?.overall ?? null}
                warning={rc?.capped ? "Capped at D" : null}
              />
              <TabsTrigger
                value="patient"
                className="h-11 flex-none rounded-lg border-transparent bg-muted px-4 text-md font-medium text-muted-foreground hover:bg-card hover:text-foreground data-active:bg-card data-active:text-foreground data-active:shadow-sm data-active:ring-1 data-active:ring-primary"
              >
                Patient
              </TabsTrigger>
            </TabsList>
            <p className="ml-auto text-muted-foreground tabular-nums">
              {DIFFICULTIES.find((d) => d.value === session.difficulty)?.text} · {formatDateTime(session.created_at)}
            </p>
          </div>
          <TabsContent value="interview" className="animate-in duration-200 fade-in-0 motion-reduce:animate-none">
            {iv ? <InterviewTab session={session} r={iv} /> : <NotGraded what="The Interview" r={interview as Failed} />}
          </TabsContent>
          <TabsContent value="record" className="animate-in duration-200 fade-in-0 motion-reduce:animate-none">
            <div className="space-y-6">
              {rc ? <RecordTab r={rc} /> : <NotGraded what="The note" r={record as Failed} />}
              <Observed session={session} />
            </div>
          </TabsContent>
          <TabsContent value="patient" className="animate-in duration-200 fade-in-0 motion-reduce:animate-none">
            <PatientDebrief id={session.id} inReport />
          </TabsContent>
        </Tabs>
      </Page>
    </>
  );
}
