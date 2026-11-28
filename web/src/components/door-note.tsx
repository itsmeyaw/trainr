import { ChevronRightIcon, MarsIcon, VenusIcon } from "lucide-react";
import Image from "next/image";
import { Page, SessionHeader } from "@/components/app-header";
import { Pill } from "@/components/marks";
import { Details } from "@/components/section";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { API, type Case, type Referral } from "@/lib/api";
import { formatDate } from "@/lib/utils";

const capitalise = (s: string) => s[0].toUpperCase() + s.slice(1);
const SEX: Record<string, typeof MarsIcon> = { male: MarsIcon, female: VenusIcon };

/** Who the Patient is: portrait, name with a sex symbol, and the demographics a referral carries. */
export function PatientDetails({ c, heading: H = "p" }: { c: Case; heading?: "h1" | "p" }) {
  const p = c.identity;
  const Sex = SEX[p.sex];
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <span className="relative size-14 shrink-0 overflow-hidden rounded-lg bg-muted">
          {c.portrait && <Image src={API + c.portrait} alt={`Photo of ${p.name}`} fill unoptimized className="object-cover" />}
        </span>
        <div className="min-w-0">
          <H className="flex items-center gap-1.5 font-heading text-base font-medium tracking-tight">
            {p.name}
            {Sex ? (
              <span title={capitalise(p.sex)} className="text-muted-foreground">
                <Sex className="size-4" aria-hidden />
                <span className="sr-only">, {p.sex}</span>
              </span>
            ) : (
              <span className="text-sm font-normal text-muted-foreground">{p.sex}</span>
            )}
          </H>
          <p className="text-muted-foreground tabular-nums">
            {p.age} · born {formatDate(p.date_of_birth)}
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
  return <p className="leading-relaxed whitespace-pre-line">{r.text}</p>;
}

export function referralLine(r: Referral) {
  return (
    <>
      {r.from} · <span className="whitespace-nowrap">{formatDate(r.date)}</span>
    </>
  );
}

export function DoorNote({ c, onContinue }: { c: Case; onContinue: () => void }) {
  const e = c.door_note;
  return (
    <>
      <SessionHeader c={c} stage="door" />
      <Page className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Card className="gap-0 py-0">
          <div className="p-4">
            <PatientDetails c={c} heading="h1" />
          </div>
          <dl className="grid grid-cols-2 border-t">
            <div className="px-4 py-2.5">
              <dt className="caps text-muted-foreground">Interview</dt>
              <dd className="text-md font-medium tabular-nums">{e.interview_minutes} min</dd>
            </div>
            <div className="border-l px-4 py-2.5">
              <dt className="caps text-muted-foreground">Assessment note</dt>
              <dd className="text-md font-medium tabular-nums">{e.note_minutes} min</dd>
            </div>
          </dl>
        </Card>
        <div className="space-y-3">
          <Card className="gap-2 px-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-md">Referral</h2>
                <p className="text-muted-foreground">{referralLine(c.referral)}</p>
              </div>
              <Pill tone="none">{capitalise(c.referral.urgency)}</Pill>
            </div>
            <ReferralLetter r={c.referral} />
          </Card>
          <div className="flex justify-end">
            <Button size="lg" onClick={onContinue}>
              Continue to camera check
              <ChevronRightIcon data-icon="inline-end" aria-hidden />
            </Button>
          </div>
        </div>
      </Page>
    </>
  );
}
