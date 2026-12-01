import { request } from "./client";
import { tokenStorage } from "@/services/tokenStorage";

export interface LegalSourceHealth {
  status: string;
  enabled: boolean;
  configured: boolean;
  lastSuccessfulVerification?: string | null;
  lastCheckedAt?: string | null;
  error?: string | null;
  detail?: string | null;
}

export interface LegalSource {
  sourceId: string;
  displayName: string;
  providerClass: string;
  upstreamAuthority?: string | null;
  baseUrl: string;
  sourceTypes: string[];
  languages: string[];
  discoveryMethods: string[];
  contentAccess: string;
  permitsFullTextReading: boolean;
  permitsImport: boolean;
  permitsRedistribution: boolean;
  verifiedEndpoints: string[];
  officialSearchUrl?: string | null;
  maxPageSize: number;
  attribution: string;
  notes: string;
  enabled: boolean;
  health: LegalSourceHealth;
}

export interface LegalSourceListResponse {
  sources: LegalSource[];
  enabledSourceIds: string[];
  generatedAt?: string | null;
}

export interface LegalSourceResult {
  sourceId: string;
  sourceDocumentId: string;
  providerClass: string;
  sourceType: string;
  title: string;
  courtOrAuthority?: string | null;
  documentDate?: string | null;
  language?: string | null;
  caseReference?: string | null;
  provisionReference?: string | null;
  sourceUrl?: string | null;
  attribution: string;
  contentAccess: string;
  permitsImport?: boolean;
  legalStatus?: string | null;
  legalStatusNote?: string | null;
  excerpt?: string | null;
  warnings: string[];
  retrievedAt?: string | null;
  upstreamAuthority?: string | null;
}

export interface LegalSourceSearchResponse {
  query: string;
  page: number;
  pageSize: number;
  results: LegalSourceResult[];
  sourcesSearched: string[];
  sourcesSkipped: Record<string, string>;
  appliedFilters: string[];
  unsupportedFilters: string[];
  requestedFilters: string[];
  warnings: string[];
  retrievedAt?: string | null;
}

export interface ImportStep {
  state: string;
  reached: boolean;
  at?: string | null;
  note?: string | null;
}

export interface LegalSourceImport {
  importId: string;
  sourceId: string;
  sourceDocumentId: string;
  sourceDocumentTitle: string;
  state: string;
  caseId?: string | null;
  documentId?: string | null;
  checksum?: string | null;
  provenance: Record<string, unknown>;
  warnings: string[];
  error?: string | null;
  steps: ImportStep[];
  createdAt?: string | null;
  updatedAt?: string | null;
}

export interface LegalSourceImportListResponse {
  caseId: string;
  imports: LegalSourceImport[];
}

export const legalSourcesApi = {
  async list(signal?: AbortSignal): Promise<LegalSourceListResponse> {
    const data = await request<LegalSourceListResponse>("/legal-sources", { signal, timeoutMs: 30_000 });
    return data;
  },

  async search(
    query: string,
    sourceIds: string[] = [],
    page = 1,
    pageSize = 10,
    signal?: AbortSignal
  ): Promise<LegalSourceSearchResponse> {
    return request<LegalSourceSearchResponse>("/legal-sources/search", {
      method: "POST",
      body: {
        query,
        source_ids: sourceIds.length ? sourceIds : undefined,
        page,
        page_size: pageSize,
      },
      signal,
      timeoutMs: 60_000,
    });
  },

  async streamAgentResearch(
    query: string,
    callbacks: {
      onStep: (step: { id: string; label: string; status: "running" | "done" | "error"; elapsed_ms?: number }) => void;
      onDelta: (text: string) => void;
      onSource: (source: { doc_id: string; code: string; title: string }) => void;
      onError: (message: string) => void;
    },
    signal?: AbortSignal
  ): Promise<void> {
    const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/+$/, "");
    const token = tokenStorage.get();
    const response = await fetch(`${baseUrl}/legal-sources/agent/research/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      credentials: "include",
      body: JSON.stringify({ query }),
      signal,
    });
    if (!response.ok || !response.body) throw new Error(`Research stream failed (${response.status}).`);

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        const event = block.match(/^event: (.+)$/m)?.[1];
        const raw = block.match(/^data: (.+)$/m)?.[1];
        if (!event || !raw) continue;
        const data = JSON.parse(raw);
        if (event === "step") callbacks.onStep(data);
        else if (event === "delta") callbacks.onDelta(data.text ?? "");
        else if (event === "source") callbacks.onSource(data);
        else if (event === "error") callbacks.onError(data.message ?? "Legal research failed.");
      }
    }
  },

  async importDocument(
    caseId: string,
    sourceId: string,
    sourceDocumentId: string,
    title?: string | null,
    documentType?: string | null,
    note?: string | null
  ): Promise<LegalSourceImport> {
    const data = await request<LegalSourceImport>("/legal-sources/import", {
      method: "POST",
      body: {
        case_id: caseId,
        source_id: sourceId,
        source_document_id: sourceDocumentId,
        title: title || undefined,
        document_type: documentType || undefined,
        note: note || undefined,
      },
      timeoutMs: 120_000,
    });
    return data;
  },

  async getContent(sourceId: string, documentId: string, signal?: AbortSignal): Promise<{ content?: { text?: string; paragraphs?: string[] } }> {
    return request<{ content?: { text?: string; paragraphs?: string[] } }>(
      `/legal-sources/${encodeURIComponent(sourceId)}/content?document_id=${encodeURIComponent(documentId)}`,
      { signal, timeoutMs: 30_000 }
    );
  },

  async listImports(caseId: string, signal?: AbortSignal): Promise<LegalSourceImportListResponse> {
    return request<LegalSourceImportListResponse>(`/legal-sources/imports?case_id=${encodeURIComponent(caseId)}`, {
      signal,
      timeoutMs: 30_000,
    });
  },

  async translate(text: string, targetLanguage: "en" | "hi"): Promise<{ translatedText: string; targetLanguage: string }> {
    return request<{ translatedText: string; targetLanguage: string }>("/legal-sources/translate", {
      method: "POST",
      body: { text, target_language: targetLanguage },
      timeoutMs: 60_000,
    });
  },

  async summarize(title: string, text: string): Promise<{ summary: string }> {
    return request<{ summary: string }>("/legal-sources/summarize", {
      method: "POST",
      body: { title, text },
      timeoutMs: 60_000,
    });
  },
};
