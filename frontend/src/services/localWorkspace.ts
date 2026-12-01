import { ApiError, type RequestOptions } from "./apiClient";
import { NotConnectedError } from "./apiErrors";
import { authService } from "./authService";
import type { CaseDetail, CaseStatusValue, HistoryEntry, Paginated, PrivacyLevel } from "@/api/types";

/**
 * Real local-mode workspace persistence.
 *
 * This is used only when authentication is explicitly local. Records are scoped
 * to the authenticated user ID and persist on this device. No sample records are
 * seeded. Connected deployments continue to use the FastAPI service unchanged.
 */

const STORE_KEY = "legalcase.workspace.v1";
const CASE_STATUSES: CaseStatusValue[] = ["draft", "active", "under_review", "closed", "archived"];
const PRIVACY: PrivacyLevel[] = ["private", "shared"];

interface StoredCase extends CaseDetail {
  ownerId: string;
}

interface StoredHistory extends HistoryEntry {
  ownerId: string;
}

interface LocalWorkspaceStore {
  cases: StoredCase[];
  history: StoredHistory[];
}

function readStore(): LocalWorkspaceStore {
  try {
    const raw = window.localStorage.getItem(STORE_KEY);
    if (!raw) return { cases: [], history: [] };
    const parsed = JSON.parse(raw) as Partial<LocalWorkspaceStore>;
    return {
      cases: Array.isArray(parsed.cases) ? parsed.cases : [],
      history: Array.isArray(parsed.history) ? parsed.history : [],
    };
  } catch {
    throw new ApiError("Workspace storage is unavailable on this device.", {
      status: 0,
      code: "service_unavailable",
    });
  }
}

function writeStore(store: LocalWorkspaceStore) {
  try {
    window.localStorage.setItem(STORE_KEY, JSON.stringify(store));
  } catch {
    throw new ApiError("The case could not be saved on this device.", {
      status: 0,
      code: "service_unavailable",
    });
  }
}

function createId() {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function bodyRecord(body: unknown): Record<string, unknown> {
  return body && typeof body === "object" && !(body instanceof FormData)
    ? body as Record<string, unknown>
    : {};
}

function optionalString(value: unknown) {
  return typeof value === "string" && value.trim() ? value.trim() : undefined;
}

function integer(value: string | null, fallback: number, maximum: number) {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? Math.min(parsed, maximum) : fallback;
}

function requireOwnedCase(store: LocalWorkspaceStore, ownerId: string, caseId: string) {
  const record = store.cases.find((item) => item.ownerId === ownerId && item.id === caseId);
  if (!record) {
    throw new ApiError("The requested case is not available.", { status: 404, code: "not_found" });
  }
  return record;
}

function publicCase({ ownerId: _ownerId, ...record }: StoredCase): CaseDetail {
  return record;
}

function publicHistory({ ownerId: _ownerId, ...entry }: StoredHistory): HistoryEntry {
  return entry;
}

export async function localWorkspaceRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  if (options.signal?.aborted) throw new DOMException("The request was cancelled.", "AbortError");
  const user = await authService.getSession(options.signal);
  const store = readStore();
  const url = new URL(path, window.location.origin);
  const segments = url.pathname.split("/").filter(Boolean);
  const method = options.method ?? "GET";

  if (method === "GET" && segments.length === 1 && segments[0] === "cases") {
    const query = (url.searchParams.get("q") ?? "").trim().toLocaleLowerCase();
    const status = url.searchParams.get("status") ?? "";
    if (status && !CASE_STATUSES.includes(status as CaseStatusValue)) {
      throw new ApiError("The case status filter is not supported.", {
        status: 422,
        code: "validation_error",
        fieldErrors: { status: "Select a supported case status." },
      });
    }
    const page = integer(url.searchParams.get("page"), 1, 100_000);
    const pageSize = integer(url.searchParams.get("page_size"), 20, 100);
    const records = store.cases
      .filter((item) => item.ownerId === user.id)
      .filter((item) => !status || item.status === status)
      .filter((item) => {
        if (!query) return true;
        return [item.title, item.caseNumber, item.court]
          .filter((value): value is string => typeof value === "string")
          .some((value) => value.toLocaleLowerCase().includes(query));
      })
      .sort((a, b) => new Date(b.updatedAt ?? b.createdAt ?? 0).getTime() - new Date(a.updatedAt ?? a.createdAt ?? 0).getTime());
    const start = (page - 1) * pageSize;
    const response: Paginated<CaseDetail> = {
      items: records.slice(start, start + pageSize).map(publicCase),
      total: records.length,
      page,
      pageSize,
      totalPages: Math.ceil(records.length / pageSize),
    };
    return response as T;
  }

  if (method === "POST" && segments.length === 1 && segments[0] === "cases") {
    const body = bodyRecord(options.body);
    const title = optionalString(body.title);
    const privacy = optionalString(body.privacy);
    if (!title) {
      throw new ApiError("Case title is required.", {
        status: 422,
        code: "validation_error",
        fieldErrors: { title: "Case title is required." },
      });
    }
    if (!privacy || !PRIVACY.includes(privacy as PrivacyLevel)) {
      throw new ApiError("Select a supported privacy setting.", {
        status: 422,
        code: "validation_error",
        fieldErrors: { privacy: "Select a supported privacy setting." },
      });
    }
    const parties = Array.isArray(body.parties)
      ? body.parties
          .filter((party): party is Record<string, unknown> => Boolean(party && typeof party === "object"))
          .map((party) => ({ role: optionalString(party.role) ?? "Party", name: optionalString(party.name) ?? "" }))
          .filter((party) => party.name)
      : [];
    const now = new Date().toISOString();
    const created: StoredCase = {
      id: createId(),
      ownerId: user.id,
      title,
      description: optionalString(body.description),
      caseNumber: optionalString(body.case_number ?? body.caseNumber),
      court: optionalString(body.court),
      caseType: optionalString(body.case_type ?? body.caseType),
      privacy: privacy as PrivacyLevel,
      parties,
      status: "active",
      documentCount: 0,
      createdAt: now,
      updatedAt: now,
    };
    store.cases.push(created);
    store.history.push({
      id: createId(),
      ownerId: user.id,
      type: "case_created",
      action: "case_created",
      title: "Case created",
      caseId: created.id,
      caseTitle: created.title,
      href: `/cases/${created.id}`,
      createdAt: now,
    });
    writeStore(store);
    return publicCase(created) as T;
  }

  if (segments[0] === "cases" && segments[1]) {
    const caseId = decodeURIComponent(segments[1]);
    const record = requireOwnedCase(store, user.id, caseId);
    if (method === "GET" && segments.length === 2) return publicCase(record) as T;
    if (method === "GET" && segments.length === 3 && segments[2] === "documents") return [] as T;
    if (method === "POST" && segments.length === 3 && segments[2] === "documents") {
      throw new NotConnectedError();
    }
  }

  if (method === "GET" && segments.length === 1 && segments[0] === "documents") return [] as T;

  if (method === "GET" && segments.length === 1 && segments[0] === "history") {
    const caseId = url.searchParams.get("case_id");
    const page = integer(url.searchParams.get("page"), 1, 100_000);
    const pageSize = integer(url.searchParams.get("page_size"), 30, 100);
    const records = store.history
      .filter((entry) => entry.ownerId === user.id)
      .filter((entry) => !caseId || entry.caseId === caseId)
      .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime());
    const start = (page - 1) * pageSize;
    const response: Paginated<HistoryEntry> = {
      items: records.slice(start, start + pageSize).map(publicHistory),
      total: records.length,
      page,
      pageSize,
      totalPages: Math.ceil(records.length / pageSize),
    };
    return response as T;
  }

  throw new NotConnectedError();
}
