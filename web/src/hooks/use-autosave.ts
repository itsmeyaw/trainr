"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type SaveState = "saved" | "saving" | "error";
export const SAVE_LABEL: Record<SaveState, string> = {
  saved: "All changes saved",
  saving: "Saving…",
  error: "Not saved. Check your connection.",
};
export const SAVE_SHORT: Record<SaveState, string> = { saved: "Saved", saving: "Saving…", error: "Not saved" };

/** Debounced save of the latest value. flush() saves now and resolves to whether everything is saved. */
export function useAutosave<T>(save: (value: T) => Promise<unknown>, delay = 1000) {
  const [state, setState] = useState<SaveState>("saved");
  const pending = useRef<{ value: T } | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const chain = useRef(Promise.resolve(true));

  const flush = useCallback(() => {
    clearTimeout(timer.current);
    const p = pending.current;
    if (p) {
      pending.current = null;
      chain.current = chain.current
        .then(() => save(p.value))
        .then(
          () => {
            if (!pending.current) setState("saved");
            return true;
          },
          () => {
            pending.current ??= p; // keep it for the next flush unless there is a newer value
            setState("error");
            return false;
          },
        );
    }
    return chain.current;
  }, [save]);

  const schedule = useCallback(
    (value: T) => {
      pending.current = { value };
      setState("saving");
      clearTimeout(timer.current);
      timer.current = setTimeout(flush, delay);
    },
    [flush, delay],
  );

  // Save what is left when the page goes away.
  useEffect(() => () => void flush(), [flush]);

  return { state, schedule, flush };
}
