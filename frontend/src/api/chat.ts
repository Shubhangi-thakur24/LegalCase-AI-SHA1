import { request } from "./client";
import type { ChatMessage, Citation } from "./types";

/**
 * Case chat is a single-turn, evidence-grounded Q&A backed by the backend's
 * POST /api/v1/cases/{case_id}/chat endpoint. There is no persisted
 * conversation-history endpoint, so `thread` returns an empty transcript and
 * each `send` is an independent question whose answer (and citations) is
 * appended client-side for the current session only.
 */
export interface CaseChatAnswer {
  query: string;
  answer: string;
  citations: Array<{
    sourceRef?: string;
    documentId?: string;
    filename?: string;
    pageNumber?: number;
    paragraphIndex?: number;
    quote?: string;
    score?: number;
  }>;
  evidenceFound: boolean;
  warnings: string[];
}

export interface WebResearchAnswer {
  answer?: string;
  sources?: Array<{
    id: string;
    label: string;
    kind?: string;
    document_id?: string;
    page?: number;
    excerpt?: string;
    url?: string;
  }>;
  warnings?: string[];
}

export const chatApi = {
  async thread(
    caseId: string,
    _signal?: AbortSignal
  ): Promise<{ caseId: string; messages: ChatMessage[] }> {
    return { caseId, messages: [] };
  },

  async send(
    caseId: string,
    payload: { content: string; language?: string; useWebSearch?: boolean }
  ): Promise<ChatMessage[]> {
    const trimmed = payload.content.trim();
    if (!trimmed) return [];

    if (payload.useWebSearch) {
      const data = await request<WebResearchAnswer>(
        `/cases/${encodeURIComponent(caseId)}/web-research`,
        {
          method: "POST",
          body: {
            query: trimmed,
            language: payload.language ?? "en",
            top_k: 6,
          },
          timeoutMs: 120_000,
        }
      );

      const assistant: ChatMessage = {
        id: `assistant-web-${Date.now()}`,
        role: "assistant",
        content: data.answer || "No response generated from web research.",
        language: payload.language === "hi" ? "hi" : "en",
        createdAt: new Date().toISOString(),
        citations: (data.sources ?? []).map((s, index) => ({
          id: s.id || `web-source-${index + 1}`,
          kind: "evidence",
          label: s.label || `Source ${index + 1}`,
          documentId: s.document_id,
          page: s.page,
          excerpt: s.excerpt,
          url: s.url,
        })),
      };
      return [assistant];
    }

    const data = await request<CaseChatAnswer>(
      `/cases/${encodeURIComponent(caseId)}/chat`,
      {
        method: "POST",
        body: { query: trimmed, language: payload.language ?? "en", top_k: 5 },
        timeoutMs: 90_000,
      }
    );

    const assistant: ChatMessage = {
      id: `assistant-${Date.now()}`,
      role: "assistant",
      content: data.answer,
      language: payload.language === "hi" ? "hi" : "en",
      createdAt: new Date().toISOString(),
      citations: mapCitations(data.citations ?? []),
    };

    return [assistant];
  },
};

function mapCitations(citations: CaseChatAnswer["citations"]): Citation[] {
  return citations.map((citation, index) => ({
    id: citation.sourceRef ?? `citation-${index + 1}`,
    kind: "evidence",
    label: citation.sourceRef ?? `S${index + 1}`,
    documentId: citation.documentId,
    documentName: citation.filename,
    page: citation.pageNumber,
    paragraph: citation.paragraphIndex,
    excerpt: citation.quote,
  }));
}
