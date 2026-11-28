"use client";

import {
  ArrowLeftIcon,
  CheckIcon,
  ChevronDownIcon,
  CircleHelpIcon,
  ContrastIcon,
  MinusIcon,
  PlayIcon,
  TriangleAlertIcon,
  XIcon,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { SessionHeader } from "@/components/app-header";
import { Grade, LevelMark, Pill, ScoreBar, type Tone } from "@/components/marks";
import { Details, Section } from "@/components/section";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  api,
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

type Look = { label: string; tone: Tone; icon: LucideIcon };

const CHECK: Record<CheckStatus, Look> = {
  present: { label: "Present", tone: "good", icon: CheckIcon },
  partial: { label: "Partial", tone: "mid", icon: ContrastIcon },
  absent: { label: "Absent", tone: "low", icon: XIcon },
  not_observable: { label: "Not observable", tone: "none", icon: MinusIcon },
  unverified: { label: "Unverified", tone: "none", icon: CircleHelpIcon },
};
// A Check to avoid reads the other way round. It costs credit when it happened.
const AVOID: Partial<Record<CheckStatus, Look>> = {
  present: { label: "Happened", tone: "low", icon: XIcon },
  absent: { label: "Avoided", tone: "good", icon: CheckIcon },
};
const look = (status: CheckStatus, negative = false) => (negative && AVOID[status]) || CHECK[status];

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
  ["student_talk_share", "Your share of talk", pct],
  ["student_median_wpm", "Your speaking rate", (x) => `${x} words per minute`],
  ["median_reply_gap_s", "Pause before you reply", (x) => `${x} s`],
  ["interruptions", "Interruptions", String],
  ["verbal_backchannels", "Spoken backchannels", String],
  ["nods", "Nods", String],
  ["gaze_on_patient_share_listening", "Looking at the Patient while listening", pct],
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
  rule?: boolean;
  nextStep?: string | null;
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

function YesNo({ yes }: { yes: boolean }) {
  return yes ? (
    <span className="inline-flex items-center gap-1">
      <CheckIcon className="size-3.5" aria-hidden />
      Yes
    </span>
  ) : (
    <span className="text-muted-foreground">No</span>
  );
}

/** What to practise and how each Domain scored, side by side in one panel. A summary can sit under the left column or
 * across the bottom, whichever keeps the two columns even. */
function Overview({ steps, domains, left, bottom }: {
  steps: NextStep[];
  domains: Domain[];
  left?: React.ReactNode;
  bottom?: React.ReactNode;
}) {
  return (
    <Card className="grid gap-0 py-0 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)]">
      <div className="flex flex-col">
        <section aria-labelledby="practise" className="space-y-4 p-5">
          <h2 id="practise" className="text-base font-semibold tracking-tight">
            Practise next
          </h2>
          {steps.length ? (
            <ol className="space-y-4">
              {steps.map((s, i) => (
                <li key={s.criterion} className="grid grid-cols-[1.5rem_minmax(0,1fr)] gap-3">
                  <span className="grid size-6 place-items-center rounded-full bg-accent text-xs font-semibold text-accent-foreground tabular-nums">
                    {i + 1}
                  </span>
                  <div className="space-y-1">
                    <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
                      <a
                        href={`#criterion-${s.criterion}`}
                        onClick={(e) => {
                          e.preventDefault();
                          openCriterion(s.criterion);
                        }}
                        className="font-medium underline decoration-border underline-offset-4 hover:decoration-primary"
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
            <p className="text-muted-foreground">No criterion is below level 4.</p>
          )}
        </section>
        {left && <div className="mt-auto border-t p-5">{left}</div>}
      </div>
      <div className="flex flex-col border-t lg:border-t-0 lg:border-l">
        <section aria-labelledby="domains" className="space-y-4 p-5">
          <h2 id="domains" className="text-base font-semibold tracking-tight">
            Domains
          </h2>
          <ul className="space-y-3.5">
            {domains.map((d) => (
              <li key={d.id} className="space-y-1.5">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="min-w-0">{d.name}</span>
                  <span className="shrink-0 text-xs whitespace-nowrap tabular-nums">
                    <span className="font-medium">{d.score ?? "–"}</span>
                    {d.score !== null && <span className="text-muted-foreground"> / 5</span>}
                    <span className="text-muted-foreground"> · weight {Math.round(d.weight * 100)}%</span>
                  </span>
                </div>
                <ScoreBar score={d.score} />
              </li>
            ))}
          </ul>
        </section>
      </div>
      {bottom && <div className="border-t p-5 lg:col-span-2">{bottom}</div>}
    </Card>
  );
}

/** The Interview's measured behaviour, as label and number pairs. */
function Measures({ measures }: { measures: InterviewResult["measures"] }) {
  return (
    <section aria-labelledby="measured" className="space-y-3">
      <h3 id="measured" className="font-sans text-xs font-medium text-muted-foreground">
        Measured in your Recording
      </h3>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-4">
        {MEASURES.map(([key, label, show]) => {
          const v = measures[key];
          if (typeof v !== "number") return null;
          if (key.startsWith("gaze") && measures.gaze_calibrated === false) return null;
          return (
            <div key={key} className="space-y-0.5">
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd className="font-medium tabular-nums">{show(v)}</dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}

function CheckDots({ checks }: { checks: Row["checks"] }) {
  const looks = checks.map((k) => look(k.status, k.negative));
  const n = (t: Tone) => looks.filter((l) => l.tone === t).length;
  const judged = looks.length - n("none");
  const summary = `${n("good")} met, ${n("mid")} partly met, ${n("low")} not met, ${n("none")} not observable`;
  // Each check is its own icon, so the summary reads without colour too.
  return (
    <span className="flex items-center gap-2" title={summary}>
      <span className="flex items-center gap-0.5" aria-hidden>
        {looks.map((l, i) => {
          const Icon = l.icon;
          return <Icon key={i} className={cn("size-3.5", TEXT[l.tone])} />;
        })}
      </span>
      <span className="text-xs whitespace-nowrap text-muted-foreground tabular-nums" aria-hidden>
        {judged ? `${n("good")} of ${judged} met` : "Not observable"}
      </span>
      <span className="sr-only">{summary}</span>
    </span>
  );
}
const TEXT: Record<Tone, string> = { good: "text-success", mid: "text-warning", low: "text-low", none: "text-muted-foreground/60" };

function EvidenceList({ items, onSeek, times }: { items: Evidence[]; onSeek?: (t: number) => void; times: Times }) {
  return (
    <ul className="space-y-1.5">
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
            <span className="mt-0.5 w-16 shrink-0 text-muted-foreground">{WHO[e.speaker]}</span>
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

const COLS = "grid-cols-[4.5rem_minmax(0,1fr)] sm:grid-cols-[7.5rem_minmax(0,1fr)]";

function CheckItem({ k, onSeek, times }: { k: Row["checks"][number]; onSeek?: (t: number) => void; times: Times }) {
  const l = look(k.status, k.negative);
  const unit = unitLabel(k.unit);
  const evidence = (k.evidence ?? []).slice(0, 4).sort((a, b) => a.t - b.t);
  return (
    <li className={cn("grid gap-x-4 gap-y-1.5", COLS)}>
      <Pill tone={l.tone} icon={l.icon} className="justify-self-start">
        {l.label}
      </Pill>
      <div className="min-w-0 space-y-2">
        <p>
          {k.text}
          {k.negative && <span className="ml-2 text-xs whitespace-nowrap text-muted-foreground">To avoid</span>}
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
    <div className="grid grid-cols-[4.5rem_minmax(0,1fr)_auto_1rem] items-center gap-x-4 px-5 py-3 sm:grid-cols-[7.5rem_minmax(0,1fr)_9rem_1rem]">
      <LevelMark level={r.level} empty={r.state === "not_applicable" ? "Not applicable" : "Insufficient evidence"} />
      <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
        <span className="font-medium">{r.name}</span>
        {r.safety && <Pill tone="none">Safety</Pill>}
        {r.beta && <Pill tone="none">Beta</Pill>}
      </span>
      <span className="hidden justify-self-end sm:block">
        {r.checks.length > 0 ? (
          <CheckDots checks={r.checks} />
        ) : (
          r.rule && <span className="text-xs text-muted-foreground">Scored by rule</span>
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
      <details id={`criterion-${r.id}`} className="group scroll-mt-40">
        <summary className="cursor-pointer list-none outline-none hover:bg-muted/50 focus-visible:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset [&::-webkit-details-marker]:hidden">
          {head}
        </summary>
        <div className="space-y-4 px-5 pt-1 pb-5">
          {r.anchor && (
            <div className={cn("grid gap-x-4", COLS)}>
              <div className="col-start-2">
                <Anchor level={r.level} text={r.anchor} />
              </div>
            </div>
          )}
          {r.checks.length > 0 && (
            <ul className="space-y-4">
              {r.checks.map((k, i) => (
                <CheckItem key={`${k.id}-${k.unit ?? i}`} k={k} onSeek={onSeek} times={times} />
              ))}
            </ul>
          )}
          {r.nextStep && r.level !== null && r.level < 5 && (
            <div className={cn("grid gap-x-4", COLS)}>
              <p className="col-start-2 rounded-md bg-accent px-3 py-2 text-accent-foreground">
                <span className="font-medium">Next step:</span> {r.nextStep}
              </p>
            </div>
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
    <Section title={title} description="Open a criterion to see its checks, what was said and what its level means.">
      <div className="-mx-5 -mb-5 border-t">
        {domains.map((d) => {
          const items = rows.filter((r) => r.domain === d.id);
          if (!items.length) return null;
          return (
            <section key={d.id} aria-label={d.name}>
              <h3 className="flex items-baseline justify-between gap-3 border-b bg-muted/60 px-5 py-2 font-sans text-xs font-medium text-muted-foreground">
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
        nextStep: c.next_step,
        checks: c.checks,
      }))
    : r.criteria.map((c) => ({ ...c, anchor: null, checks: [] }));

  return (
    <div className="space-y-6">
      {r.gates.map((g) => (
        <Alert key={g.check} variant="destructive">
          <TriangleAlertIcon aria-hidden />
          <AlertTitle>Safety gate: grade capped at {g.cap}</AlertTitle>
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
      <Overview steps={r.priorities} domains={r.domains} left={<Measures measures={r.measures} />} />
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <div className="space-y-3">
          {detailError && (
            <Alert>
              <TriangleAlertIcon aria-hidden />
              <AlertTitle>The checks behind each level could not be loaded</AlertTitle>
              <AlertDescription>
                <a href={reportUrl(session.id)} target="_blank" rel="noreferrer">
                  Open the Interview report on its own page
                </a>
              </AlertDescription>
            </Alert>
          )}
          <Criteria title="Interview criteria" domains={r.domains} rows={rows} onSeek={video ? seek : undefined} times={times} />
        </div>
        <Section
          title="Recording"
          description={
            video
              ? "Evidence buttons play it from that moment. It opens with the 12-second calibration, so it runs longer than the Interview."
              : undefined
          }
          className="order-first lg:sticky lg:top-40 lg:order-none"
        >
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
            <p className="text-muted-foreground">The Recording is not available.</p>
          )}
        </Section>
      </div>
    </div>
  );
}

/** The four counts behind "what your note missed", each a link to its table. */
function Missed({ r }: { r: RecordResult }) {
  const missing = r.facts.filter((f) => f.status === "absent");
  const cells: [string, number, string][] = [
    ["Facts never asked about", missing.filter((f) => !f.asked).length, "#coverage"],
    ["Asked about, not recorded", missing.filter((f) => f.asked).length, "#coverage"],
    ["ICD-10 ticks to fix", r.icd10.rows.filter((x) => x.status !== "correct").length, "#icd10"],
    ["Risk items missing", r.risk.items.filter((x) => !x.met).length, "#risk"],
  ];
  return (
    <section aria-labelledby="missed" className="space-y-3">
      <h3 id="missed" className="font-sans text-xs font-medium text-muted-foreground">
        What your note missed
      </h3>
      <ul className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {cells.map(([label, n, href]) => (
          <li key={label}>
            <a href={href} className="block h-full rounded-lg border px-3 py-2.5 outline-none hover:bg-muted/50 focus-visible:ring-3 focus-visible:ring-ring/50">
              <span className={cn("block font-heading text-xl font-semibold tabular-nums", n ? "text-low" : "text-success")}>{n}</span>
              <span className="text-xs text-muted-foreground">{label}</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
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
      className="scroll-mt-40"
      title="Facts the note should record"
      description="What the Patient could tell you, whether you asked about it, and whether your note records it."
      action={
        <div role="group" aria-label="Show facts" className="inline-flex rounded-lg border bg-card p-0.5">
          {filters.map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={show === value}
              onClick={() => setShow(value)}
              className={cn(
                "h-7 rounded-md px-2.5 text-xs font-medium whitespace-nowrap tabular-nums outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                show === value ? "bg-muted text-foreground" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {label} {count(value)}
            </button>
          ))}
        </div>
      }
    >
      <div className="-mx-5 -mb-5 border-t">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="pl-5">Fact</TableHead>
              <TableHead>Asked</TableHead>
              <TableHead>In your note</TableHead>
              <TableHead className="pr-5">Your words</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {list.map((f) => (
              <TableRow key={f.id}>
                <TableCell className="min-w-72 py-3 pl-5 align-top whitespace-normal">{f.text}</TableCell>
                <TableCell className="py-3 align-top">
                  <YesNo yes={f.asked} />
                </TableCell>
                <TableCell className="py-3 align-top">
                  <Pill tone={FACT[f.status].tone} icon={FACT[f.status].icon}>
                    {FACT[f.status].label}
                  </Pill>
                </TableCell>
                <TableCell className="min-w-56 py-3 pr-5 align-top whitespace-normal text-muted-foreground italic">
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
    <Section id="icd10" className="scroll-mt-40" title="ICD-10 checklist">
      <div className="-mx-5 border-y">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="pl-5">Symptom</TableHead>
              <TableHead>Patient has it</TableHead>
              <TableHead>You ticked</TableHead>
              <TableHead>Asked</TableHead>
              <TableHead className="pr-5">Result</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {icd.rows.map((row) => (
              <TableRow key={row.symptom}>
                <TableCell className="min-w-52 pl-5 whitespace-normal">{row.label}</TableCell>
                <TableCell>
                  <YesNo yes={row.present} />
                </TableCell>
                <TableCell>
                  <YesNo yes={row.ticked} />
                </TableCell>
                <TableCell>
                  <YesNo yes={row.asked} />
                </TableCell>
                <TableCell className="pr-5">
                  <Pill tone={SYMPTOM[row.status].tone} icon={SYMPTOM[row.status].icon}>
                    {SYMPTOM[row.status].label}
                  </Pill>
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
            "Code your ticks support",
            <span key="t" className="inline-flex flex-wrap items-center gap-2">
              <span className="font-mono">{icd.implied_code ?? "None"}</span>
              {icd.code && !icd.code_consistent && (
                <Pill tone="low" icon={TriangleAlertIcon}>
                  Does not match your code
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
    <Section id="risk" className="scroll-mt-40" title="Risk assessment">
      <ul className="space-y-2">
        {risk.items.map((i) => (
          <li key={i.text} className="flex items-start gap-2">
            {i.met ? (
              <CheckIcon className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
            ) : (
              <XIcon className="mt-0.5 size-4 shrink-0 text-low" aria-hidden />
            )}
            <span className="sr-only">{i.met ? "Done:" : "Missing:"}</span>
            {i.text}
          </li>
        ))}
      </ul>
      <Details
        className="border-t pt-4"
        rows={[
          ["Your overall rating", risk.overall ? capitalise(risk.overall) : "Not rated"],
          ["Accepted here", risk.accepted_overall.map(capitalise).join(" or ")],
        ]}
      />
    </Section>
  );
}

const NO_TIMES: Times = new Map();

function RecordTab({ r }: { r: RecordResult }) {
  const rows: Row[] = r.criteria.map((c) => ({ ...c, rule: c.kind === "rule", nextStep: null }));
  return (
    <div className="space-y-6">
      {r.capped && (
        <Alert variant="destructive">
          <TriangleAlertIcon aria-hidden />
          <AlertTitle>Grade capped at D</AlertTitle>
          <AlertDescription>{r.cap_reason}</AlertDescription>
        </Alert>
      )}
      <Overview steps={r.next_steps} domains={r.domains} bottom={<Missed r={r} />} />
      <Coverage facts={r.facts} />
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Icd10 icd={r.icd10} />
        <Risk risk={r.risk} />
      </div>
      <Criteria title="Assessment note criteria" domains={r.domains} rows={rows} times={NO_TIMES} />
      {r.errors.length > 0 && (
        <Section title="Statements that do not match the Interview">
          <ul className="space-y-4">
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
function GradeTab({ value, label, grade, overall, note, warning, active }: {
  value: string;
  label: string;
  grade: string | null;
  overall: number | null;
  note: string;
  warning?: string | null;
  active: boolean;
}) {
  return (
    <TabsTrigger
      value={value}
      className="h-auto items-center justify-start gap-3 rounded-xl border-transparent bg-muted/70 px-3 py-2.5 text-left whitespace-normal text-foreground transition-[border-color,box-shadow,background-color] hover:bg-muted hover:text-foreground data-active:border-primary data-active:bg-card data-active:shadow-sm data-active:ring-1 data-active:ring-primary sm:px-4"
    >
      <Grade grade={grade} className="size-10 rounded-lg text-lg" />
      <span className="min-w-0 flex-1">
        <span className="flex flex-wrap items-center gap-x-2">
          <span className="font-heading text-md font-semibold">{label}</span>
          {warning && (
            <Pill tone="low" icon={TriangleAlertIcon}>
              {warning}
            </Pill>
          )}
        </span>
        <span className="hidden text-xs font-normal text-muted-foreground sm:block">{note}</span>
      </span>
      <span className="text-right font-normal whitespace-nowrap">
        <span className="font-heading text-xl font-semibold tabular-nums">{overall === null ? "–" : overall.toFixed(2)}</span>
        <span className="text-xs text-muted-foreground"> / 5</span>
        <span className={cn("hidden text-xs sm:block", active ? "font-medium text-primary" : "text-muted-foreground")}>
          {active ? "Shown below" : "Show"}
        </span>
      </span>
    </TabsTrigger>
  );
}

export function Report({ session }: { session: SessionDetail }) {
  const { interview, record } = session.result;
  const iv = interview && !isFailed(interview) ? interview : null;
  const rc = record && !isFailed(record) ? record : null;
  const [tab, setTab] = useState("interview");
  const scored = iv?.criteria.filter((c) => c.level !== null).length ?? 0;
  const recorded = rc?.facts.filter((f) => f.status === "documented").length ?? 0;
  return (
    <>
      <SessionHeader c={session.case} stage="report">
        <Link href="/" className={buttonVariants({ variant: "outline" })}>
          <ArrowLeftIcon data-icon="inline-start" aria-hidden />
          Dashboard
        </Link>
      </SessionHeader>
      <main className="mx-auto w-full max-w-6xl space-y-4 px-4 py-8 sm:px-6">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight">Report</h1>
          <p className="text-muted-foreground">
            {session.case.title} · {formatDateTime(session.created_at)}
          </p>
        </div>
        <Tabs value={tab} onValueChange={(v) => setTab(String(v))} className="gap-6">
          <TabsList className="sticky top-14 z-20 -mx-4 grid h-auto w-auto grid-cols-2 gap-3 rounded-none bg-background/95 px-4 py-3 backdrop-blur group-data-horizontal/tabs:h-auto sm:-mx-6 sm:px-6">
            <GradeTab
              value="interview"
              label="Interview"
              active={tab === "interview"}
              grade={iv?.grade ?? null}
              overall={iv?.overall ?? null}
              note={iv ? `${iv.priorities.length} to practise · ${scored} of ${iv.criteria.length} criteria scored` : "Not graded"}
              warning={iv?.gates.length ? `Capped at ${iv.gates[0].cap}` : null}
            />
            <GradeTab
              value="record"
              label="Assessment note"
              active={tab === "record"}
              grade={rc?.grade ?? null}
              overall={rc?.overall ?? null}
              note={rc ? `${rc.next_steps.length} to practise · ${recorded} of ${rc.facts.length} expected facts recorded` : "Not graded"}
              warning={rc?.capped ? "Capped at D" : null}
            />
          </TabsList>
          <TabsContent value="interview" className="animate-in duration-200 fade-in-0 motion-reduce:animate-none">
            {iv ? <InterviewTab session={session} r={iv} /> : <NotGraded what="The Interview" r={interview as Failed} />}
          </TabsContent>
          <TabsContent value="record" className="animate-in duration-200 fade-in-0 motion-reduce:animate-none">
            {rc ? <RecordTab r={rc} /> : <NotGraded what="The note" r={record as Failed} />}
          </TabsContent>
        </Tabs>
        <p className="border-t pt-4 text-xs text-muted-foreground">
          Formative feedback on what you said and did, and when. It never describes feelings. Beta criteria are measured
          automatically and not yet checked against expert raters.
        </p>
      </main>
    </>
  );
}
