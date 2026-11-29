// Case jobs: generate a Case from a description (server/trainr_server/casegen/api.py).
import { call, type DoorNote, type Identity, type Referral } from "@/lib/api";

export type JobStatus = "queued" | "running" | "review" | "published" | "discarded" | "failed";

export type Source = { passage_id: string; quote: string; doc?: string; section?: string; url?: string; license?: string };
export type ReviewFact = {
  id: string;
  topics: string[];
  text: string;
  words?: string;
  negative: boolean;
  red_flag: boolean;
  sources: Source[];
};
export type RehearsalTurn = {
  turn: number;
  student: string;
  patient: string;
  words: number;
  openness: number;
  cue: string | null;
  contradicts: boolean;
  invents: boolean;
  volunteers: boolean;
  note: string;
};
export type Review = {
  id: string;
  title: string;
  identity: Identity;
  door_note: DoorNote;
  referral: Referral;
  presenting_complaint: string;
  character: string;
  speech: string;
  icd10: { expected_code: string; expected_label: string; why: string; present: string[]; absent: string[] };
  risk: { overall: string[]; thoughts: string };
  facts: ReviewFact[];
  cues: { id: string; type: string; patient_line: string }[];
  differentials: { text: string; sources: Source[] }[];
  demographics: { text: string; sources: Source[] };
  assumptions: string[];
  dropped: { ref: string; problem: string }[];
  rules_note: string;
  rehearsal: {
    turns: RehearsalTurn[];
    realism: number;
    summary: string;
    median_words: number;
    contradictions: number;
    inventions: number;
    volunteered: number;
  } | null;
  cost_usd: number;
  reviewed_by_clinician: boolean;
  licenses: string[];
};
export type CaseJob = {
  id: string;
  description: string;
  status: JobStatus;
  step: string;
  cost: number;
  case_id: string | null;
  created_at: string;
  finished_at: string | null;
  error: string | null;
  review?: Review | null;
};

const j = (id: string) => `/api/case-jobs/${encodeURIComponent(id)}`;

export const caseJobs = {
  list: () => call<CaseJob[]>("/api/case-jobs"),
  get: (id: string) => call<CaseJob>(j(id)),
  create: (description: string) => call<CaseJob>("/api/case-jobs", "POST", { description }),
  publish: (id: string) => call<CaseJob>(`${j(id)}/publish`, "POST"),
  discard: (id: string) => call<CaseJob>(`${j(id)}/discard`, "POST"),
  regenerate: (id: string) => call<CaseJob>(`${j(id)}/regenerate`, "POST"),
};

// The pipeline's steps in order, as the progress list shows them (server casegen/graph.py).
export const STEPS = [
  ["classify", "Reading the description"],
  ["plan", "Fixing the diagnosis from the ICD-10 rules"],
  ["gather", "Fetching clinical sources"],
  ["write", "Writing the patient"],
  ["verify", "Checking every quote against its source"],
  ["settle", "Dropping what the sources do not support"],
  ["assemble", "Building the case"],
  ["rehearse", "Running a test interview"],
] as const;

export const busy = (s: JobStatus) => s === "queued" || s === "running";
