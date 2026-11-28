export { cn } from "cn";

// API timestamps are UTC; a database without time zones drops the offset, which Date would read as local time.
export const parseUtc = (iso: string) => Date.parse(/(Z|[+-]\d\d:?\d\d)$/i.test(iso) ? iso : `${iso}Z`);

export const formatDateTime = (iso: string) =>
  new Date(parseUtc(iso)).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" });

// Calendar dates from a case ("1992-03-14"), shown without a time-zone shift.
export const formatDate = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export const formatClock = (ms: number) => {
  const s = Math.ceil(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};
