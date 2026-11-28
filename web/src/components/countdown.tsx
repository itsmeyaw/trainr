"use client";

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
  return (
    <span role="timer" className={cn("tabular-nums", left <= WARN_MS && "font-medium text-destructive", className)}>
      {formatClock(left)} left
    </span>
  );
}
