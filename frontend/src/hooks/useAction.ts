import { useCallback, useRef, useState } from "react";
import { errorMessage } from "../api/client";

/** Wraps a mutation: blocks duplicate submissions while pending and tracks error state. */
export function useAction<A extends unknown[], R>(fn: (...args: A) => Promise<R>) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const lock = useRef(false);

  const run = useCallback(
    async (...args: A): Promise<R | undefined> => {
      if (lock.current) return undefined;
      lock.current = true;
      setPending(true);
      setError(null);
      try {
        return await fn(...args);
      } catch (e) {
        setError(errorMessage(e));
        return undefined;
      } finally {
        lock.current = false;
        setPending(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [fn],
  );
  return { run, pending, error, clearError: () => setError(null) };
}
