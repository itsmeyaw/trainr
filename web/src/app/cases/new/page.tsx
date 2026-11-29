"use client";

import { ChevronRightIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { toast } from "sonner";
import { AppHeader, Page } from "@/components/app-header";
import { JOB_STATUS } from "@/components/case-job-view";
import { Pill } from "@/components/marks";
import { Section } from "@/components/section";
import { Segmented } from "@/components/segmented";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { caseJobs, type CaseJob } from "@/lib/case-jobs";
import { cn, formatDateTime } from "@/lib/utils";

const MIN = 20; // the server's shortest description
const ANY = { value: "", text: "Any" };
const SEVERITY = [ANY, { value: "mild", text: "Mild" }, { value: "moderate", text: "Moderate" }, { value: "severe", text: "Severe" }];
const SEX = [ANY, { value: "female", text: "Female" }, { value: "male", text: "Male" }];
const THOUGHTS = [
  ANY,
  { value: "none", text: "None" },
  { value: "passive", text: "Wishes to be dead" },
  { value: "active", text: "Thinks of suicide" },
];
const SAY: Record<string, string> = {
  none: "no thoughts of death or suicide",
  passive: "passing wishes to be dead or not wake up, with no plan",
  active: "thoughts of ending their life",
};

type Settings = { severity: string; age: string; sex: string; thoughts: string; trigger: string; manner: string; more: string };
const EMPTY: Settings = { severity: "", age: "", sex: "", thoughts: "", trigger: "", manner: "", more: "" };
const EXAMPLE: Settings = {
  severity: "moderate",
  age: "52",
  sex: "male",
  thoughts: "passive",
  trigger: "his wife moved out three months ago",
  manner: "downplays everything and makes dry jokes",
  more: "A secondary school teacher who sleeps badly.",
};

/** The settings as the one description the generator reads; what is left out it chooses itself. */
function brief(s: Settings) {
  return [
    s.severity && `Severity: ${s.severity} first depressive episode.`,
    s.age && `Age: ${s.age}.`,
    s.sex && `Sex: ${s.sex}.`,
    s.thoughts && `Suicidal thoughts: ${SAY[s.thoughts]}.`,
    s.trigger.trim() && `What brought it on: ${s.trigger.trim()}.`,
    s.manner.trim() && `How they come across and talk: ${s.manner.trim()}.`,
    s.more.trim(),
  ]
    .filter(Boolean)
    .join(" ");
}

function Field({ label, htmlFor, children }: { label: string; htmlFor?: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1.5 sm:grid-cols-[10rem_minmax(0,1fr)] sm:items-center sm:gap-4">
      {htmlFor ? <Label htmlFor={htmlFor}>{label}</Label> : <span className="text-sm font-medium">{label}</span>}
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export default function NewCase() {
  const router = useRouter();
  const [s, setS] = useState<Settings>(EMPTY);
  const [jobs, setJobs] = useState<CaseJob[] | null>(null);
  const [sending, startTransition] = useTransition();
  const set = (k: keyof Settings) => (v: string) => setS((old) => ({ ...old, [k]: v }));
  const description = brief(s);

  useEffect(() => {
    caseJobs.list().then(setJobs, (e: Error) => toast.error(e.message));
  }, []);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    startTransition(async () => {
      try {
        const j = await caseJobs.create(description);
        router.push(`/cases/jobs/${j.id}`);
      } catch (err) {
        toast.error((err as Error).message);
      }
    });
  };

  return (
    <>
      <AppHeader tab="generate" />
      <Page className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Section
          title="Generate a patient"
          description="Set what matters to you and leave the rest on Any. The generator fixes the diagnosis from the ICD-10 rules, writes the patient from clinical sources and checks every clinical fact against a quote."
        >
          <form onSubmit={submit} className="space-y-4">
            <Field label="Severity">
              <Segmented name="severity" label="Severity" value={s.severity} options={SEVERITY} onChange={set("severity")} />
            </Field>
            <Field label="Sex">
              <Segmented name="sex" label="Sex" value={s.sex} options={SEX} onChange={set("sex")} />
            </Field>
            <Field label="Age" htmlFor="age">
              <Input
                id="age"
                type="number"
                inputMode="numeric"
                min={18}
                max={95}
                placeholder="Any"
                value={s.age}
                onChange={(e) => set("age")(e.target.value)}
                className="w-24"
              />
            </Field>
            <Field label="Suicidal thoughts">
              <Segmented name="thoughts" label="Suicidal thoughts" value={s.thoughts} options={THOUGHTS} onChange={set("thoughts")} />
            </Field>
            <Field label="What brought it on" htmlFor="trigger">
              <Input
                id="trigger"
                placeholder="e.g. lost his job in the spring"
                maxLength={200}
                value={s.trigger}
                onChange={(e) => set("trigger")(e.target.value)}
              />
            </Field>
            <Field label="How they talk" htmlFor="manner">
              <Input
                id="manner"
                placeholder="e.g. quiet, answers in few words"
                maxLength={200}
                value={s.manner}
                onChange={(e) => set("manner")(e.target.value)}
              />
            </Field>
            <Field label="Anything else" htmlFor="more">
              <Textarea
                id="more"
                placeholder="Job, family, drinking, how they came to be seen…"
                maxLength={1200}
                value={s.more}
                onChange={(e) => set("more")(e.target.value)}
                className="min-h-24"
              />
            </Field>

            <p className="text-sm text-muted-foreground">
              So far only a first depressive episode in an adult (ICD-10 F32.0 to F32.2). Whatever you leave on Any is chosen and
              listed for you to check. Making one takes about five minutes and costs about a dollar.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <Button type="submit" disabled={sending || description.length < MIN}>
                Generate
                <ChevronRightIcon data-icon="inline-end" aria-hidden />
              </Button>
              <Button type="button" variant="ghost" onClick={() => setS(description ? EMPTY : EXAMPLE)}>
                {description ? "Clear" : "Use the example"}
              </Button>
            </div>
          </form>
        </Section>

        <Section title="Generated patients">
          {!jobs && <p className="text-muted-foreground">Loading…</p>}
          {jobs?.length === 0 && <p className="text-muted-foreground">None yet.</p>}
          <ul className="-mx-4 -mb-4 divide-y border-t">
            {jobs?.map((j) => {
              const [label, tone] = JOB_STATUS[j.status];
              return (
                <li key={j.id}>
                  <Link
                    href={`/cases/jobs/${j.id}`}
                    className={cn(
                      "flex items-start gap-3 px-4 py-3 outline-none hover:bg-muted/50 focus-visible:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring/50 focus-visible:ring-inset",
                    )}
                  >
                    <span className="min-w-0 flex-1">
                      <span className="line-clamp-2">{j.description}</span>
                      <span className="block text-xs text-muted-foreground tabular-nums">{formatDateTime(j.created_at)}</span>
                    </span>
                    <Pill tone={tone}>{label}</Pill>
                  </Link>
                </li>
              );
            })}
          </ul>
        </Section>
      </Page>
    </>
  );
}
