import { request, toPage, withQuery } from "./client";
import { ApiError } from "@/services/apiClient";
import type { CaseDetail, CaseLanguage, CaseParty, CaseStatusValue, CaseSummary, Paginated, PrivacyLevel } from "./types";

export interface CaseListParams {
  q?: string;
  status?: CaseStatusValue | "";
  page?: number;
  pageSize?: number;
  signal?: AbortSignal;
}

export interface CreateCasePayload {
  title: string;
  caseNumber?: string;
  court?: string;
  caseType?: string;
  description?: string;
  language?: CaseLanguage;
  privacy: PrivacyLevel;
  parties: CaseParty[];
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
  const privacy = value.privacy && ["private", "shared"].includes(value.privacy) ? value.privacy : undefined;
  const parties = Array.isArray(value.parties)
    ? value.parties.filter((party) => party && typeof party.role === "string" && typeof party.name === "string")
    : undefined;
  const tags = Array.isArray(value.tags) ? value.tags.filter((tag): tag is string => typeof tag === "string") : undefined;
  return { ...value, language, privacy, parties, tags };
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

  get(caseId: string, signal?: AbortSignal): Promise<CaseDetail> {
    return request<CaseDetail>(`/cases/${encodeURIComponent(caseId)}`, { signal }).then(requireCaseIdentity);
  },

  create(payload: CreateCasePayload): Promise<CaseDetail> {
    return request<CaseDetail>("/cases", {
      method: "POST",
      body: {
        title: payload.title,
        case_number: payload.caseNumber || undefined,
        court: payload.court || undefined,
        case_type: payload.caseType || undefined,
        description: payload.description || undefined,
        language: payload.language || undefined,
        privacy: payload.privacy,
        parties: payload.parties.filter((party) => party.name.trim()).map((party) => ({ role: party.role, name: party.name.trim() })),
      },
    }).then(requireCaseIdentity);
  },
};
