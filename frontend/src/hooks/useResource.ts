import { useCallback, useEffect, useRef, useState, type DependencyList } from "react";
import { describeError, type UserFacingError } from "@/api/client";

/**
 * One loading/error/empty model for every data-backed page.
 * Requests are aborted on unmount or when dependencies change, and failures
 * are already converted into user-facing messages.
 */
export type Resource<T> =
  | { status: "idle"; data: undefined; error: undefined }
  | { status: "loading"; data: T | undefined; error: undefined }
  | { status: "success"; data: T; error: undefined }
  | { status: "error"; data: undefined; error: UserFacingError };

export interface UseResourceOptions {
  /** Set false to hold the request until the inputs are ready. */
  enabled?: boolean;
  /** Human noun used inside error messages, for example "your cases". */
  subject?: string;
  /** Re-fetch when the tab regains focus so mutable data is never stale. Default true. */
  revalidateOnFocus?: boolean;
  /** Re-fetch on an interval (ms) while set; use for processing and generation states. */
  pollMs?: number | null;
}

export function useResource<T>(
  loader: (signal: AbortSignal) => Promise<T>,
  deps: DependencyList,
  options: UseResourceOptions = {}
) {
  const { enabled = true, subject, revalidateOnFocus = true, pollMs = null } = options;
  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  const [tick, setTick] = useState(0);
  const lastFocusReload = useRef(0);
  const [resource, setResource] = useState<Resource<T>>(() =>
    enabled ? { status: "loading", data: undefined, error: undefined } : { status: "idle", data: undefined, error: undefined }
  );

  useEffect(() => {
    if (!enabled) {
      setResource({ status: "idle", data: undefined, error: undefined });
      return;
    }
    const controller = new AbortController();
    setResource((previous) => ({
      status: "loading",
      data: previous.status === "success" ? previous.data : undefined,
      error: undefined,
    }));
    loaderRef
      .current(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setResource({ status: "success", data, error: undefined });
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setResource({ status: "error", data: undefined, error: describeError(error, subject) });
      });
    return () => controller.abort();
    // The loader is read through a ref so callers can pass inline functions.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, enabled, tick]);

  const reload = useCallback(() => setTick((value) => value + 1), []);

  /* Revalidate when the user returns to the tab. */
  useEffect(() => {
    if (!enabled || !revalidateOnFocus) return;
    const onVisible = () => {
      if (document.visibilityState !== "visible") return;
      const now = Date.now();
      if (now - lastFocusReload.current < 350) return;
      lastFocusReload.current = now;
      reload();
    };
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("focus", onVisible);
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("focus", onVisible);
    };
  }, [enabled, revalidateOnFocus, reload]);

  /* Poll while the caller says the data is still changing. */
  useEffect(() => {
    if (!enabled || !pollMs) return;
    const id = window.setInterval(() => {
      if (document.visibilityState === "visible") reload();
    }, pollMs);
    return () => window.clearInterval(id);
  }, [enabled, pollMs, reload]);

  const setData = useCallback((updater: T | ((previous: T | undefined) => T)) => {
    setResource((previous) => {
      const next =
        typeof updater === "function" ? (updater as (previous: T | undefined) => T)(previous.data as T | undefined) : updater;
      return { status: "success", data: next, error: undefined };
    });
  }, []);

  return { ...resource, reload, setData };
}

export type ResourceHandle<T> = ReturnType<typeof useResource<T>>;
