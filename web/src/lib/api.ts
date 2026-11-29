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
  label: string | null; // tells apart two Cases with the same patient (the case's card_label), e.g. "Irritable"
  referral: Referral;
  door_note: DoorNote;
  portrait: string | null; // image path relative to the API base, e.g. /api/cases/<id>/portrait
  avatar: CaseAvatar | null; // the photo figure, shown instead of the portrait when there is no avatar video
  generated?: boolean; // made by the case generator from a description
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
    // asked: null when the turns cannot settle it ("Unverified")
    rows: { symptom: string; label: string; present: boolean; ticked: boolean; asked: boolean | null; status: "correct" | "missed" | "wrong" }[];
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
  facts: {
    id: string;
    text: string;
    status: "documented" | "contradicted" | "absent" | "unverified";
    quote: string;
    asked: boolean | null;
    asked_quote?: string; // the student's words that asked about it, as the patient heard them
  }[];
  errors: { quote: string; problem: string }[];
  feedback: { kind: "not_asked" | "not_recorded" | "not_told" | "icd10" | "risk"; text: string; quote?: string }[];
  next_steps: NextStep[];
};

// Drills (server/trainr_server/drills.py): a two-minute retry of one Moment of a graded Interview. Never graded.
export type Told = { id: string; text: string; line: string };
export type Outcome = {
  told: Told[];
  opened: string[];
  openness: [number, number];
  student_turns: number;
  fallback: number; // student turns labelled by the keyword fallback
};
export type DrillCheck = {
  id: string;
  text: string;
  polarity: number;
  status: CheckStatus;
  votes: string[];
  quotes: string[];
  note: string;
  before: CheckStatus | null; // the Interview Report's status for the same check and cue
};
export type DrillResult = {
  ok: boolean;
  problems: string[];
  turns: { speaker: "student" | "patient"; text: string; interrupted: boolean }[];
  before: Outcome | null;
  after: Outcome | null;
  checks: { status: "running" | "done" | "failed" | "off" | "none"; criterion: string | null; items: DrillCheck[]; error?: string };
};
export type DrillInfo = {
  parent_id: string;
  turn_id: number;
  cue: string;
  kind: string;
  line: string;
  context: ["user" | "assistant", string][];
  max_seconds: number;
};
export type DrillTry = { id: string; status: Status; created_at: string; result: DrillResult | null };
export type Moment = {
  turn_id: number;
  cue: string;
  kind: string;
  line: string;
  at_s: number | null;
  before: Outcome;
  checks: Record<string, CheckStatus>;
  drills: DrillTry[];
};
export type Moments = {
  enabled: boolean;
  why: "off" | "drill" | "note" | "replay" | null;
  reason: string | null; limit: number; used: number; seconds: number; moments: Moment[] };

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
  result: { interview?: InterviewResult | Failed; record?: RecordResult | Failed; drill?: DrillResult };
  error: string | null;
  interview_started_at: string | null;
  interview_ended_at: string | null;
  submitted_at: string | null;
  graded_at: string | null;
  has_report: boolean;
  observed: string[]; // what the Patient's figure showed (server observed.py), once the note is submitted
  drill: DrillInfo | null; // set when this Session is a Drill of another one
};

// GET /api/sessions/{id}/debrief: the Patient's side of the Interview, replayed from the stored turns (server/trainr_server/debrief.py).
export type DebriefTurn = {
  turn: number;
  at: number | null; // seconds on the Recording's clock
  student: string;
  then: { turn: number; student: string }[]; // the Student's next turns before the reply came
  patient: string | null;
  cut_off: boolean;
  reply_note: string | null;
};
export type LockedFact = {
  id: string;
  text: string;
  words: string | null;
  red_flag: boolean;
  after: string[];
  rule: string;
  status: "opened" | "hinted" | "locked";
  why: string | null;
  touches: (DebriefTurn & { kind: string; text: string })[];
};
export type Debrief = {
  check: "match" | "mismatch" | "unchecked" | "empty";
  intro: string;
  notices: string[];
  locked: LockedFact[];
  openness: {
    caption: string;
    rules: string;
    keyword_turn: string;
    scale: { name: string; meaning: string }[];
    levels: string[];
    keywords: boolean[];
    moments: (DebriefTurn & { from: string; to: string; text: string })[];
  } | null;
  withheld: string[];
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

export async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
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
  moments: (id: string) => call<Moments>(`${s(id)}/moments`),
  // Not remembered in this browser's list: a Drill is reached from its Interview's Report.
  createDrill: (id: string, turnId: number) => call<SessionDetail>(`${s(id)}/drills`, "POST", { turn_id: turnId }),
  endDrill: (id: string) => call<SessionDetail>(`${s(id)}/end-drill`, "POST"),
  debrief: (id: string) => call<Debrief>(`${s(id)}/debrief`),
};

// One MediaRecorder slice; the caller handles ordering, 409 resync and retries (lib/uploader.ts).
export const postRecording = (id: string, seq: number, slice: Blob) =>
  fetch(`${API}${s(id)}/recording?seq=${seq}`, { method: "POST", body: slice, signal: AbortSignal.timeout(60_000) });

export const reportUrl = (id: string) => `${API}${s(id)}/files/out/report.html`;
export const recordingUrl = (id: string) => `${API}${s(id)}/files/student.mp4`;
