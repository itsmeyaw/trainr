"use client";

import { ArrowRightIcon, CheckIcon, ChevronDownIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { SessionHeader } from "@/components/app-header";
import { Countdown, useCountdown } from "@/components/countdown";
import { PatientDetails, ReferralLetter, referralLine } from "@/components/door-note";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { SAVE_LABEL, SAVE_SHORT, useAutosave } from "@/hooks/use-autosave";
import { api, type Field, type Note, type NoteTemplate, type SessionDetail } from "@/lib/api";
import { cn, parseUtc } from "@/lib/utils";

// Placeholder text shown while a field is empty. It lists generic headings of a psychiatric assessment and nothing from
// the Case. Fields whose label already says it have none.
const HINT: Record<string, string> = {
  hpc: "Onset, duration and course; triggers; effect on work, sleep and daily life",
  past_psychiatric: "Previous episodes, diagnoses, treatment, admissions",
  past_medical: "Physical illness, operations",
  medication_allergies: "Current medication and doses; allergies",
  family: "Mental illness or suicide in the family",
  personal: "Upbringing, education, work, relationships",
  social: "Home, who they live with, support, money, a typical day",
  substance_use: "Alcohol in units a week, drugs, smoking",
  forensic: "Police contact, charges, convictions",
  premorbid: "What they were like before this began",
  mse_appearance: "Self-care, clothing, eye contact, movement, rapport",
  mse_speech: "Rate, volume, tone, amount",
  mse_mood_affect: "Mood in their words; affect as you saw it",
  mse_thought: "Form; content, including preoccupations and thoughts of self-harm",
  mse_perception: "Hallucinations, illusions",
  mse_cognition: "Orientation, attention and memory, as observed",
  mse_insight: "What they make of it; willingness to accept help",
  diagnosis: "Name and ICD-10 code, the same code as in the checklist",
  thoughts: "What, how often, when",
  plan_intent_means: "Any plan or intent, preparations, access to means",
  past_attempts: "When, how, what happened after",
  to_others: "Thoughts or acts of harming anyone",
  from_others: "Exploitation, abuse, being at risk from others",
  self_neglect: "Eating, hygiene, managing at home",
  protective_factors: "People, reasons and plans that keep them safe",
};
const SHORT = new Set(["past_medical", "medication_allergies", "forensic", "diagnosis"]);
// History is long, so it is split into three blocks. A field not listed here still shows, at the end.
const HISTORY_GROUPS: [string, string[]][] = [
  ["Presenting complaint", ["presenting_complaint", "hpc"]],
  ["Background", ["past_psychiatric", "past_medical", "medication_allergies", "family"]],
  ["Personal and social", ["personal", "social", "substance_use", "forensic", "premorbid"]],
];

const filled = (v?: string) => !!v?.trim();
const capitalise = (s: string) => s[0].toUpperCase() + s.slice(1);
// Keeps a hyphenated word on one line, so "self-harm" never wraps after the hyphen.
const noBreak = (label: string) => (
  <span>
    {label.split(/(\S+-\S+)/).map((part, i) => (i % 2 ? <span key={i} className="whitespace-nowrap">{part}</span> : part))}
  </span>
);

type Part = { id: string; title: string; done: number; total: number; summary?: string; fields?: Field[] };

function TextField({ id, label, hint, short, value, onChange }: {
  id: string;
  label: string;
  hint?: string;
  short?: boolean;
  value?: string;
  onChange: (v: string) => void;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id} className="leading-snug">
        {label}
      </Label>
      <Textarea
        id={id}
        value={value ?? ""}
        placeholder={hint}
        onChange={(e) => onChange(e.target.value)}
        className={cn("bg-card", short ? "min-h-9" : "min-h-20")}
      />
    </div>
  );
}

function SymptomTicks({ legend, fields, ticked, onChange }: {
  legend: string;
  fields: Field[];
  ticked: Record<string, boolean>;
  onChange: (key: string, on: boolean) => void;
}) {
  const n = fields.filter((f) => ticked[f.key]).length;
  return (
    <fieldset className="space-y-2">
      <legend className="mb-2 flex w-full items-baseline justify-between gap-3 font-medium">
        {legend}
        <span className="text-xs font-normal text-muted-foreground tabular-nums">
          {n} of {fields.length} ticked
        </span>
      </legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {fields.map((f) => (
          <Label
            key={f.key}
            className="min-h-11 rounded-lg border bg-card px-3 py-2.5 leading-snug font-normal has-data-checked:border-primary/40 has-data-checked:bg-accent"
          >
            <Checkbox checked={!!ticked[f.key]} onCheckedChange={(on) => onChange(f.key, on)} />
            {f.label}
          </Label>
        ))}
      </div>
    </fieldset>
  );
}

/** A chart panel that is closed by default. It is for checking, not for reading while writing. */
function ChartFold({ title, line, children }: { title: string; line: string; children: React.ReactNode }) {
  return (
    <details className="group rounded-xl border bg-card">
      <summary className="cursor-pointer list-none rounded-xl p-4 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
        <span className="flex items-center justify-between gap-3 text-sm font-semibold">
          {title}
          <ChevronDownIcon className="size-4 text-muted-foreground transition-transform group-open:rotate-180" aria-hidden />
        </span>
        <span className="mt-0.5 block text-xs text-muted-foreground">{line}</span>
      </summary>
      <div className="px-4 pb-4">{children}</div>
    </details>
  );
}

export function NoteForm({ session, onSubmitted }: { session: SessionDetail; onSubmitted: (s: SessionDetail) => void }) {
  const { id, case: c } = session;
  const [template, setTemplate] = useState<NoteTemplate | null>(null);
  const [note, setNote] = useState<Note>(session.note);
  const [submitting, setSubmitting] = useState(false);
  const [confirm, setConfirm] = useState(false);
  // Coming back to the note reopens the section the Student was on. The note stays open while the timer runs.
  const [part, setPart] = useState(() => sessionStorage.getItem(`trainr.note-part.${id}`) ?? "history");
  useEffect(() => sessionStorage.setItem(`trainr.note-part.${id}`, part), [id, part]);
  const save = useCallback((n: Note) => api.putNote(id, n), [id]);
  const autosave = useAutosave(save);

  useEffect(() => {
    api.noteTemplate().then(setTemplate, (e: Error) => toast.error(`Could not load the note form: ${e.message}`));
  }, []);
  // Sections differ in length, so a reserved scrollbar gutter stops the page jumping sideways between them.
  useEffect(() => {
    const html = document.documentElement;
    html.style.scrollbarGutter = "stable";
    return () => void (html.style.scrollbarGutter = "");
  }, []);

  const update = (next: Note) => {
    setNote(next);
    autosave.schedule(next);
  };
  const sections = note.sections ?? {};
  const risk = note.risk ?? {};
  const icd = note.icd10 ?? {};
  const setSection = (key: string, v: string) => update({ ...note, sections: { ...sections, [key]: v } });
  const setRisk = (key: string, v: string) => update({ ...note, risk: { ...risk, [key]: v } });

  const submit = async () => {
    if (submitting) return;
    setSubmitting(true);
    try {
      if (!(await autosave.flush())) throw new Error("Your note could not be saved. Check your connection and try again.");
      onSubmitted(await api.submit(id));
    } catch (e) {
      toast.error((e as Error).message);
      setSubmitting(false);
    }
  };

  const ended = session.interview_ended_at;
  const left = useCountdown(
    ended ? parseUtc(ended) + c.door_note.note_minutes * 60_000 : null,
    () => void submit(),
    () => toast.warning("Two minutes left. Your note is submitted automatically at 0:00."),
  );

  // History and the mental state come first, then risk and the ICD-10 checklist, so the diagnosis and plan come last.
  const groups = template?.sections ?? [];
  const assessment = groups.find((g) => g.group === "Assessment");
  const count = (fields: Field[], values: Record<string, string>) => fields.filter((f) => filled(values[f.key])).length;
  const ticks = Object.values(icd.symptoms ?? {}).filter(Boolean).length;
  const ofGroup = (id: string, g: NoteTemplate["sections"][number]): Part => ({
    id,
    title: g.group,
    done: count(g.fields, sections),
    total: g.fields.length,
    fields: g.fields,
  });
  const parts: Part[] = template
    ? [
        ...groups.filter((g) => g !== assessment).map((g, i) => ofGroup(i === 0 ? "history" : `group-${i}`, g)),
        { id: "risk", title: "Risk assessment", done: count(template.risk, risk) + (risk.overall ? 1 : 0), total: template.risk.length + 1 },
        {
          id: "icd10",
          title: "ICD-10 depressive episode checklist",
          done: filled(icd.code) ? 1 : 0,
          total: 1,
          summary: `${ticks} ${ticks === 1 ? "symptom" : "symptoms"} ticked${filled(icd.code) ? ` · ${icd.code}` : ""}`,
        },
        ...(assessment ? [ofGroup("assessment", assessment)] : []),
      ]
    : [];
  const at = Math.max(0, parts.findIndex((p) => p.id === part));
  const next = parts[at + 1];
  const empty = parts.reduce((n, p) => n + p.total - p.done, 0);

  const fieldsOf = (fields: Field[]) =>
    fields.map((f) => (
      <TextField
        key={f.key}
        id={`section-${f.key}`}
        label={f.label}
        hint={HINT[f.key]}
        short={SHORT.has(f.key)}
        value={sections[f.key]}
        onChange={(v) => setSection(f.key, v)}
      />
    ));

  const body = () => {
    if (!template) return null;
    const current = parts[at];
    if (current.id === "risk")
      return (
        <div className="space-y-6">
          <div className="divide-y rounded-xl border bg-card">
            {template.risk.map((f) => (
              <div key={f.key} className="grid gap-2 p-4 sm:grid-cols-[13rem_minmax(0,1fr)] sm:gap-4">
                <Label htmlFor={`risk-${f.key}`} className="leading-snug sm:pt-2">
                  {noBreak(f.label)}
                </Label>
                <Textarea
                  id={`risk-${f.key}`}
                  value={risk[f.key] ?? ""}
                  placeholder={HINT[f.key]}
                  onChange={(e) => setRisk(f.key, e.target.value)}
                  className="min-h-9"
                />
              </div>
            ))}
          </div>
          <fieldset className="space-y-2">
            <legend className="mb-2 font-medium">Overall risk</legend>
            <div className="inline-flex rounded-lg border bg-card p-0.5">
              {template.risk_levels.map((l) => (
                <label
                  key={l}
                  className="grid h-8 min-w-24 cursor-pointer place-items-center rounded-md px-3 text-sm font-medium text-muted-foreground hover:text-foreground has-checked:bg-primary has-checked:text-primary-foreground has-focus-visible:ring-3 has-focus-visible:ring-ring/50"
                >
                  <input
                    type="radio"
                    name="risk-overall"
                    value={l}
                    checked={risk.overall === l}
                    onChange={() => setRisk("overall", l)}
                    className="sr-only"
                  />
                  {capitalise(l)}
                </label>
              ))}
            </div>
          </fieldset>
        </div>
      );
    if (current.id === "icd10")
      return (
        <div className="space-y-6">
          <Label className="min-h-11 rounded-lg border bg-card px-3 py-2.5 font-normal has-data-checked:border-primary/40 has-data-checked:bg-accent">
            <Checkbox
              checked={!!icd.duration_2_weeks}
              onCheckedChange={(on) => update({ ...note, icd10: { ...icd, duration_2_weeks: on } })}
            />
            Symptoms present for at least two weeks
          </Label>
          <SymptomTicks
            legend="Core symptoms"
            fields={template.icd10.core}
            ticked={icd.symptoms ?? {}}
            onChange={(k, on) => update({ ...note, icd10: { ...icd, symptoms: { ...icd.symptoms, [k]: on } } })}
          />
          <SymptomTicks
            legend="Other symptoms"
            fields={template.icd10.other}
            ticked={icd.symptoms ?? {}}
            onChange={(k, on) => update({ ...note, icd10: { ...icd, symptoms: { ...icd.symptoms, [k]: on } } })}
          />
          <div className="space-y-1.5">
            <Label htmlFor="icd10-code">ICD-10 code</Label>
            <Input
              id="icd10-code"
              className="w-48 bg-card font-mono"
              value={icd.code ?? ""}
              onChange={(e) => update({ ...note, icd10: { ...icd, code: e.target.value } })}
            />
          </div>
        </div>
      );
    const fields = current.fields ?? [];
    if (current.id === "history") {
      const listed = new Set(HISTORY_GROUPS.flatMap(([, keys]) => keys));
      const blocks: [string, Field[]][] = [
        ...HISTORY_GROUPS.map(([title, keys]): [string, Field[]] => [title, fields.filter((f) => keys.includes(f.key))]),
        ["Other", fields.filter((f) => !listed.has(f.key))],
      ];
      return (
        <div className="space-y-8">
          {blocks
            .filter(([, block]) => block.length)
            .map(([title, block]) => (
              <section key={title} className="space-y-4">
                <h3 className="border-b pb-2 text-sm font-semibold">{title}</h3>
                {fieldsOf(block)}
              </section>
            ))}
        </div>
      );
    }
    return <div className={cn("grid gap-4", current.id !== "assessment" && "md:grid-cols-2")}>{fieldsOf(fields)}</div>;
  };

  return (
    <>
      <SessionHeader
        c={c}
        stage="note"
        guard={`Leave the assessment note? What you wrote is saved, but the ${c.door_note.note_minutes}-minute timer keeps running.`}
      >
        <span
          title={SAVE_LABEL[autosave.state]}
          aria-live="polite"
          className={cn(
            "hidden text-xs whitespace-nowrap md:inline",
            autosave.state === "error" ? "font-medium text-destructive" : "text-muted-foreground",
          )}
        >
          {SAVE_SHORT[autosave.state]}
        </span>
        <Countdown left={left} />
        <Button variant="outline" disabled={submitting || !template} onClick={() => setConfirm(true)}>
          Submit note
        </Button>
        <AlertDialog open={confirm} onOpenChange={setConfirm}>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Submit your note?</AlertDialogTitle>
              <AlertDialogDescription>
                You cannot change it afterwards. Grading of your Interview and your note starts straight away.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <ul className="divide-y rounded-lg border text-sm">
              {parts.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-3 px-3 py-2">
                  <span>{p.title}</span>
                  <span className={cn("tabular-nums", p.done < p.total && "text-muted-foreground")}>
                    {p.summary ?? `${p.done} of ${p.total} filled`}
                  </span>
                </li>
              ))}
            </ul>
            <AlertDialogFooter>
              <AlertDialogCancel>Keep writing</AlertDialogCancel>
              <AlertDialogAction onClick={() => void submit()} disabled={submitting}>
                {empty ? `Submit with ${empty} ${empty === 1 ? "field" : "fields"} empty` : "Submit note"}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </SessionHeader>

      <div className="mx-auto grid w-full max-w-[90rem] grid-cols-[minmax(0,1fr)] items-start gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[12.5rem_minmax(0,1fr)] xl:grid-cols-[12.5rem_minmax(0,1fr)_20rem]">
        <nav aria-label="Note sections" className="min-w-0 lg:sticky lg:top-20">
          <h1 className="mb-3 font-heading text-lg font-semibold tracking-tight">Assessment note</h1>
          <ol className="flex gap-1 overflow-x-auto pb-1 lg:flex-col lg:overflow-visible lg:pb-0">
            {parts.map((p, i) => (
              <li key={p.id} className="shrink-0">
                <button
                  type="button"
                  aria-current={i === at ? "step" : undefined}
                  onClick={() => setPart(p.id)}
                  className={cn(
                    "flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                    i === at ? "bg-card font-medium shadow-xs ring-1 ring-foreground/10" : "text-muted-foreground hover:bg-card/70 hover:text-foreground",
                  )}
                >
                  <span
                    className={cn(
                      "grid size-5 shrink-0 place-items-center rounded-full text-xs tabular-nums",
                      p.done === p.total ? "bg-primary text-primary-foreground" : "border",
                    )}
                  >
                    {p.done === p.total ? <CheckIcon className="size-3" aria-hidden /> : i + 1}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block whitespace-nowrap lg:whitespace-normal">{p.title}</span>
                    <span className="hidden text-xs font-normal text-muted-foreground tabular-nums lg:block">
                      {p.summary ?? `${p.done} of ${p.total} filled`}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
        </nav>

        <main className="min-w-0 space-y-6">
          {!template ? (
            <p className="text-muted-foreground">Loading the note form…</p>
          ) : (
            <>
              <div className="flex flex-wrap items-baseline justify-between gap-3">
                <h2 className="text-xl font-semibold tracking-tight">{parts[at].title}</h2>
                <span className="text-muted-foreground tabular-nums">
                  Section {at + 1} of {parts.length}
                </span>
              </div>
              <div key={parts[at].id} className="animate-in duration-200 fade-in-0 motion-reduce:animate-none">
                {body()}
              </div>
              <div className="flex items-center justify-between gap-3 border-t pt-4">
                <span className="text-xs text-muted-foreground md:hidden" aria-live="polite">
                  {SAVE_LABEL[autosave.state]}
                </span>
                {next ? (
                  <Button size="lg" className="ml-auto" onClick={() => setPart(next.id)}>
                    Next: {next.title}
                    <ArrowRightIcon data-icon="inline-end" aria-hidden />
                  </Button>
                ) : (
                  <Button size="lg" className="ml-auto" disabled={submitting} onClick={() => setConfirm(true)}>
                    Review and submit
                  </Button>
                )}
              </div>
            </>
          )}
        </main>

        <aside
          aria-label="Chart"
          className="space-y-4 lg:col-span-2 xl:sticky xl:top-20 xl:col-span-1 xl:max-h-[calc(100vh-6.5rem)] xl:overflow-y-auto"
        >
          <section className="space-y-2 rounded-xl border bg-card p-4">
            <h2 className="text-sm font-semibold">Your Interview notes</h2>
            <p className="whitespace-pre-wrap text-muted-foreground">{note.scratchpad || "No notes taken."}</p>
          </section>
          <section className="space-y-1 rounded-xl border bg-card p-4">
            <h2 className="text-sm font-semibold">On arrival</h2>
            <p className="text-muted-foreground">{c.door_note.appearance}</p>
          </section>
          <ChartFold title="Patient" line={`${c.identity.name}, ${c.identity.age} · NHS ${c.identity.nhs_number}`}>
            <PatientDetails c={c} />
          </ChartFold>
          <ChartFold title="Referral letter" line={referralLine(c.referral)}>
            <ReferralLetter r={c.referral} />
          </ChartFold>
        </aside>
      </div>
    </>
  );
}
