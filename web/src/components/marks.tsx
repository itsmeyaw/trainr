import { cn } from "@/lib/utils";

/** Scores are good, mid or low. `low` is not the error red, which stays for failures and destructive actions. */
export type Tone = "good" | "mid" | "low" | "none";

const PILL: Record<Tone, string> = {
  good: "bg-success-soft text-success",
  mid: "bg-warning-soft text-warning-foreground",
  low: "bg-low-soft text-low",
  none: "bg-muted text-muted-foreground",
};
export const FILL: Record<Tone, string> = {
  good: "bg-success",
  mid: "bg-warning",
  low: "bg-low",
  none: "bg-muted-foreground/30",
};

export const levelTone = (level: number | null): Tone =>
  level === null ? "none" : level <= 2 ? "low" : level === 3 ? "mid" : "good";
export const gradeTone = (grade: string | null): Tone =>
  !grade ? "none" : "AB".includes(grade) ? "good" : grade === "C" ? "none" : grade === "D" ? "mid" : "low";

/** A filled dot drawn like a lucide icon, so it lines up with ticks and crosses. Marks "partly met". */
export function FilledDot({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden className={className}>
      <circle cx="12" cy="12" r="5.5" fill="currentColor" />
    </svg>
  );
}

/** A short status word with its icon. The colour only repeats what the word says. */
export function Pill({ tone, icon: Icon, children, className }: {
  tone: Tone;
  icon?: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span className={cn("inline-flex h-5 shrink-0 items-center gap-1 rounded-md px-1.5 text-xs font-medium whitespace-nowrap", PILL[tone], className)}>
      {Icon && <Icon className="size-3" aria-hidden />}
      {children}
    </span>
  );
}

/** A Level from 1 to 5 as five bars. Without a Level, it says why there is none. */
export function LevelMark({ level, empty = "Not scored" }: { level: number | null; empty?: string }) {
  if (level === null) return <span className="text-xs leading-tight text-muted-foreground">{empty}</span>;
  const tone = levelTone(level);
  return (
    <span className="inline-flex items-end gap-0.5" title={`Level ${level} of 5`}>
      {[1, 2, 3, 4, 5].map((n) => (
        <span key={n} aria-hidden className={cn("h-3 w-1.5 rounded-[2px]", n <= level ? FILL[tone] : "bg-border")} />
      ))}
      <span className="sr-only">Level {level} of 5</span>
    </span>
  );
}

/** A Domain score out of 5 as a bar, coloured on the same scale as Levels. */
export function ScoreBar({ score, className }: { score: number | null; className?: string }) {
  return (
    <span className={cn("relative block h-1.5 w-full overflow-hidden rounded-full bg-muted", className)} aria-hidden>
      {score !== null && (
        <span
          className={cn("absolute inset-y-0 left-0 rounded-full", FILL[levelTone(Math.round(score))])}
          style={{ width: `${(score / 5) * 100}%` }}
        />
      )}
    </span>
  );
}

/** A Grade letter in a tinted square. */
export function Grade({ grade, className }: { grade: string | null; className?: string }) {
  return (
    <span
      className={cn(
        "inline-grid size-7 shrink-0 place-items-center rounded-md font-heading text-sm font-medium",
        PILL[gradeTone(grade)],
        className,
      )}
    >
      {grade ?? "–"}
      {!grade && <span className="sr-only">No grade</span>}
    </span>
  );
}
