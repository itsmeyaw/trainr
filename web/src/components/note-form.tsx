"use client";

import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Countdown, useCountdown } from "@/components/countdown";
import { PatientDetails, ReferralLetter } from "@/components/door-note";
import { Section } from "@/components/section";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { SAVE_LABEL, useAutosave } from "@/hooks/use-autosave";
import { api, type Field, type Note, type NoteTemplate, type SessionDetail } from "@/lib/api";
import { parseUtc } from "@/lib/utils";

function TextField({ id, label, value, onChange }: { id: string; label: string; value?: string; onChange: (v: string) => void }) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Textarea id={id} value={value ?? ""} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}

function Ticks({ legend, fields, ticked, onChange }: {
  legend: string;
  fields: Field[];
  ticked: Record<string, boolean>;
  onChange: (key: string, on: boolean) => void;
}) {
  return (
    <fieldset className="space-y-2">
      <legend className="mb-2 font-medium">{legend}</legend>
      {fields.map((f) => (
        <Label key={f.key} className="font-normal">
          <Checkbox checked={!!ticked[f.key]} onCheckedChange={(on) => onChange(f.key, on)} />
          {f.label}
        </Label>
      ))}
    </fieldset>
  );
}

export function NoteForm({ session, onSubmitted }: { session: SessionDetail; onSubmitted: (s: SessionDetail) => void }) {
  const { id, case: c } = session;
  const [template, setTemplate] = useState<NoteTemplate | null>(null);
  const [note, setNote] = useState<Note>(session.note);
  const [submitting, setSubmitting] = useState(false);
  const save = useCallback((n: Note) => api.putNote(id, n), [id]);
  const autosave = useAutosave(save);

  useEffect(() => {
    api.noteTemplate().then(setTemplate, (e: Error) => toast.error(`Could not load the note form: ${e.message}`));
  }, []);

  const update = (next: Note) => {
    setNote(next);
    autosave.schedule(next);
  };
  const sections = note.sections ?? {};
  const risk = note.risk ?? {};
  const icd = note.icd10 ?? {};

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
    ended ? parseUtc(ended) + c.encounter.note_minutes * 60_000 : null,
    () => void submit(),
    () => toast.warning("Two minutes left. Your note is submitted automatically at 0:00."),
  );

  return (
    <div className="space-y-6">
      <div className="sticky top-0 z-10 -mx-6 flex flex-wrap items-center gap-x-4 gap-y-2 border-b bg-background/95 px-6 py-3 backdrop-blur">
        <h1 className="text-xl font-semibold">Assessment note</h1>
        <Countdown left={left} />
        <span className="text-sm text-muted-foreground" aria-live="polite">
          {SAVE_LABEL[autosave.state]}
        </span>
        <AlertDialog>
          <AlertDialogTrigger render={<Button className="ml-auto" disabled={submitting} />}>Submit note</AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Submit your note?</AlertDialogTitle>
              <AlertDialogDescription>
                You cannot change it afterwards. Grading of your Interview and your note starts straight away.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Keep writing</AlertDialogCancel>
              <AlertDialogAction onClick={() => void submit()} disabled={submitting}>
                Submit note
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <aside
          className="space-y-4 lg:sticky lg:top-20 lg:max-h-[calc(100vh-6rem)] lg:overflow-y-auto"
          aria-label="Chart"
        >
          <Section title="Patient">
            <PatientDetails c={c} />
          </Section>
          <Section title="Referral">
            <ReferralLetter r={c.referral} />
          </Section>
          <Section title="Your consultation notes">
            <p className="whitespace-pre-wrap">{note.scratchpad || "No notes taken."}</p>
          </Section>
        </aside>

        {!template ? (
          <p className="text-muted-foreground">Loading the note form…</p>
        ) : (
          <div className="space-y-6">
            {template.sections.map((s) => (
              <Section key={s.group} title={s.group}>
                {s.fields.map((f) => (
                  <TextField
                    key={f.key}
                    id={`section-${f.key}`}
                    label={f.label}
                    value={sections[f.key]}
                    onChange={(v) => update({ ...note, sections: { ...sections, [f.key]: v } })}
                  />
                ))}
              </Section>
            ))}

            <Section title="Risk assessment">
              <div className="grid gap-4 md:grid-cols-2">
                {template.risk.map((f) => (
                  <TextField
                    key={f.key}
                    id={`risk-${f.key}`}
                    label={f.label}
                    value={risk[f.key]}
                    onChange={(v) => update({ ...note, risk: { ...risk, [f.key]: v } })}
                  />
                ))}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="risk-overall">Overall risk</Label>
                <Select
                  value={risk.overall || null}
                  onValueChange={(v) => update({ ...note, risk: { ...risk, overall: v ?? "" } })}
                  items={template.risk_levels.map((l) => ({ value: l, label: l[0].toUpperCase() + l.slice(1) }))}
                >
                  <SelectTrigger id="risk-overall" className="w-48">
                    <SelectValue placeholder="Choose a rating" />
                  </SelectTrigger>
                  <SelectContent>
                    {template.risk_levels.map((l) => (
                      <SelectItem key={l} value={l}>
                        {l[0].toUpperCase() + l.slice(1)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </Section>

            <Section title="ICD-10 depressive episode checklist">
              <Label className="font-normal">
                <Checkbox
                  checked={!!icd.duration_2_weeks}
                  onCheckedChange={(on) => update({ ...note, icd10: { ...icd, duration_2_weeks: on } })}
                />
                Symptoms present for at least two weeks
              </Label>
              <div className="grid gap-6 md:grid-cols-2">
                <Ticks
                  legend="Core symptoms"
                  fields={template.icd10.core}
                  ticked={icd.symptoms ?? {}}
                  onChange={(k, on) => update({ ...note, icd10: { ...icd, symptoms: { ...icd.symptoms, [k]: on } } })}
                />
                <Ticks
                  legend="Other symptoms"
                  fields={template.icd10.other}
                  ticked={icd.symptoms ?? {}}
                  onChange={(k, on) => update({ ...note, icd10: { ...icd, symptoms: { ...icd.symptoms, [k]: on } } })}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="icd10-code">ICD-10 code</Label>
                <Input
                  id="icd10-code"
                  className="w-48"
                  value={icd.code ?? ""}
                  onChange={(e) => update({ ...note, icd10: { ...icd, code: e.target.value } })}
                />
              </div>
            </Section>
          </div>
        )}
      </div>
    </div>
  );
}
