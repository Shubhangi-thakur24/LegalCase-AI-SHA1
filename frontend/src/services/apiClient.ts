import { API_V1_BASE } from "@/utils/apiUrl";
import { tokenStorage } from "./tokenStorage";
import { acceptLanguageHeader } from "./preferences";
import type { AuthErrorCode } from "@/types/auth";

/**
 * Thin HTTP client for the LegalCase FastAPI backend.
 *
 * There is no mock transport here: every call is a real `fetch` against
 * `VITE_API_BASE_URL` (normalized to `/api/v1`). When the backend is not running the calls
 * fail and the UI surfaces that failure honestly.
 */

const BASE_URL = API_V1_BASE;

export function uploadAvatar(file: File, onProgress: (percent: number) => void): Promise<{ avatar_url: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${BASE_URL}/auth/avatar`);
    xhr.withCredentials = true;
    const token = tokenStorage.get();
    if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    const csrf = readCookie("csrf_token");
    if (csrf) xhr.setRequestHeader("X-CSRF-Token", csrf);
    xhr.upload.onprogress = (event) => { if (event.lengthComputable) onProgress(Math.round(event.loaded / event.total * 100)); };
    xhr.onload = () => {
      let data: Record<string, unknown> = {};
      try { data = JSON.parse(xhr.responseText || "{}"); } catch { reject(new ApiError("The account service returned an invalid response.")); return; }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data as { avatar_url: string });
      else reject(new ApiError(typeof data.detail === "string" ? data.detail : "Picture could not be uploaded.", { status: xhr.status }));
    };
    xhr.onerror = () => reject(new ApiError("Picture upload failed. Check your connection."));
    const form = new FormData(); form.append("file", file); xhr.send(form);
  });
}

export const SESSION_EXPIRED_EVENT = "legalcase:session-expired";

export type ApiErrorCode =
  | AuthErrorCode
  | "forbidden"
  | "not_found"
  | "validation_error"
  | "unexpected_response";

export class ApiError extends Error {
  readonly status: number;
  readonly code: ApiErrorCode;
  readonly fieldErrors: Record<string, string>;
  readonly data?: Record<string, unknown>;

  constructor(
    message: string,
    options: { status?: number; code?: ApiErrorCode; fieldErrors?: Record<string, string>; data?: Record<string, unknown> } = {}
  ) {
    super(message);
    this.name = "ApiError";
    this.status = options.status ?? 0;
    this.code = options.code ?? "unknown";
    this.fieldErrors = options.fieldErrors ?? {};
    this.data = options.data;
  }
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  /** Attach the bearer token and allow the refresh cycle. Default true. */
  auth?: boolean;
  signal?: AbortSignal;
  /** Internal retry counter for transient service unavailability. */
  _retryCount?: number;
}

/* ------------------------------------------------------------------ helpers */

function codeFromStatus(status: number): ApiErrorCode {
  if (status === 400) return "validation_error";
  if (status === 401) return "invalid_credentials";
  if (status === 403) return "forbidden";
  if (status === 404) return "not_found";
  if (status === 422) return "validation_error";
  if (status === 429) return "rate_limited";
  if (status >= 500) return "service_unavailable";
  return "unknown";
}

interface FastAPIValidationItem {
  loc?: (string | number)[];
  msg?: string;
}

/** Normalises FastAPI's `detail` shapes into a message, field errors and an optional error code. */
function parseDetail(
  detail: unknown,
  status: number
): { message: string; fieldErrors: Record<string, string>; code?: ApiErrorCode } {
  if (typeof detail === "string") return { message: detail, fieldErrors: {} };

  if (Array.isArray(detail)) {
    const fieldErrors: Record<string, string> = {};
    let first = "";
    for (const item of detail as FastAPIValidationItem[]) {
      const loc = item?.loc ?? [];
      const field = String(loc[loc.length - 1] ?? "");
      const msg = item?.msg ?? "This value is not valid.";
      if (field && !fieldErrors[field]) fieldErrors[field] = msg.replace(/^Value error,\s*/i, "");
      if (!first) first = msg;
    }
    return { message: first || "Please check the submitted values.", fieldErrors };
  }

  if (detail && typeof detail === "object") {
    const record = detail as Record<string, unknown>;
    const fieldErrors: Record<string, string> = {};
    if (record.errors && typeof record.errors === "object") {
      for (const [key, value] of Object.entries(record.errors as Record<string, unknown>)) {
        if (typeof value === "string") fieldErrors[key] = value;
      }
    }
    const message =
      typeof record.message === "string"
        ? record.message
        : typeof record.error === "string"
          ? record.error
          : "The request could not be completed.";
    const code = typeof record.code === "string" ? (record.code as ApiErrorCode) : undefined;
    return { message, fieldErrors, code };
  }

  return { message: defaultForStatus(status), fieldErrors: {} };
}

function defaultForStatus(status: number): string {
  switch (status) {
    case 401:
      return "Those details did not match an active account.";
    case 403:
      return "You do not have permission to do that.";
    case 429:
      return "Too many attempts. Please wait a moment and try again.";
    default:
      if (status >= 500) return "The authentication service is temporarily unavailable.";
      return "The request could not be completed.";
  }
}

/* ------------------------------------------------------------ refresh cycle */

export function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(?:^|;\\s*)${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

let refreshInFlight: Promise<string | null> | null = null;

async function performRefresh(signal?: AbortSignal): Promise<string | null> {
  try {
    const csrf = readCookie("csrf_token");
    const headers: Record<string, string> = { Accept: "application/json" };
    if (csrf) headers["X-CSRF-Token"] = csrf;
    const response = await fetch(`${BASE_URL}/auth/refresh`, {
      method: "POST",
      credentials: "include",
      headers,
      signal,
    });
    if (!response.ok) {
      if (response.status === 401 || response.status === 403) {
        tokenStorage.clear();
        window.dispatchEvent(new CustomEvent(SESSION_EXPIRED_EVENT));
        return null;
      }
      throw new ApiError(defaultForStatus(response.status), {
        status: response.status,
        code: codeFromStatus(response.status),
      });
    }
    const data = (await response.json()) as { access_token?: string };
    const token = data?.access_token ?? null;
    tokenStorage.set(token);
    return token;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      "We could not check your saved session. Please check your connection and try again.",
      { code: "network_error", status: 0 },
    );
  }
}

export async function requestRefresh(signal?: AbortSignal): Promise<string | null> {
  if (signal) return performRefresh(signal);
  if (!refreshInFlight) {
    refreshInFlight = performRefresh().finally(() => { refreshInFlight = null; });
  }
  return refreshInFlight;
}

/* -------------------------------------------------------------- main client */

export async function apiRequest<TResponse>(path: string, options: RequestOptions = {}): Promise<TResponse> {
  const { method = "GET", body, auth = true, signal } = options;
  const isMultipart = typeof FormData !== "undefined" && body instanceof FormData;
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Accept-Language": acceptLanguageHeader(),
  };
  if (body !== undefined && !isMultipart) headers["Content-Type"] = "application/json";

  const token = tokenStorage.get();
  if (auth && token) headers.Authorization = `Bearer ${token}`;

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isMultipart ? (body as FormData) : JSON.stringify(body),
      credentials: "include",
      signal,
    });
  } catch (error) {
    const name = (error as Error)?.name;
    if (name === "AbortError" || name === "TimeoutError") throw error;
    throw new ApiError(
      "We could not reach the authentication service. Please check your connection and try again.",
      { code: "network_error", status: 0 }
    );
  }

  // A single silent refresh attempt, then the original request is replayed once.
  if (response.status === 401 && auth && path !== "/auth/refresh" && readCookie("csrf_token")) {
    const refreshed = await requestRefresh();
    if (refreshed) {
      return apiRequest<TResponse>(path, { ...options, auth: true });
    }
  }

  // Retry transient gateway/cold-start errors (503, or idempotent GET 502/504)
  const retryCount = options._retryCount ?? 0;
  const maxRetries = method === "GET" ? 2 : 1;
  const retryable =
    response.status === 503 ||
    (method === "GET" && (response.status === 502 || response.status === 504));
  if (retryable && retryCount < maxRetries && !signal?.aborted) {
    await new Promise((resolve) => setTimeout(resolve, retryCount === 0 ? 400 : 1200));
    return apiRequest<TResponse>(path, { ...options, _retryCount: retryCount + 1 });
  }

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");

  if (!response.ok) {
    if (isJson) {
      try {
        const payload = (await response.json()) as Record<string, unknown>;
        const { message, fieldErrors, code } = parseDetail(payload.detail ?? payload, response.status);
        const topLevelCode = typeof payload.code === "string" ? (payload.code as ApiErrorCode) : undefined;
        throw new ApiError(message, {
          status: response.status,
          code: code ?? topLevelCode ?? codeFromStatus(response.status),
          fieldErrors,
          data: payload,
        });
      } catch (error) {
        if (error instanceof ApiError) throw error;
        throw new ApiError(defaultForStatus(response.status), {
          status: response.status,
          code: codeFromStatus(response.status),
        });
      }
    }
    throw new ApiError(defaultForStatus(response.status), {
      status: response.status,
      code: codeFromStatus(response.status),
    });
  }

  if (response.status === 204) return undefined as TResponse;
  if (!isJson) {
    throw new ApiError("The authentication service returned an unexpected response.", {
      status: response.status,
      code: "unexpected_response",
    });
  }

  return (await response.json()) as TResponse;
}

const AUTH_BASE = "/auth";

export const endpoints = {
  login: `${AUTH_BASE}/login`,
  register: `${AUTH_BASE}/register`,
  firebaseConfig: `${AUTH_BASE}/firebase-config`,
  firebaseLogin: `${AUTH_BASE}/firebase-login`,
  refresh: `${AUTH_BASE}/refresh`,
  logout: `${AUTH_BASE}/logout`,
  me: `${AUTH_BASE}/me`,
  verifyEmail: `${AUTH_BASE}/verify-email`,
  resendVerification: `${AUTH_BASE}/resend-verification`,
  sendEmailOtp: `${AUTH_BASE}/send-email-otp`,
  sendPhoneOtp: `${AUTH_BASE}/send-phone-otp`,
  verifyPhoneOtp: `${AUTH_BASE}/verify-phone-otp`,
  forgotPassword: `${AUTH_BASE}/forgot-password`,
  resetPassword: `${AUTH_BASE}/reset-password`,
};
