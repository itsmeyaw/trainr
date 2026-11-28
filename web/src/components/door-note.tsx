import Image from "next/image";
import { Details, Section } from "@/components/section";
import { Button } from "@/components/ui/button";
import { API, type Case, type Referral } from "@/lib/api";
import { formatDate } from "@/lib/utils";

export function PatientDetails({ c }: { c: Case }) {
  const p = c.identity;
  return (
    <Details
      rows={[
        ["Name", p.name],
        ["Date of birth", `${formatDate(p.date_of_birth)} (${p.age} years)`],
        ["Sex", p.sex],
        ["NHS number", p.nhs_number],
        ["Address", p.address],
        ["Phone", p.phone],
        ["GP", p.gp],
        ["Next of kin", p.next_of_kin],
        ["Occupation", p.occupation],
      ]}
    />
  );
}

export function ReferralLetter({ r }: { r: Referral }) {
  return (
    <div className="space-y-3">
      <Details
        rows={[
          ["From", r.from],
          ["Date", formatDate(r.date)],
          ["Urgency", r.urgency],
        ]}
      />
      <p className="whitespace-pre-line">{r.text}</p>
    </div>
  );
}

export function DoorNote({ c, onContinue }: { c: Case; onContinue: () => void }) {
  const e = c.encounter;
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="space-y-1">
        <p className="text-sm text-muted-foreground">Door note</p>
        <h1 className="text-2xl font-semibold">{e.service}</h1>
      </div>
      <Section title="Your task">
        <p>{e.role}</p>
        <p className="font-medium">{e.task}</p>
        <Details
          rows={[
            ["Setting", e.mode],
            ["Timing", `${e.interview_minutes} minutes for the Interview, then ${e.note_minutes} minutes to write your note`],
          ]}
        />
      </Section>
      <Section title="Patient">
        <div className="flex flex-wrap items-start gap-6">
          {c.portrait && (
            <div className="relative size-32 shrink-0 overflow-hidden rounded-lg bg-muted">
              <Image src={API + c.portrait} alt={`Photo of ${c.identity.name}`} fill unoptimized className="object-cover" />
            </div>
          )}
          <PatientDetails c={c} />
        </div>
      </Section>
      <Section title="Referral letter">
        <ReferralLetter r={c.referral} />
      </Section>
      <Section title="On arrival">
        <p>{e.appearance}</p>
      </Section>
      <Button size="lg" onClick={onContinue}>
        Continue to camera check
      </Button>
    </div>
  );
}
