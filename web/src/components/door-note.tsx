import Image from "next/image";
import { SessionHeader } from "@/components/app-header";
import { Pill } from "@/components/marks";
import { Details, Section } from "@/components/section";
import { Button } from "@/components/ui/button";
import { API, type Case, type Referral } from "@/lib/api";
import { formatDate } from "@/lib/utils";

const capitalise = (s: string) => s[0].toUpperCase() + s.slice(1);

/** Who the Patient is: portrait, name and the demographics a referral carries. */
export function PatientDetails({ c }: { c: Case }) {
  const p = c.identity;
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-4">
        <span className="relative size-16 shrink-0 overflow-hidden rounded-lg bg-muted">
          {c.portrait && <Image src={API + c.portrait} alt={`Photo of ${p.name}`} fill unoptimized className="object-cover" />}
        </span>
        <div className="min-w-0">
          <p className="font-heading text-md font-semibold">{p.name}</p>
          <p className="text-muted-foreground">
            {p.age} · {p.sex} · born {formatDate(p.date_of_birth)}
          </p>
        </div>
      </div>
      <Details
        className="gap-x-4"
        rows={[
          ["NHS number", <span key="n" className="tabular-nums">{p.nhs_number}</span>],
          ["Occupation", p.occupation],
          ["Address", p.address],
          ["Phone", <span key="p" className="tabular-nums">{p.phone}</span>],
          ["GP", p.gp],
          ["Next of kin", p.next_of_kin],
        ]}
      />
    </div>
  );
}

export function ReferralLetter({ r }: { r: Referral }) {
  return <p className="text-md leading-relaxed whitespace-pre-line">{r.text}</p>;
}

export function referralLine(r: Referral) {
  return `${r.from} · ${formatDate(r.date)}`;
}

export function DoorNote({ c, onContinue }: { c: Case; onContinue: () => void }) {
  const e = c.door_note;
  return (
    <>
      <SessionHeader c={c} stage="door" />
      <main className="mx-auto w-full max-w-5xl px-4 py-8 sm:px-6">
        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
          <div className="space-y-6">
            <div className="space-y-2">
              <p className="text-muted-foreground">Door note · {e.service}</p>
              <h1 className="text-2xl font-semibold tracking-tight text-balance">{e.task}</h1>
              <p className="text-muted-foreground">{e.role}</p>
            </div>
            <dl className="grid grid-cols-2 overflow-hidden rounded-xl border bg-card sm:grid-cols-[auto_auto_minmax(0,1fr)]">
              <div className="space-y-0.5 px-4 py-3">
                <dt className="text-xs text-muted-foreground">Interview</dt>
                <dd className="font-heading text-lg font-semibold tabular-nums">{e.interview_minutes} min</dd>
              </div>
              <div className="space-y-0.5 border-l px-4 py-3">
                <dt className="text-xs text-muted-foreground">Assessment note</dt>
                <dd className="font-heading text-lg font-semibold tabular-nums">{e.note_minutes} min</dd>
              </div>
              <div className="col-span-2 space-y-0.5 border-t px-4 py-3 sm:col-span-1 sm:border-t-0 sm:border-l">
                <dt className="text-xs text-muted-foreground">Setting</dt>
                <dd>{e.mode}</dd>
              </div>
            </dl>
            <Section
              title="Referral letter"
              description={referralLine(c.referral)}
              action={<Pill tone="none">{capitalise(c.referral.urgency)}</Pill>}
            >
              <ReferralLetter r={c.referral} />
            </Section>
          </div>
          <aside className="space-y-4 lg:sticky lg:top-20" aria-label="Patient">
            <Section title="Patient">
              <PatientDetails c={c} />
              <div className="rounded-lg bg-muted px-3.5 py-3">
                <p className="text-xs font-medium text-muted-foreground">On arrival</p>
                <p>{e.appearance}</p>
              </div>
            </Section>
            <Button size="lg" className="h-10 w-full" onClick={onContinue}>
              Continue to camera check
            </Button>
            <p className="text-xs text-muted-foreground">
              The timer starts once the Patient has joined and a 12-second calibration is done.
            </p>
          </aside>
        </div>
      </main>
    </>
  );
}
