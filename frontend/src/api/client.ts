import { NotConnectedError } from "@/services/apiErrors";
import { ApiError, apiRequest, type RequestOptions } from "@/services/apiClient";
import { authProviderMode } from "@/services/authService";
import { localWorkspaceRequest } from "@/services/localWorkspace";
import type { Paginated } from "./types";

/**
 * Data-service client for the authenticated application.
 *
 * Builds on the existing `apiRequest` transport (bearer token, refresh cycle,
 * FastAPI error parsing) and adds what application pages need: a hard
 * "not connected" state when no API is configured, request timeouts,
 * snake_case → camelCase conversion, and product-level error messages.
 */

/** Cases/history are available in both HTTP and authenticated local mode. */
export const dataServiceConnected = true;
/** Binary legal-document ingestion remains a backend-only capability. */
export const documentUploadAvailable = authProviderMode === "http";

export { NotConnectedError };

const DEFAULT_TIMEOUT_MS = 30_000;

export interface DataRequestOptions extends RequestOptions {
  timeoutMs?: number;
  /** Skip key conversion for responses that must be read verbatim. */
  raw?: boolean;
}

export async function request<T>(path: string, options: DataRequestOptions = {}): Promise<T> {
  if (authProviderMode === "local") return localWorkspaceRequest<T>(path, options);

  const { timeoutMs = DEFAULT_TIMEOUT_MS, signal, raw = false, ...rest } = options;
  const controller = new AbortController();
  const timer = window.setTimeout(
    () => controller.abort(new DOMException("The request timed out.", "TimeoutError")),
    timeoutMs
  );
  const forward = () => controller.abort(signal?.reason);
  if (signal?.aborted) forward();
  else signal?.addEventListener("abort", forward, { once: true });

  try {
    const data = await apiRequest<unknown>(path, { ...rest, signal: controller.signal });
    return (raw ? data : camelizeKeys(data)) as T;
  } finally {
    window.clearTimeout(timer);
    signal?.removeEventListener("abort", forward);
  }
}

/* ------------------------------------------------------------- helpers */

export function camelizeKeys<T = unknown>(input: unknown): T {
  if (Array.isArray(input)) return input.map((item) => camelizeKeys(item)) as T;
  if (input && typeof input === "object" && Object.getPrototypeOf(input) === Object.prototype) {
    const out: Record<string, unknown> = {};
    for (const [key, value] of Object.entries(input as Record<string, unknown>)) {
      out[key.replace(/_([a-z0-9])/g, (_, char: string) => char.toUpperCase())] = camelizeKeys(value);
    }
    return out as T;
  }
  return input as T;
}

/** Accepts either a bare array or a `{ items | results | data, total, page }` envelope. */
export function toPage<T>(data: unknown, fallback: { page?: number; pageSize?: number } = {}): Paginated<T> {
  if (Array.isArray(data)) {
    const pageSize = fallback.pageSize ?? (data.length || 20);
    return { items: data as T[], total: data.length, page: 1, pageSize, totalPages: Math.ceil(data.length / pageSize) };
  }
  const record = (data ?? {}) as Record<string, unknown>;
  const items = (
    Array.isArray(record.items) ? record.items : Array.isArray(record.results) ? record.results : Array.isArray(record.data) ? record.data : []
  ) as T[];
  const total = Number(record.total ?? record.count ?? items.length);
  const pageSize = Number(record.pageSize ?? fallback.pageSize ?? (items.length || 20));
  return {
    items,
    total,
    page: Number(record.page ?? fallback.page ?? 1),
    pageSize,
    totalPages: Math.ceil(total / pageSize),
  };
}

export function toList<T>(data: unknown): T[] {
  return toPage<T>(data).items;
}

type QueryValue = string | number | boolean | undefined | null | string[];

export function withQuery(path: string, params: Record<string, QueryValue>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) {
      if (value.length) search.set(key, value.join(","));
    } else {
      search.set(key, String(value));
    }
  }
  const query = search.toString();
  return query ? `${path}?${query}` : path;
}

/* ------------------------------------------------------ user-facing errors */

export type FailureKind =
  | "not_connected"
  | "unauthorized"
  | "forbidden"
  | "not_found"
  | "validation"
  | "rate_limited"
  | "network"
  | "timeout"
  | "server"
  | "processing"
  | "cancelled"
  | "unknown";

export interface UserFacingError {
  kind: FailureKind;
  title: string;
  detail: string;
  retryable: boolean;
  fieldErrors: Record<string, string>;
}

export function notConnectedError(): UserFacingError {
  return {
    kind: "not_connected",
    title: "This service is unavailable",
    detail: "This feature is not available in the current workspace. Your existing information has not been changed.",
    retryable: false,
    fieldErrors: {},
  };
}

/**
 * Converts any failure into a message a user can act on.
 * Technical detail stays in the developer console; it is never rendered.
 */
export function describeError(error: unknown, subject = "this information"): UserFacingError {
  if (import.meta.env.DEV) console.error("[LegalCase] request failed:", error);
  const base = { retryable: true, fieldErrors: {} as Record<string, string> };

  if (error instanceof NotConnectedError) return notConnectedError();

  if (error instanceof DOMException) {
    if (error.name === "TimeoutError") {
      return { ...base, kind: "timeout", title: "This is taking longer than expected", detail: `The service did not respond in time while loading ${subject}. Please try again.` };
    }
    if (error.name === "AbortError") {
      return { ...base, kind: "cancelled", title: "Request cancelled", detail: "" };
    }
  }

  if (error instanceof ApiError) {
    if (error.code === "network_error") {
      return { ...base, kind: "network", title: "We could not reach the service", detail: "Check your connection and try again. Nothing has been changed." };
    }
    switch (error.status) {
      case 401:
        return { ...base, retryable: false, kind: "unauthorized", title: "Please sign in again", detail: "Your session is no longer valid for this request." };
      case 403:
        return { ...base, retryable: false, kind: "forbidden", title: "You do not have access to this", detail: "This material is not shared with your account. Ask the case owner or your administrator." };
      case 404:
        return { ...base, retryable: false, kind: "not_found", title: "We could not find that", detail: `The ${subject} you asked for does not exist or has been removed.` };
      case 400:
      case 409:
      case 422:
        return { kind: "validation", title: "Please check the details", detail: error.message || "Some of the submitted values were not accepted.", retryable: false, fieldErrors: error.fieldErrors };
      case 424:
        return { ...base, kind: "processing", title: "Processing did not complete", detail: `The service could not finish processing ${subject}. You can try again or upload the material afresh.` };
      case 429:
        return { ...base, kind: "rate_limited", title: "Too many requests", detail: "Please wait a moment before trying again." };
      default:
        break;
    }
    if (error.status >= 500 || error.code === "service_unavailable" || error.code === "unexpected_response") {
      return { ...base, kind: "server", title: "The service is temporarily unavailable", detail: `We could not load ${subject} right now. Please try again in a moment.` };
    }
  }

  return { ...base, kind: "unknown", title: "Something went wrong", detail: `We could not complete this request for ${subject}. Please try again.` };
}
