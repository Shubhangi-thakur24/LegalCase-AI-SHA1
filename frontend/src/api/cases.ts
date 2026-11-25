import { request, toPage, withQuery } from "./client";
import { ApiError } from "@/services/apiClient";
import type { CaseDetail, CaseLanguage, CaseParty, CaseSecurityLevel, CaseStatusValue, CaseSummary, Paginated, PrivacyLevel } from "./types";

export interface CaseListParams {
  q?: string;
  status?: CaseStatusValue | "";
  page?: number;
  pageSize?: number;
  signal?: AbortSignal;
}

export interface CreateCasePayload {
  intakeRequestId?: string;
  title: string;
  caseNumber?: string;
  court?: string;
  caseType?: string;
  description?: string;
  partiesText?: string;
  facts?: string;
  legalIssues?: string;
  filingDate?: string;
  incidentDate?: string;
  language?: CaseLanguage;
  privacy?: PrivacyLevel;
  securityLevel?: CaseSecurityLevel;
  security_level?: CaseSecurityLevel;
  parties: CaseParty[];
}

export interface UpdateCasePayload {
  title?: string;
  description?: string;
  language?: CaseLanguage;
  status?: "ACTIVE" | "ARCHIVED" | "CLOSED";
  caseType?: string;
  court?: string;
  caseNumber?: string;
  partiesText?: string;
  facts?: string;
  legalIssues?: string;
  filingDate?: string;
  incidentDate?: string;
  securityLevel?: CaseSecurityLevel;
}

export interface CaseAccessMember {
  userId: string;
  caseId: string;
  accessRole: "VIEWER" | "EDITOR";
  email: string;
  fullName?: string | null;
  grantedAt: string;
}

export interface AICaseDraft {
  title?: string | null;
  description?: string | null;
  caseType?: string | null;
  courtName?: string | null;
  caseNumber?: string | null;
  parties?: string | null;
  facts?: string | null;
  legalIssues?: string | null;
  filingDate?: string | null;
  incidentDate?: string | null;
  missingFields: string[];
  warnings: string[];
}

function requireCaseIdentity(value: CaseDetail): CaseDetail {
  if (
    !value
    || typeof value.id !== "string"
    || !value.id.trim()
    || typeof value.title !== "string"
    || !value.title.trim()
    || typeof value.status !== "string"
    || !value.status.trim()
  ) {
    throw new ApiError("The case service returned an incomplete case record.", {
      status: 502,
      code: "unexpected_response",
    });
  }
  const language = value.language && ["en", "hi", "mixed"].includes(value.language) ? value.language : undefined;
  const rawSec = ((value as Record<string, unknown>).security_level || value.securityLevel || (value.privacy === "shared" ? "RESTRICTED" : value.privacy === "public" ? "PUBLIC" : "PRIVATE")) as string;
  const securityLevel: CaseSecurityLevel = rawSec === "PUBLIC" || rawSec === "RESTRICTED" ? rawSec : "PRIVATE";
  const privacy: PrivacyLevel = value.privacy || (securityLevel === "RESTRICTED" ? "shared" : securityLevel === "PUBLIC" ? "public" : "private");
  const partiesText = typeof value.parties === "string" ? value.parties : value.partiesText;
  const parties = Array.isArray(value.parties)
    ? value.parties.filter((party) => party && typeof party.role === "string" && typeof party.name === "string")
    : undefined;
  const tags = Array.isArray(value.tags) ? value.tags.filter((tag): tag is string => typeof tag === "string") : undefined;
  return { ...value, language, privacy, securityLevel, security_level: securityLevel, parties, partiesText, tags };
}

/**
 * GET  /cases?q=&status=&page=&page_size=
 * GET  /cases/{id}
 * POST /cases
 */
export const casesApi = {
  async list({ signal, page = 1, pageSize = 20, q, status }: CaseListParams = {}): Promise<Paginated<CaseSummary>> {
    const data = await request<unknown>(withQuery("/cases", { q, status: status || undefined, page, page_size: pageSize }), { signal });
    return toPage<CaseSummary>(data, { page, pageSize });
  },

  async listAll({ signal, pageSize = 100 }: { signal?: AbortSignal; pageSize?: number } = {}): Promise<CaseSummary[]> {
    const cases: CaseSummary[] = [];
    let pageNumber = 1;
    while (true) {
      const page = await casesApi.list({ signal, page: pageNumber, pageSize });
      cases.push(...page.items);
      const effectivePageSize = page.pageSize || pageSize;
      if (page.items.length === 0 || pageNumber * effectivePageSize >= page.total) return cases;
      pageNumber += 1;
    }
  },

  get(caseId: string, signal?: AbortSignal): Promise<CaseDetail> {
    return request<CaseDetail>(`/cases/${encodeURIComponent(caseId)}`, { signal }).then(requireCaseIdentity);
  },

  create(payload: CreateCasePayload): Promise<CaseDetail> {
    return request<CaseDetail>("/cases", {
      method: "POST",
      body: {
        intake_request_id: payload.intakeRequestId || undefined,
        title: payload.title,
        case_number: payload.caseNumber || undefined,
        court_name: payload.court || undefined,
        case_type: payload.caseType || undefined,
        description: payload.description || undefined,
        language: payload.language || undefined,
        security_level: payload.securityLevel || payload.security_level || (payload.privacy === "shared" ? "RESTRICTED" : payload.privacy === "public" ? "PUBLIC" : "PRIVATE"),
        parties: payload.partiesText?.trim()
          || payload.parties.filter((party) => party.name.trim()).map((party) => `${party.role}: ${party.name.trim()}`).join("\n")
          || undefined,
        facts: payload.facts || undefined,
        legal_issues: payload.legalIssues || undefined,
        filing_date: payload.filingDate || undefined,
        incident_date: payload.incidentDate || undefined,
      },
    }).then(requireCaseIdentity);
  },

  generateDraft(sourceText: string, language = "auto"): Promise<AICaseDraft> {
    return request<AICaseDraft>("/cases/ai-draft", {
      method: "POST",
      body: { source_text: sourceText, language },
      timeoutMs: 60_000,
    });
  },

  update(caseId: string, payload: UpdateCasePayload): Promise<CaseDetail> {
    return request<CaseDetail>(`/cases/${encodeURIComponent(caseId)}`, {
      method: "PATCH",
      body: {
        ...(payload.title !== undefined ? { title: payload.title } : {}),
        ...(payload.description !== undefined ? { description: payload.description } : {}),
        ...(payload.language !== undefined ? { language: payload.language } : {}),
        ...(payload.status !== undefined ? { status: payload.status } : {}),
        ...(payload.caseType !== undefined ? { case_type: payload.caseType } : {}),
        ...(payload.court !== undefined ? { court_name: payload.court } : {}),
        ...(payload.caseNumber !== undefined ? { case_number: payload.caseNumber } : {}),
        ...(payload.partiesText !== undefined ? { parties: payload.partiesText } : {}),
        ...(payload.facts !== undefined ? { facts: payload.facts } : {}),
        ...(payload.legalIssues !== undefined ? { legal_issues: payload.legalIssues } : {}),
        ...(payload.filingDate !== undefined ? { filing_date: payload.filingDate } : {}),
        ...(payload.incidentDate !== undefined ? { incident_date: payload.incidentDate } : {}),
        ...(payload.securityLevel !== undefined ? { security_level: payload.securityLevel } : {}),
      },
    }).then(requireCaseIdentity);
  },

  listAccess(caseId: string, signal?: AbortSignal): Promise<CaseAccessMember[]> {
    return request<CaseAccessMember[]>(`/cases/${encodeURIComponent(caseId)}/access`, { signal });
  },

  grantAccess(caseId: string, emailOrId: string, role: "VIEWER" | "EDITOR"): Promise<CaseAccessMember> {
    return request<CaseAccessMember>(`/cases/${encodeURIComponent(caseId)}/access`, {
      method: "POST",
      body: {
        user_email_or_id: emailOrId,
        access_role: role,
      },
    });
  },

  revokeAccess(caseId: string, userId: string): Promise<void> {
    return request<void>(`/cases/${encodeURIComponent(caseId)}/access/${encodeURIComponent(userId)}`, {
      method: "DELETE",
    });
  },
};
