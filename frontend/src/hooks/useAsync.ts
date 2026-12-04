import { useCallback, useEffect, useRef, useState } from "react";
import { errorMessage } from "../api/client";

export interface AsyncState<T> {
  data: T | null;
  error: string | null;
  loading: boolean; // true only for the first load
  refreshing: boolean;
  reload: () => Promise<void>;
}

/**
 * Loads data and optionally polls. Polling stops on unmount and pauses while the tab is hidden.
 * Failed requests never fall back to mock data: the error is surfaced and any previous data kept.
 */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[], pollMs?: number): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const fnRef = useRef(fn);
  fnRef.current = fn;
  const alive = useRef(true);
  const inFlight = useRef(false);
  const queued = useRef(false);

  const run = useCallback(async (): Promise<void> => {
    if (inFlight.current) {
      // A request is already running (e.g. a poll). Re-run once it finishes so a post-mutation
      // reload is never dropped or answered with pre-mutation data.
      queued.current = true;
      return;
    }
    inFlight.current = true;
    setRefreshing(true);
    try {
      const result = await fnRef.current();
      if (!alive.current) return;
      setData(result);
      setError(null);
    } catch (e) {
      if (alive.current) setError(errorMessage(e));
    } finally {
      inFlight.current = false;
      if (alive.current) {
        setLoading(false);
        setRefreshing(false);
        if (queued.current) {
          queued.current = false;
          void run();
        }
      }
    }
  }, []);

  useEffect(() => {
    alive.current = true;
    setLoading(true);
    setData(null);
    void run();
    let timer: ReturnType<typeof setInterval> | undefined;
    if (pollMs) {
      timer = setInterval(() => {
        if (!document.hidden && !inFlight.current) void run();
      }, pollMs);
    }
    return () => {
      alive.current = false;
      if (timer) clearInterval(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, pollMs, run]);

  return { data, error, loading, refreshing, reload: run };
}
