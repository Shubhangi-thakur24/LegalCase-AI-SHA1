import type { LegalCaseResearchResult, ResearchResult } from "./types";
import { request, withQuery } from "./client";
import { tokenStorage } from "@/services/tokenStorage";
import { legalSourcesApi } from "./legalSources";

export interface ResearchParams {
  q: string;
  type?: string;
  language?: string;
  signal?: AbortSignal;
}

export interface WebResearchSource {
  id: string;
  label: string;
  kind: string;
  excerpt: string;
  url?: string | null;
  title?: string | null;
  court?: string | null;
  score?: number | null;
  status?: string;
  authority_type?: "statute" | "supreme_court" | "high_court" | "gazette" | "ecourts_order" | string | null;
  old_law_mapping?: string | null;
}

export interface RecommendedArticle {
  id: string;
  title: string;
  statute?: string | null;
  section?: string | null;
  article?: string | null;
  excerpt: string;
  court_or_source: string;
  url?: string | null;
  relevance_score: number;
  full_text?: string | null;
  official_reference_url?: string | null;
  authority_type?: string | null;
  old_law_mapping?: string | null;
}

export interface WebResearchResponse {
  case_id: string;
  request_id: string;
  query: string;
  language: string;
  status: string;
  outcome: string;
  answer: string;
  short_answer?: string | null;
  sources: WebResearchSource[];
  recommended_articles: RecommendedArticle[];
  suggested_queries: string[];
  warnings: string[];
}

/** Case web-research response after the shared API client's key normalization. */
export interface WebResearchCaseResponse {
  caseId: string;
  requestId: string;
  query: string;
  language: string;
  status: string;
  outcome: string;
  answer: string;
  shortAnswer?: string | null;
  userMessage?: string | null;
  legalPrinciples?: string | null;
  supportingSources?: string | null;
  conflictsAndGaps?: string | null;
  limitations?: string | null;
  evidenceCount: number;
  warnings: string[];
  sources: Array<WebResearchSource & { supportStatus?: string | null }>;
}

export interface LiveLegalSearchResult {
  docId: string;
  title: string;
  category: string;
  courtOrAuthority?: string | null;
  citationOrNumber?: string | null;
  caseNumber?: string | null;
  judgmentDate?: string | null;
  bench?: string | null;
  sourceUrl?: string | null;
  resolvedDocumentUrl?: string | null;
  officialReferenceUrl?: string | null;
  sourceDomain?: string | null;
  sourceClassification?: "OFFICIAL_PRIMARY" | "AUTHORIZED_REPOSITORY" | "SECONDARY_SOURCE" | "UNVERIFIED" | string;
  retrievalStatus?: "DISCOVERED" | "RESOLVING" | "DOWNLOADING" | "EXTRACTING" | "OCR_PROCESSING" | "VERIFIED" | "PARTIALLY_EXTRACTED" | "UNAVAILABLE" | "FAILED" | string;
  availabilityMessage?: string | null;
  verificationStatus: string;
  completenessStatus: string;
  mimeType?: string | null;
  pageCount?: number | null;
  hasReadableDocument?: boolean;
  hasOriginalFile?: boolean;
  readerUrl?: string | null;
  fileUrl?: string | null;
  excerpt?: string | null;
  sourceKind: string;
  fullText?: string | null;
  score?: number | null;
  retrievalTimestamp?: string | null;
  processingErrors?: string[];
}

export interface LiveLegalSearchResponse {
  query: string;
  total: number;
  answer?: string | null;
  results: LiveLegalSearchResult[];
  warnings: string[];
}

export interface AgenticResearchCallbacks {
  onStep?: (step: { step: string; message: string }) => void;
  onSources?: (data: { sources: WebResearchSource[]; recommended_articles: RecommendedArticle[]; suggested_queries: string[] }) => void;
  onToken?: (token: string) => void;
  onDone?: (status: { status: string; outcome: string }) => void;
  onError?: (err: Error) => void;
}

function researchType(sourceType: string): ResearchResult["type"] {
  const type = sourceType.toLowerCase();
  if (type.includes("statute") || type.includes("act")) return "statute";
  if (type.includes("judgment") || type.includes("case")) return "judgment";
  if (type.includes("article")) return "article";
  if (type.includes("commentary")) return "commentary";
  return "other";
}

function researchLanguage(language?: string | null): ResearchResult["language"] {
  return language === "en" || language === "hi" || language === "mixed" ? language : null;
}

function normalizeSearchResults(data: Awaited<ReturnType<typeof legalSourcesApi.search>>, type?: string, language?: string) {
  const results: ResearchResult[] = data.results
    .map((item) => ({
      id: `${item.sourceId}:${item.sourceDocumentId}`,
      type: researchType(item.sourceType),
      title: item.title,
      court: item.courtOrAuthority,
      date: item.documentDate,
      citation: item.provisionReference || item.caseReference,
      source: item.sourceId,
      sourceId: item.sourceId,
      sourceDocumentId: item.sourceDocumentId,
      url: item.sourceUrl,
      official_reference_url: item.sourceUrl,
      excerpt: item.excerpt,
      language: researchLanguage(item.language),
      permitsImport: item.permitsImport,
    }))
    .filter((item) => (!type || item.type === type) && (!language || item.language === language));
  return { results, warnings: data.warnings, sourcesSearched: data.sourcesSearched, sourcesSkipped: data.sourcesSkipped };
}

/** Search registered public legal sources and normalize their provenance. */
export const researchApi = {
  searchLive(query: string, caseId?: string, signal?: AbortSignal): Promise<LiveLegalSearchResponse> {
    return request(withQuery("/library/research/query", { q: query, case_id: caseId, limit: 20, include_web: true }), {
      signal,
      timeoutMs: 90_000,
    });
  },

  researchCase(caseId: string, payload: { query: string; language?: string; courtroomSessionId?: string }): Promise<LegalCaseResearchResult> {
    return request(`/cases/${encodeURIComponent(caseId)}/research`, { method: "POST", body: { query: payload.query, language: payload.language, courtroom_session_id: payload.courtroomSessionId }, timeoutMs: 120_000 });
  },

  webResearchCase(caseId: string, payload: { query: string; language?: string }): Promise<WebResearchCaseResponse> {
    return request(`/cases/${encodeURIComponent(caseId)}/web-research`, { method: "POST", body: { query: payload.query, language: payload.language || "en", top_k: 6, search_sources: ["tavily"] }, timeoutMs: 120_000 });
  },

  async search({ q, type, language, signal }: ResearchParams): Promise<ResearchResult[]> {
    const data = await legalSourcesApi.search(q, [], 1, 20, signal);
    return normalizeSearchResults(data, type, language).results;
  },

  async searchWithStatus({ q, type, language, signal }: ResearchParams) {
    const data = await legalSourcesApi.search(q, [], 1, 20, signal);
    return normalizeSearchResults(data, type, language);
  },

  /** Real-time SSE streaming agentic legal research brief with step progression */
  async streamResearch(
    params: { query: string; language?: string; top_k?: number; caseId?: string },
    callbacks: AgenticResearchCallbacks,
    signal?: AbortSignal
  ): Promise<void> {
    const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/+$/, "");
    const token = tokenStorage.get();
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    };
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const endpoint = params.caseId
      ? `${BASE_URL}/cases/${encodeURIComponent(params.caseId)}/web-research/stream`
      : `${BASE_URL}/legal-research/stream`;

    const response = await fetch(endpoint, {
      method: "POST",
      headers,
      body: JSON.stringify({
        query: params.query,
        language: params.language || "en",
        top_k: params.top_k || 8,
      }),
      credentials: "include",
      signal,
    });

    if (!response.ok || !response.body) {
      throw new Error(`Research stream failed with status ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";

        for (const block of parts) {
          if (!block.trim()) continue;
          const lines = block.split("\n");
          let currentEvent = "";
          let currentData = "";

          for (const line of lines) {
            if (line.startsWith("event: ")) {
              currentEvent = line.slice(7).trim();
            } else if (line.startsWith("data: ")) {
              currentData = line.slice(6).trim();
            }
          }

          if (currentEvent === "step" && currentData) {
            try {
              callbacks.onStep?.(JSON.parse(currentData));
            } catch {
              // ignore parse errors
            }
          } else if (currentEvent === "sources" && currentData) {
            try {
              callbacks.onSources?.(JSON.parse(currentData));
            } catch {
              // ignore parse errors
            }
          } else if (currentEvent === "token" && currentData) {
            try {
              const parsed = JSON.parse(currentData);
              if (parsed.delta) callbacks.onToken?.(parsed.delta);
            } catch {
              // ignore parse errors
            }
          } else if (currentEvent === "done" && currentData) {
            try {
              callbacks.onDone?.(JSON.parse(currentData));
            } catch {
              // ignore parse errors
            }
          }
        }
      }
    } catch (err: any) {
      if (err?.name === "AbortError") return;
      callbacks.onError?.(err);
      throw err;
    }
  },
};
