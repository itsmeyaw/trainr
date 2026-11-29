// The trainr HTTP API (server/trainr_server/api.py). An empty NEXT_PUBLIC_API_URL means same origin (behind Caddy).
export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Status = "created" | "interview" | "note" | "submitted" | "grading" | "done" | "failed";

export type Identity = {
  name: string;
  sex: string;
  date_of_birth: string;
  age: number;
  nhs_number: string;
  address: string;
  phone: string;
  gp: string;
  next_of_kin: string;
  occupation: string;
};
export type Referral = { from: string; date: string; urgency: string; text: string };
export type DoorNote = {
  service: string;
  mode: string;
  role: string;
  task: string;
  appearance: string;
  interview_minutes: number;
  note_minutes: number;
};
export type Case = {
  id: string;
  identity: Identity;
  referral: Referral;
  door_note: DoorNote;
  portrait: string | null; // image path relative to the API base, e.g. /api/cases/<id>/portrait
  avatar: CaseAvatar | null; // the photo figure, shown instead of the portrait when there is no avatar video
};
// frames: a folder of web/public (manifest.json, base photos, atlases); signals: keys of SIGNALS in lib/avatar/avatar.js;
// habits: behaviour id -> times a minute it comes by itself.
export type CaseAvatar = { frames: string; signals: Record<string, number>; habits?: Record<string, number> };

export type Mark = "present" | "absent"; // a missing key is "not assessed"; `true` is a tick saved before marks existed
export type Note = {
  scratchpad?: string;
  sections?: Record<string, string>;
  risk?: Record<string, string>; // plus overall: "low" | "moderate" | "high" | ""
  icd10?: { duration_2_weeks?: boolean; symptoms?: Record<string, boolean | Mark>; code?: string };
};

export type Field = { key: string; label: string };
export type NoteTemplate = {
  sections: { group: string; fields: Field[] }[];
  risk: Field[];
  risk_levels: string[];
  icd10: { core: Field[]; other: Field[] };
};

export type Domain = { id: string; name: string; weight: number; score: number | null };
export type NextStep = { criterion: string; name: string; level: number; next_step: string };
export type Failed = { error: string };

export type InterviewResult = {
  grade: string | null;
  overall: number | null;
  abstained: number;
  gates: { check: string; cap: string; reason: string }[];
  domains: Domain[];
  priorities: NextStep[];
  measures: Record<string, number | boolean | null>;
  quality: string[];
  criteria: { id: string; name: string; domain: string; state: string; level: number | null; beta: boolean }[];
  report: string;
};

export type CheckStatus = "present" | "partial" | "absent" | "not_observable" | "unverified";

// out/report.json from `trainr score`. It holds each Criterion's Checks with the Evidence behind them (src/trainr/report.py).
export type Evidence = { id: string; quote: string; t: number; speaker: "student" | "patient" | "event" };
export type InterviewReport = {
  criteria: {
    id: string;
    name: string;
    domain: string;
    state: "scored" | "not_applicable" | "insufficient_evidence";
    level: number | null;
    anchor: string | null;
    beta: boolean;
    safety_critical: boolean;
    next_step: string | null;
    checks: { id: string; unit: string; text: string; negative: boolean; status: CheckStatus; evidence: Evidence[]; note: string }[];
  }[];
  measures: Record<string, number | boolean | null>;
};
export type RecordResult = {
  grade: string | null;
  overall: number | null;
  capped: boolean;
  cap_reason: string | null;
  domains: Domain[];
  criteria: {
    id: string;
    name: string;
    domain: string;
    kind: "rule" | "judge";
    level: number | null;
    anchor: string | null;
    checks: { id: string; text: string; status: CheckStatus; votes: string[]; quotes: string[]; note: string }[];
  }[];
  icd10: {
    rows: { symptom: string; label: string; present: boolean; ticked: boolean; asked: boolean; status: "correct" | "missed" | "wrong" }[];
    duration_ok: boolean;
    code: string | null;
    implied_code: string | null;
    code_consistent: boolean;
    code_accepted: boolean;
    expected_code: string;
    expected_label: string;
    why: string;
  };
  risk: { items: { text: string; met: boolean }[]; overall: string | null; accepted_overall: string[] };
  facts: { id: string; text: string; status: "documented" | "contradicted" | "absent" | "unverified"; quote: string; asked: boolean }[];
  errors: { quote: string; problem: string }[];
  feedback: { kind: "not_asked" | "not_recorded" | "icd10" | "risk"; text: string }[];
  next_steps: NextStep[];
};

// How cooperative the Patient is (agent/trainr_agent/controller.py DIFFICULTY), picked before a Session starts.
export type Difficulty = "easy" | "normal" | "hard";
export const DIFFICULTIES: { value: Difficulty; text: string }[] = [
  { value: "easy", text: "Easy" },
  { value: "normal", text: "Normal" },
  { value: "hard", text: "Hard" },
];

export type SessionSummary = {
  id: string;
  case_id: string;
  difficulty: Difficulty;
  status: Status;
  created_at: string;
  interview_grade: string | null;
  record_grade: string | null;
};
export type SessionDetail = SessionSummary & {
  case: Case;
  note: Note;
  result: { interview?: InterviewResult | Failed; record?: RecordResult | Failed };
  error: string | null;
  interview_started_at: string | null;
  interview_ended_at: string | null;
  submitted_at: string | null;
  graded_at: string | null;
  has_report: boolean;
  observed: string[]; // what the Patient's figure showed (server observed.py), once the note is submitted
};

// client_log.json: `trainr ingest` reads it, so its shape matches the recording kit (kit/web/index.html).
type Rect = { x: number; y: number; w: number; h: number };
export type Layout = { patient_tile: Rect; window: { w: number; h: number }; screen: { w: number; h: number }; dpr: number };
export type ClientLog = {
  session: string;
  case: string;
  user_agent: string;
  events: ({ t: number | null; type: string } & Record<string, unknown>)[];
  calibration: { target: string; t_start: number; t_end: number }[];
  layout?: Layout;
  interview_start?: number;
  mic_settings?: MediaTrackSettings;
  camera_settings?: MediaTrackSettings;
  audio_context?: { sampleRate: number; baseLatency: number; outputLatency: number };
  mime?: string;
};

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(API + path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    throw new ApiError(res.status, typeof detail === "string" ? detail : `Request failed (${res.status})`);
  }
  return res.json();
}

const s = (id: string) => `/api/sessions/${encodeURIComponent(id)}`;

// No login and no server-side list: each browser remembers the Sessions it started (an id is the only key to one).
const MINE = "trainr.sessions";
export const mySessions = (): string[] => JSON.parse(localStorage.getItem(MINE) ?? "[]");
const remember = (id: string) => localStorage.setItem(MINE, JSON.stringify([id, ...mySessions().filter((x) => x !== id)]));

export const api = {
  cases: () => call<Case[]>("/api/cases"),
  noteTemplate: () => call<NoteTemplate>("/api/note-template"),
  session: (id: string) => call<SessionDetail>(s(id)),
  createSession: async (caseId: string, difficulty: Difficulty) => {
    const created = await call<SessionDetail>("/api/sessions", "POST", { case_id: caseId, difficulty });
    remember(created.id);
    return created;
  },
  connect: (id: string) => call<{ url: string; token: string; room: string }>(`${s(id)}/connect`, "POST"),
  putClientLog: (id: string, log: ClientLog) => call(`${s(id)}/client-log`, "PUT", log),
  endInterview: (id: string) => call<SessionDetail>(`${s(id)}/end-interview`, "POST"),
  putNote: (id: string, note: Note) => call(`${s(id)}/note`, "PUT", note),
  submit: (id: string) => call<SessionDetail>(`${s(id)}/submit`, "POST"),
  regrade: (id: string) => call<SessionDetail>(`${s(id)}/regrade`, "POST"),
  interviewReport: (id: string) => call<InterviewReport>(`${s(id)}/files/out/report.json`),
  timeline: (id: string) =>
    call<{ utterances: { id: string; t_start: number }[]; events: { id: string; t_start: number }[] }>(
      `${s(id)}/files/out/timeline.json`,
    ),
};

// One MediaRecorder slice; the caller handles ordering, 409 resync and retries (lib/uploader.ts).
export const postRecording = (id: string, seq: number, slice: Blob) =>
  fetch(`${API}${s(id)}/recording?seq=${seq}`, { method: "POST", body: slice, signal: AbortSignal.timeout(60_000) });

export const reportUrl = (id: string) => `${API}${s(id)}/files/out/report.html`;
export const recordingUrl = (id: string) => `${API}${s(id)}/files/student.mp4`;
