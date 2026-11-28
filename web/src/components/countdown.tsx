"use client";

import { TimerIcon } from "lucide-react";
import { useEffect, useEffectEvent, useState } from "react";
import { cn, formatClock } from "@/lib/utils";

const WARN_MS = 2 * 60_000;

/** Milliseconds left until `deadline` (epoch ms). Calls onWarn once at 2:00 left and onExpire once at 0:00. */
export function useCountdown(deadline: number | null, onExpire: () => void, onWarn?: () => void) {
  const [left, setLeft] = useState<number | null>(null);
  const expire = useEffectEvent(onExpire);
  const warn = useEffectEvent(() => onWarn?.());

  useEffect(() => {
    if (deadline === null) return;
    let warned = false;
    const timer = setInterval(() => {
      const ms = Math.max(0, deadline - Date.now());
      setLeft(ms);
      if (ms <= WARN_MS && !warned) {
        warned = true;
        warn();
      }
      if (ms === 0) {
        clearInterval(timer);
        expire();
      }
    }, 250);
    return () => clearInterval(timer);
  }, [deadline]);

  return deadline === null ? null : left;
}

export function Countdown({ left, className }: { left: number | null; className?: string }) {
  if (left === null) return null;
  const warn = left <= WARN_MS;
  return (
    <span
      role="timer"
      className={cn(
        "inline-flex h-8 items-center gap-1.5 rounded-lg border bg-card px-2.5 font-mono text-sm tabular-nums",
        warn && "border-destructive/30 bg-danger-soft font-medium text-destructive",
        className,
      )}
    >
      <TimerIcon className="hidden size-3.5 sm:block" aria-hidden />
      {formatClock(left)}
      <span className={cn("font-sans text-xs", !warn && "text-muted-foreground")}>
        <span className="sr-only sm:not-sr-only">left</span>
      </span>
    </span>
  );
}
