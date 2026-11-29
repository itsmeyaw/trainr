"use client";

import { CheckIcon, ChevronDownIcon, ChevronRightIcon } from "lucide-react";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { SAVE_LABEL, SAVE_SHORT, useAutosave } from "@/hooks/use-autosave";
import { api, type Field, type Mark, type Note, type NoteTemplate, type SessionDetail } from "@/lib/api";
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
    <div className="space-y-1">
      <Label htmlFor={id} className="leading-snug">
        {label}
      </Label>
      <Textarea
        id={id}
        value={value ?? ""}
        placeholder={hint}
        onChange={(e) => onChange(e.target.value)}
        className={cn("bg-card", short ? "min-h-8" : "min-h-16")}
      />
    </div>
  );
}

const markOf = (v?: boolean | Mark): Mark | "" => (v === true || v === "present" ? "present" : v === "absent" ? "absent" : "");

/** One choice from a few, as a grey track with the chosen option a white chip. */
function Segmented({ name, label, value, options, onChange }: {
  name: string;
  label: string;
  value: string;
  options: { value: string; text: string }[];
  onChange: (v: string) => void;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-lg bg-muted p-0.5">
      {options.map((o) => (
        <label
          key={o.value}
          className="grid h-7 min-w-20 cursor-pointer place-items-center rounded-md px-3 text-sm font-medium text-muted-foreground hover:text-foreground has-checked:bg-card has-checked:text-foreground has-checked:shadow-xs has-checked:ring-1 has-checked:ring-border has-focus-visible:ring-3 has-focus-visible:ring-ring/50"
        >
          <input
            type="radio"
            name={name}
            value={o.value}
            checked={value === o.value}
            onChange={() => onChange(o.value)}
            className="sr-only"
          />
          {o.text}
        </label>
      ))}
    </div>
  );
}

const MARKS = [
  { value: "present", text: "Present" },
  { value: "absent", text: "Absent" },
  { value: "", text: "Not assessed" },
];

function SymptomMarks({ legend, fields, marks, onChange }: {
  legend: string;
  fields: Field[];
  marks: Record<string, boolean | Mark>;
  onChange: (key: string, m: Mark | "") => void;
}) {
  const n = fields.filter((f) => markOf(marks[f.key])).length;
  return (
    <fieldset className="space-y-2">
      <legend className="mb-1.5 flex w-full items-baseline justify-between gap-3 font-medium">
        {legend}
        <span className="text-xs font-normal text-muted-foreground tabular-nums">{n}/{fields.length} assessed</span>
      </legend>
      <div className="divide-y rounded-xl border bg-card">
        {fields.map((f) => (
          <div key={f.key} className="flex items-center justify-between gap-4 px-3 py-1.5">
            <span className="leading-snug">{f.label}</span>
            <Segmented
              name={`symptom-${f.key}`}
              label={f.label}
              value={markOf(marks[f.key])}
              options={MARKS}
              onChange={(v) => onChange(f.key, v as Mark | "")}
            />
          </div>
        ))}
      </div>
    </fieldset>
  );
}

/** A chart panel that is closed by default. It is for checking, not for reading while writing. */
function ChartFold({ title, line, children }: { title: string; line: React.ReactNode; children: React.ReactNode }) {
  return (
    <details className="group rounded-xl border bg-card">
      <summary className="cursor-pointer list-none rounded-xl px-3 py-2.5 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
        <span className="flex items-center justify-between gap-3 font-medium">
          {title}
          <ChevronDownIcon className="size-4 text-muted-foreground transition-transform group-open:rotate-180" aria-hidden />
        </span>
        <span className="mt-0.5 block text-xs text-muted-foreground">{line}</span>
      </summary>
      <div className="px-3 pb-3">{children}</div>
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
    () => toast.warning("2 minutes left. The note submits itself at 0:00."),
  );

  // History and the mental state come first, then risk and the ICD-10 checklist, so the diagnosis and plan come last.
  const groups = template?.sections ?? [];
  const assessment = groups.find((g) => g.group === "Assessment");
  const count = (fields: Field[], values: Record<string, string>) => fields.filter((f) => filled(values[f.key])).length;
  const marks = icd.symptoms ?? {};
  const checklist = template ? [...template.icd10.core, ...template.icd10.other] : [];
  const marked = (m: Mark) => checklist.filter((f) => markOf(marks[f.key]) === m).length;
  const assessed = marked("present") + marked("absent");
  const setMark = (key: string, m: Mark | "") => {
    const next = { ...marks };
    if (m) next[key] = m;
    else delete next[key];
    update({ ...note, icd10: { ...icd, symptoms: next } });
  };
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
        { id: "risk", title: "Risk", done: count(template.risk, risk) + (risk.overall ? 1 : 0), total: template.risk.length + 1 },
        {
          id: "icd10",
          title: "ICD-10 checklist",
          done: filled(icd.code) ? 1 : 0,
          total: 1,
          summary: `${marked("present")} present · ${marked("absent")} absent${filled(icd.code) ? ` · ${icd.code}` : ""}`,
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
        <div className="space-y-5">
          <div className="divide-y rounded-xl border bg-card">
            {template.risk.map((f) => (
              <div key={f.key} className="grid gap-2 px-3 py-2.5 sm:grid-cols-[12rem_minmax(0,1fr)] sm:gap-4">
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
            <legend className="mb-1.5 font-medium">Overall risk</legend>
            <Segmented
              name="risk-overall"
              label="Overall risk"
              value={risk.overall ?? ""}
              options={template.risk_levels.map((l) => ({ value: l, text: capitalise(l) }))}
              onChange={(v) => setRisk("overall", v)}
            />
          </fieldset>
        </div>
      );
    if (current.id === "icd10")
      return (
        <div className="space-y-5">
          <Label className="min-h-9 rounded-lg border bg-card px-3 py-2 font-normal has-data-checked:border-primary/40 has-data-checked:bg-accent">
            <Checkbox
              checked={!!icd.duration_2_weeks}
              onCheckedChange={(on) => update({ ...note, icd10: { ...icd, duration_2_weeks: on } })}
            />
            Symptoms present for at least two weeks
          </Label>
          <SymptomMarks legend="Core symptoms" fields={template.icd10.core} marks={marks} onChange={setMark} />
          <SymptomMarks legend="Other symptoms" fields={template.icd10.other} marks={marks} onChange={setMark} />
          <div className="space-y-1">
            <Label htmlFor="icd10-code">ICD-10 code</Label>
            <Input
              id="icd10-code"
              className="w-40 bg-card font-mono"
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
        <div className="space-y-6">
          {blocks
            .filter(([, block]) => block.length)
            .map(([title, block]) => (
              <section key={title} className="space-y-3">
                <h3 className="caps border-b pb-1.5 text-muted-foreground">{title}</h3>
                {fieldsOf(block)}
              </section>
            ))}
        </div>
      );
    }
    return <div className={cn("grid gap-3", current.id !== "assessment" && "md:grid-cols-2")}>{fieldsOf(fields)}</div>;
  };

  return (
    <>
      <SessionHeader
        c={c}
        stage="note"
        guard="Leave the note? It is saved, but the timer keeps running."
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
                You can&apos;t change it afterwards. Grading starts straight away.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <ul className="divide-y rounded-lg border text-sm">
              {parts.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-3 px-3 py-2">
                  <span>{p.title}</span>
                  <span className={cn("tabular-nums", p.done < p.total && "text-muted-foreground")}>
                    {p.summary ?? `${p.done}/${p.total}`}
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

      <Tabs value={parts[at]?.id ?? part} onValueChange={(v) => setPart(String(v))} className="w-full flex-1 gap-0">
        <div className="sticky top-12 z-20 overflow-x-auto border-b bg-background px-6 py-2.5">
          <h1 className="sr-only">Assessment note</h1>
          <TabsList className="h-auto gap-1 bg-transparent p-0 group-data-horizontal/tabs:h-auto">
            {parts.map((p, i) => (
              <TabsTrigger
                key={p.id}
                value={p.id}
                className="h-9 flex-none gap-2 rounded-lg border-transparent px-2.5 text-muted-foreground transition-[box-shadow,background-color] hover:bg-card/70 hover:text-foreground data-active:bg-card data-active:text-foreground data-active:shadow-xs data-active:ring-1 data-active:ring-primary"
              >
                <span
                  className={cn(
                    "grid size-[18px] shrink-0 place-items-center rounded-full text-2xs tabular-nums",
                    p.done === p.total ? "bg-done text-done-foreground" : "border",
                  )}
                >
                  {p.done === p.total ? <CheckIcon className="size-3" aria-hidden /> : i + 1}
                </span>
                {p.title}
                <span className="text-xs font-normal text-muted-foreground tabular-nums">
                  {p.id === "icd10" ? `${assessed}/${checklist.length}` : `${p.done}/${p.total}`}
                </span>
              </TabsTrigger>
            ))}
          </TabsList>
        </div>

        <div className="grid flex-1 grid-cols-[minmax(0,1fr)] items-start gap-5 px-6 py-5 xl:grid-cols-[minmax(0,1fr)_20rem]">
          <main className="min-w-0 space-y-4">
            {!template ? (
              <p className="text-muted-foreground">Loading…</p>
            ) : (
              <>
                <h2 className="text-lg">{parts[at].title}</h2>
                <TabsContent
                  key={parts[at].id}
                  value={parts[at].id}
                  className="animate-in duration-200 fade-in-0 motion-reduce:animate-none"
                >
                  {body()}
                </TabsContent>
                <div className="flex items-center justify-between gap-3 border-t pt-3">
                  <span className="text-xs text-muted-foreground md:hidden" aria-live="polite">
                    {SAVE_LABEL[autosave.state]}
                  </span>
                  {next ? (
                    <Button size="lg" className="ml-auto" onClick={() => setPart(next.id)}>
                      Next: {next.title}
                      <ChevronRightIcon data-icon="inline-end" aria-hidden />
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
            className="space-y-2 xl:sticky xl:top-30 xl:max-h-[calc(100vh-8.5rem)] xl:overflow-y-auto"
          >
            <section className="space-y-1 rounded-xl border bg-card px-3 py-2.5">
              <h2 className="text-sm">Your notes</h2>
              <p className="whitespace-pre-wrap text-muted-foreground">{note.scratchpad || "None."}</p>
            </section>
            <ChartFold title="Patient" line={`${c.identity.name}, ${c.identity.age} · NHS ${c.identity.nhs_number}`}>
              <PatientDetails c={c} />
            </ChartFold>
            <ChartFold title="Referral" line={referralLine(c.referral)}>
              <ReferralLetter r={c.referral} />
            </ChartFold>
          </aside>
        </div>
      </Tabs>
    </>
  );
}
