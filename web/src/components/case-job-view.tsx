"use client";

import { CheckIcon, ChevronRightIcon, ExternalLinkIcon, LoaderCircleIcon, TriangleAlertIcon } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { toast } from "sonner";
import { AppHeader, Page } from "@/components/app-header";
import { Pill, type Tone } from "@/components/marks";
import { Details, Section } from "@/components/section";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { busy, caseJobs, STEPS, type CaseJob, type JobStatus, type Review, type Source } from "@/lib/case-jobs";
import { cn } from "@/lib/utils";

export const JOB_STATUS: Record<JobStatus, [string, Tone]> = {
  queued: ["Queued", "none"],
  running: ["Being made", "mid"],
  review: ["Ready to review", "good"],
  published: ["Published", "good"],
  discarded: ["Discarded", "none"],
  failed: ["Failed", "low"],
};
const usd = (n: number | null | undefined) => `${(n ?? 0).toFixed(2)} USD`;

function Progress({ job }: { job: CaseJob }) {
  const done = STEPS.findIndex(([id]) => id === job.step);
  // verify and repair alternate; "repair" means verify is running again
  const at = job.step === "repair" ? STEPS.findIndex(([id]) => id === "verify") : done + 1;
  return (
    <ol className="space-y-1.5">
      {STEPS.map(([id, label], i) => (
        <li key={id} className="flex items-center gap-2">
          {i < at ? (
            <CheckIcon className="size-4 text-done-foreground" aria-hidden />
          ) : i === at && busy(job.status) ? (
            <LoaderCircleIcon className="size-4 animate-spin text-primary" aria-hidden />
          ) : (
            <span className="size-4" aria-hidden />
          )}
          <span className={cn(i > at && "text-muted-foreground")}>{label}</span>
          {id === "verify" && job.step === "repair" && <span className="text-xs text-muted-foreground">(after a rewrite)</span>}
        </li>
      ))}
    </ol>
  );
}

function Quotes({ sources }: { sources: Source[] }) {
  if (!sources.length) return null;
  return (
    <ul className="mt-1 space-y-1">
      {sources.map((s, i) => (
        <li key={i} className="border-l-2 pl-2 text-sm text-muted-foreground">
          “{s.quote}”{" "}
          <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 whitespace-nowrap text-primary hover:underline">
            {s.doc}
            {s.section ? `, ${s.section}` : ""}
            <ExternalLinkIcon className="size-3" aria-hidden />
          </a>
        </li>
      ))}
    </ul>
  );
}

function ReviewView({ r }: { r: Review }) {
  const reh = r.rehearsal;
  return (
    <div className="space-y-4">
      <Section title={`${r.identity.name}, ${r.identity.age}`} description={r.title}>
        <Details
          rows={[
            ["Diagnosis", `${r.icd10.expected_code} ${r.icd10.expected_label}`],
            ["Why", r.icd10.why],
            ["Overall risk accepted", r.risk.overall.join(" or ")],
            ["Presenting complaint", r.presenting_complaint],
            ["Seen", `${r.door_note.service}. ${r.door_note.mode}`],
            ["Age and sex", <span key="d">{r.demographics.text}<Quotes sources={r.demographics.sources} /></span>],
          ]}
        />
        <Alert>
          <TriangleAlertIcon aria-hidden />
          <AlertTitle>Not reviewed by a clinician</AlertTitle>
          <AlertDescription>{r.rules_note}</AlertDescription>
        </Alert>
      </Section>

      {!!r.assumptions.length && (
        <Section title="Chosen for you" description="The description did not say these; check they fit what you meant.">
          <ul className="list-disc space-y-1 pl-5">
            {r.assumptions.map((a) => <li key={a}>{a}</li>)}
          </ul>
        </Section>
      )}

      <Section title="Facts" description="What the patient knows and will say when asked. Clinical facts carry the quotes they rest on.">
        <ul className="-mx-4 -mb-4 divide-y border-t">
          {r.facts.map((f) => (
            <li key={f.id} className="px-4 py-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium tabular-nums">{f.id}</span>
                {f.red_flag && <Pill tone="low">Red flag</Pill>}
                {f.negative && <Pill tone="none">Absent</Pill>}
                {!f.negative && !f.sources.length && f.topics[0] !== "identity_check" && <Pill tone="none">Invented life detail</Pill>}
                <span className="text-xs text-muted-foreground">{f.topics.join(", ")}</span>
              </div>
              <p>{f.text}</p>
              {f.words && <p className="text-sm italic">Says: {f.words}</p>}
              <Quotes sources={f.sources} />
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Differential diagnoses">
        <ul className="space-y-2">
          {r.differentials.map((d) => (
            <li key={d.text}>
              {d.text}
              <Quotes sources={d.sources} />
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Who the patient is">
        <p>{r.character}</p>
        <p className="text-muted-foreground">{r.speech}</p>
        <ul className="space-y-1">
          {r.cues.map((c) => (
            <li key={c.id}>
              <span className="caps mr-2 text-muted-foreground">{c.type}</span>“{c.patient_line}”
            </li>
          ))}
        </ul>
      </Section>

      {reh && (
        <Section
          title="Test interview"
          description={`Scripted questions to the patient as it will play. Realism ${reh.realism} of 5; median reply ${reh.median_words} words; ${reh.contradictions} contradictions, ${reh.inventions} invented health facts, ${reh.volunteered} replies that told more than was asked.`}
        >
          <p>{reh.summary}</p>
          <ol className="-mx-4 -mb-4 divide-y border-t">
            {reh.turns.map((t) => (
              <li key={t.turn} className="space-y-0.5 px-4 py-2">
                <p className="text-muted-foreground">{t.student}</p>
                <p>{t.patient}</p>
                {(t.contradicts || t.invents || t.volunteers) && (
                  <p className="flex flex-wrap items-center gap-2 text-sm">
                    {t.contradicts && <Pill tone="low">Contradicts</Pill>}
                    {t.invents && <Pill tone="low">Invents</Pill>}
                    {t.volunteers && <Pill tone="mid">Volunteers</Pill>}
                    <span className="text-muted-foreground">{t.note}</span>
                  </p>
                )}
              </li>
            ))}
          </ol>
        </Section>
      )}

      {!!r.dropped.length && (
        <Section title="Dropped" description="Parts the sources did not support. They are not in the case.">
          <ul className="space-y-1">
            {r.dropped.map((d, i) => (
              <li key={i}>
                <span className="font-medium">{d.ref}</span>: {d.problem}
              </li>
            ))}
          </ul>
        </Section>
      )}

      <p className="text-sm text-muted-foreground">
        Sources: {r.licenses.join("; ")}. For non-commercial training use. Cost {usd(r.cost_usd)}.
      </p>
    </div>
  );
}

export function CaseJobView({ id }: { id: string }) {
  const router = useRouter();
  const [job, setJob] = useState<CaseJob | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [acting, startTransition] = useTransition();

  useEffect(() => {
    // poll every 3 s while the job is queued or running
    let stop = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async () => {
      try {
        const j = await caseJobs.get(id);
        if (stop) return;
        setJob(j);
        if (busy(j.status)) timer = setTimeout(tick, 3000);
      } catch (e) {
        if (!stop) setError((e as Error).message);
      }
    };
    tick();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [id]);

  const act = (fn: () => Promise<CaseJob>, go?: (j: CaseJob) => string) =>
    startTransition(async () => {
      try {
        const j = await fn();
        if (go) router.push(go(j));
        else setJob(j);
      } catch (e) {
        toast.error((e as Error).message);
      }
    });

  const [label, tone] = job ? JOB_STATUS[job.status] : ["", "none" as Tone];
  return (
    <>
      <AppHeader tab="generate" />
      <Page className="space-y-4">
        {error && (
          <Alert variant="destructive">
            <TriangleAlertIcon aria-hidden />
            <AlertTitle>Could not load this case job</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        {job && (
          <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
            <div className="space-y-4">
              {job.review ? (
                <ReviewView r={job.review} />
              ) : job.status === "failed" ? (
                <Alert variant="destructive">
                  <TriangleAlertIcon aria-hidden />
                  <AlertTitle>No case was made</AlertTitle>
                  <AlertDescription>{job.error}</AlertDescription>
                </Alert>
              ) : (
                <Section title="Making the case" description="This takes several minutes. You can leave this page and come back.">
                  <Progress job={job} />
                </Section>
              )}
            </div>
            <Section className="lg:sticky lg:top-17" title="Case job" action={<Pill tone={tone}>{label}</Pill>}>
              <p className="whitespace-pre-wrap">{job.description}</p>
              <p className="text-sm text-muted-foreground tabular-nums">Spent {usd(job.cost)}</p>
              <div className="flex flex-wrap gap-2">
                {job.status === "review" && (
                  <Button onClick={() => act(() => caseJobs.publish(id))} disabled={acting}>
                    Publish
                  </Button>
                )}
                {(job.status === "review" || job.status === "failed") && (
                  <Button variant="outline" onClick={() => act(() => caseJobs.discard(id))} disabled={acting}>
                    Discard
                  </Button>
                )}
                {!busy(job.status) && (
                  <Button variant="outline" onClick={() => act(() => caseJobs.regenerate(id), (j) => `/cases/jobs/${j.id}`)} disabled={acting}>
                    Make again
                  </Button>
                )}
                {job.status === "published" && (
                  <Link href="/" className={buttonVariants()}>
                    Go to cases
                    <ChevronRightIcon data-icon="inline-end" aria-hidden />
                  </Link>
                )}
              </div>
            </Section>
          </div>
        )}
      </Page>
    </>
  );
}
