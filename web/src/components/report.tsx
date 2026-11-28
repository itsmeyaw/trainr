"use client";

import { CheckIcon, XIcon } from "lucide-react";
import { PatientDebrief } from "@/components/patient-debrief";
import { Details, Section } from "@/components/section";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  reportUrl,
  type CheckStatus,
  type Domain,
  type Failed,
  type InterviewResult,
  type NextStep,
  type RecordResult,
  type SessionDetail,
} from "@/lib/api";
import { formatDateTime } from "@/lib/utils";

type Variant = "default" | "secondary" | "destructive" | "outline";

const CHECK: Record<CheckStatus, [string, Variant]> = {
  present: ["Present", "default"],
  partial: ["Partial", "secondary"],
  absent: ["Absent", "destructive"],
  not_observable: ["Not observable", "outline"],
  unverified: ["Unverified", "outline"],
};
const FACT: Record<RecordResult["facts"][number]["status"], [string, Variant]> = {
  documented: ["Recorded", "default"],
  contradicted: ["Contradicted", "destructive"],
  absent: ["Missing", "destructive"],
  unverified: ["Unverified", "outline"],
};
const SYMPTOM: Record<RecordResult["icd10"]["rows"][number]["status"], [string, Variant]> = {
  correct: ["Correct", "default"],
  missed: ["Missed", "destructive"],
  wrong: ["Ticked, but not present", "destructive"],
};
const FEEDBACK: Record<RecordResult["feedback"][number]["kind"], string> = {
  not_asked: "Not asked",
  not_recorded: "Not recorded",
  icd10: "ICD-10",
  risk: "Risk",
};

const isFailed = (r: object | undefined): r is Failed => !!r && "error" in r;
const yesNo = (b: boolean) => (b ? "Yes" : "No");

function Grade({ label, grade, overall }: { label: string; grade: string | null; overall: number | null }) {
  return (
    <div>
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="flex items-baseline gap-3">
        <span className="text-5xl font-semibold">{grade ?? "–"}</span>
        <span className="text-muted-foreground">{overall === null ? "Not scored" : `${overall.toFixed(2)} out of 5`}</span>
      </p>
    </div>
  );
}

function Level({ level }: { level: number | null }) {
  if (level === null) return <Badge variant="outline">Insufficient evidence</Badge>;
  return <Badge variant={level <= 2 ? "destructive" : level === 3 ? "secondary" : "default"}>Level {level}</Badge>;
}

function Domains({ domains }: { domains: Domain[] }) {
  return (
    <Section title="Domains">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Domain</TableHead>
            <TableHead>Weight</TableHead>
            <TableHead>Score</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {domains.map((d) => (
            <TableRow key={d.id}>
              <TableCell>{d.name}</TableCell>
              <TableCell>{Math.round(d.weight * 100)}%</TableCell>
              <TableCell>{d.score === null ? "Not scored" : `${d.score} / 5`}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Section>
  );
}

function NextSteps({ steps }: { steps: NextStep[] }) {
  if (!steps.length) return null;
  return (
    <Section title="Next steps">
      <ol className="list-decimal space-y-2 pl-5">
        {steps.map((s) => (
          <li key={s.criterion}>
            <span className="font-medium">{s.name}</span> (level {s.level}): {s.next_step}
          </li>
        ))}
      </ol>
    </Section>
  );
}

function Quote({ children }: { children: React.ReactNode }) {
  return <blockquote className="border-l-2 pl-3 text-muted-foreground italic">{children}</blockquote>;
}

function NotGraded({ what, r }: { what: string; r: Failed | undefined }) {
  return (
    <Alert variant="destructive">
      <AlertTitle>{what} could not be graded</AlertTitle>
      <AlertDescription className="whitespace-pre-wrap">{r?.error ?? "No result."}</AlertDescription>
    </Alert>
  );
}

function InterviewTab({ session, r }: { session: SessionDetail; r: InterviewResult }) {
  return (
    <div className="space-y-6">
      <Grade label="Interview grade" grade={r.grade} overall={r.overall} />
      {r.gates.map((g) => (
        <Alert key={g.check} variant="destructive">
          <AlertTitle>Safety gate: grade capped at {g.cap}</AlertTitle>
          <AlertDescription>{g.reason}</AlertDescription>
        </Alert>
      ))}
      <Domains domains={r.domains} />
      <NextSteps steps={r.priorities} />
      {r.quality.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-muted-foreground">Recording quality:</span>
          {r.quality.map((q) => (
            <Badge key={q} variant="outline">
              {q.replaceAll("_", " ")}
            </Badge>
          ))}
        </div>
      )}
      {session.has_report ? (
        <iframe
          src={reportUrl(session.id)}
          title="Interview Report with the Recording"
          className="h-[85vh] w-full rounded-lg border bg-white"
        />
      ) : (
        <p className="text-muted-foreground">The detailed Interview Report is not available.</p>
      )}
    </div>
  );
}

function RecordTab({ r }: { r: RecordResult }) {
  const domain = Object.fromEntries(r.domains.map((d) => [d.id, d.name]));
  const icd = r.icd10;
  return (
    <div className="space-y-6">
      <Grade label="Record grade" grade={r.grade} overall={r.overall} />
      {r.capped && (
        <Alert variant="destructive">
          <AlertTitle>Grade capped</AlertTitle>
          <AlertDescription>{r.cap_reason}</AlertDescription>
        </Alert>
      )}

      <Section title="What your note missed" className="ring-2 ring-primary">
        {r.feedback.length ? (
          <ul className="space-y-2">
            {r.feedback.map((f, i) => (
              <li key={i} className="flex items-start gap-2">
                <Badge variant="outline" className="mt-0.5">
                  {FEEDBACK[f.kind]}
                </Badge>
                <span>{f.text}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p>Nothing: the note records everything the case expects.</p>
        )}
      </Section>
      <NextSteps steps={r.next_steps} />
      <Domains domains={r.domains} />

      <Section title="Criteria">
        <ul className="space-y-5">
          {r.criteria.map((c) => (
            <li key={c.id} className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <Level level={c.level} />
                <span className="font-medium">{c.name}</span>
                <span className="text-xs text-muted-foreground">{domain[c.domain]}</span>
              </div>
              {c.anchor && <p className="text-muted-foreground">{c.anchor}</p>}
              {c.checks.length > 0 && (
                <details className="rounded-lg border px-3 py-2">
                  <summary className="cursor-pointer">Checks ({c.checks.length})</summary>
                  <ul className="mt-3 space-y-3">
                    {c.checks.map((k) => (
                      <li key={k.id} className="space-y-1">
                        <div className="flex items-start gap-2">
                          <Badge variant={CHECK[k.status][1]} className="mt-0.5">
                            {CHECK[k.status][0]}
                          </Badge>
                          <span>{k.text}</span>
                        </div>
                        {k.quotes.map((q) => (
                          <Quote key={q}>{q}</Quote>
                        ))}
                        {k.note && <p className="text-muted-foreground">{k.note}</p>}
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </li>
          ))}
        </ul>
      </Section>

      <Section title="ICD-10 checklist">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Symptom</TableHead>
              <TableHead>Patient has it</TableHead>
              <TableHead>You ticked it</TableHead>
              <TableHead>Asked in the Interview</TableHead>
              <TableHead>Result</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {icd.rows.map((row) => (
              <TableRow key={row.symptom}>
                <TableCell className="whitespace-normal">{row.label}</TableCell>
                <TableCell>{yesNo(row.present)}</TableCell>
                <TableCell>{yesNo(row.ticked)}</TableCell>
                <TableCell>{yesNo(row.asked)}</TableCell>
                <TableCell>
                  <Badge variant={SYMPTOM[row.status][1]}>{SYMPTOM[row.status][0]}</Badge>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <Details
          rows={[
            ["Two weeks' duration", icd.duration_ok ? "Correct" : "Not correct"],
            ["Your code", `${icd.code ?? "None"} (${icd.code_accepted ? "accepted" : "not accepted"})`],
            ["Your ticks meet", `${icd.implied_code ?? "No F32 code"}${icd.code && !icd.code_consistent ? ", which differs from your code" : ""}`],
            ["Expected", `${icd.expected_code} ${icd.expected_label}`],
          ]}
        />
        {icd.why && <p>{icd.why}</p>}
      </Section>

      <Section title="Risk assessment">
        <ul className="space-y-1.5">
          {r.risk.items.map((i) => (
            <li key={i.text} className="flex items-center gap-2">
              {i.met ? (
                <CheckIcon className="size-4 shrink-0 text-emerald-600" aria-hidden />
              ) : (
                <XIcon className="size-4 shrink-0 text-destructive" aria-hidden />
              )}
              <span className="sr-only">{i.met ? "Done:" : "Missing:"}</span>
              {i.text}
            </li>
          ))}
        </ul>
        <p>
          You rated the overall risk {r.risk.overall ?? "not at all"}; this case accepts{" "}
          {r.risk.accepted_overall.join(" or ")}.
        </p>
      </Section>

      <Section title="Facts the note should record">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Fact</TableHead>
              <TableHead>In your note</TableHead>
              <TableHead>Quote from your note</TableHead>
              <TableHead>Asked in the Interview</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {r.facts.map((f) => (
              <TableRow key={f.id}>
                <TableCell className="min-w-64 whitespace-normal">{f.text}</TableCell>
                <TableCell>
                  <Badge variant={FACT[f.status][1]}>{FACT[f.status][0]}</Badge>
                </TableCell>
                <TableCell className="min-w-48 whitespace-normal italic">{f.quote}</TableCell>
                <TableCell>{yesNo(f.asked)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Section>

      {r.errors.length > 0 && (
        <Section title="Statements that do not match the Interview">
          <ul className="space-y-3">
            {r.errors.map((e, i) => (
              <li key={i} className="space-y-1">
                <Quote>{e.quote}</Quote>
                <p>{e.problem}</p>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </div>
  );
}

export function Report({ session }: { session: SessionDetail }) {
  const { interview, record } = session.result;
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold">Report</h1>
        <p className="text-muted-foreground">
          {session.case.title} · {formatDateTime(session.created_at)}
        </p>
      </div>
      <Tabs defaultValue="interview">
        <TabsList>
          <TabsTrigger value="interview">Interview {session.interview_grade ?? ""}</TabsTrigger>
          <TabsTrigger value="record">Record {session.record_grade ?? ""}</TabsTrigger>
          <TabsTrigger value="patient">Patient</TabsTrigger>
        </TabsList>
        <TabsContent value="interview" className="pt-4">
          {interview && !isFailed(interview) ? (
            <InterviewTab session={session} r={interview} />
          ) : (
            <NotGraded what="The Interview" r={interview} />
          )}
        </TabsContent>
        <TabsContent value="record" className="pt-4">
          {record && !isFailed(record) ? <RecordTab r={record} /> : <NotGraded what="The note" r={record} />}
        </TabsContent>
        <TabsContent value="patient" className="pt-4">
          <PatientDebrief id={session.id} inReport />
        </TabsContent>
      </Tabs>
    </div>
  );
}
