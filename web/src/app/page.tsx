"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { toast } from "sonner";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, mySessions, type Case, type SessionSummary, type Status } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";

const STATUS: Record<Status, { label: string; variant: "default" | "secondary" | "destructive" | "outline" }> = {
  created: { label: "Not started", variant: "outline" },
  interview: { label: "Interview", variant: "secondary" },
  note: { label: "Writing note", variant: "secondary" },
  submitted: { label: "Waiting for grading", variant: "secondary" },
  grading: { label: "Grading", variant: "secondary" },
  done: { label: "Report ready", variant: "default" },
  failed: { label: "Grading failed", variant: "destructive" },
};

export default function Home() {
  const router = useRouter();
  const [cases, setCases] = useState<Case[] | null>(null);
  const [sessions, setSessions] = useState<SessionSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [starting, startTransition] = useTransition();

  useEffect(() => {
    // a Session that no longer exists (e.g. after the database was reset) just drops out of the list
    const mine = Promise.all(mySessions().map((id) => api.session(id).catch(() => null)));
    Promise.all([api.cases(), mine]).then(
      ([c, s]) => {
        setCases(c);
        setSessions(s.filter((x) => x !== null));
      },
      (e: Error) => setError(e.message),
    );
  }, []);

  const start = (caseId: string) =>
    startTransition(async () => {
      try {
        const s = await api.createSession(caseId);
        router.push(`/sessions/${s.id}`);
      } catch (e) {
        toast.error((e as Error).message);
      }
    });

  const title = (id: string) => cases?.find((c) => c.id === id)?.title ?? id;

  return (
    <div className="space-y-10">
      <section className="space-y-4">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold">Practise a psychiatric consultation</h1>
          <p className="text-muted-foreground">
            A timed video Interview with a simulated Patient, then a timed assessment note. You get a Report on both.
          </p>
        </div>
        {error && (
          <Alert variant="destructive">
            <AlertTitle>Could not reach the trainr server</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
        {!cases && !error && <p className="text-muted-foreground">Loading…</p>}
        <div className="grid gap-4 md:grid-cols-2">
          {cases?.map((c) => (
            <Card key={c.id}>
              <CardHeader>
                <CardTitle>
                  <h2>{c.title}</h2>
                </CardTitle>
                <CardDescription>
                  {c.identity.name}, {c.identity.age} · Interview {c.door_note.interview_minutes} min, note{" "}
                  {c.door_note.note_minutes} min
                </CardDescription>
              </CardHeader>
              <CardContent>
                <p className="line-clamp-3">{c.referral.text}</p>
              </CardContent>
              <CardFooter>
                <Button onClick={() => start(c.id)} disabled={starting}>
                  Start consultation
                </Button>
              </CardFooter>
            </Card>
          ))}
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="text-xl font-semibold">Your Sessions in this browser</h2>
        {sessions?.length === 0 && <p className="text-muted-foreground">No Sessions yet.</p>}
        {!!sessions?.length && (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Date</TableHead>
                <TableHead>Case</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Interview grade</TableHead>
                <TableHead>Record grade</TableHead>
                <TableHead>
                  <span className="sr-only">Link</span>
                </TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {sessions.map((s) => (
                <TableRow key={s.id}>
                  <TableCell>{formatDateTime(s.created_at)}</TableCell>
                  <TableCell>{title(s.case_id)}</TableCell>
                  <TableCell>
                    <Badge variant={STATUS[s.status].variant}>{STATUS[s.status].label}</Badge>
                  </TableCell>
                  <TableCell>{s.interview_grade ?? "–"}</TableCell>
                  <TableCell>{s.record_grade ?? "–"}</TableCell>
                  <TableCell>
                    <Link href={`/sessions/${s.id}`} className="underline underline-offset-4">
                      Open<span className="sr-only"> the Session from {formatDateTime(s.created_at)}</span>
                    </Link>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </section>
    </div>
  );
}
