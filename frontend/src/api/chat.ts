import { request } from "./client";
import type { ChatMessage, Citation } from "./types";
import { askLegalAssistant } from "@/services/hybridAdapter";

export type ChatFilterMode = "all" | "rag" | "graph" | "web";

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
    kind?: string;
    sourceUrl?: string;
    label?: string;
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
    payload: {
      content: string;
      language?: string;
      mode?: ChatFilterMode;
      useWebSearch?: boolean;
      caseTitle?: string;
    }
  ): Promise<ChatMessage[]> {
    const trimmed = payload.content.trim();
    if (!trimmed) return [];

    const startTime = Date.now();
    const mode = payload.mode || (payload.useWebSearch ? "web" : "all");

    // 1. Direct Web Research mode
    if (mode === "web") {
      try {
        const data = await request<WebResearchAnswer>(
          `/cases/${encodeURIComponent(caseId)}/web-research`,
          {
            method: "POST",
            body: {
              query: trimmed,
              language: payload.language ?? "en",
              top_k: 6,
            },
            timeoutMs: 90_000,
          }
        );

        const elapsedSeconds = Math.round((Date.now() - startTime) / 100) / 10;
        const assistant: ChatMessage = {
          id: `assistant-web-${Date.now()}`,
          role: "assistant",
          content: data.answer || "No response generated from web research.",
          language: payload.language === "hi" ? "hi" : "en",
          createdAt: new Date().toISOString(),
          thoughtDurationSeconds: Math.max(elapsedSeconds, 1.2),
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
      } catch (err) {
        // Fallback to hybrid adapter if web research endpoint fails
        const fallbackText = await askLegalAssistant(trimmed, {
          language: payload.language === "hi" ? "hi" : "en",
          caseTitle: payload.caseTitle,
          context: "Live Precedent & Web Research Mode",
        });
        const elapsedSeconds = Math.round((Date.now() - startTime) / 100) / 10;
        return [
          {
            id: `assistant-fallback-${Date.now()}`,
            role: "assistant",
            content: fallbackText,
            language: payload.language === "hi" ? "hi" : "en",
            createdAt: new Date().toISOString(),
            thoughtDurationSeconds: Math.max(elapsedSeconds, 1.2),
            citations: [],
          },
        ];
      }
    }

    // 2. All, RAG, or Knowledge Graph modes
    try {
      const data = await request<CaseChatAnswer>(
        `/cases/${encodeURIComponent(caseId)}/chat`,
        {
          method: "POST",
          body: {
            query: trimmed,
            language: payload.language ?? "en",
            top_k: 6,
            mode,
          },
          timeoutMs: 90_000,
        }
      );

      const elapsedSeconds = Math.round((Date.now() - startTime) / 100) / 10;
      const assistant: ChatMessage = {
        id: `assistant-${Date.now()}`,
        role: "assistant",
        content: data.answer,
        language: payload.language === "hi" ? "hi" : "en",
        createdAt: new Date().toISOString(),
        thoughtDurationSeconds: Math.max(elapsedSeconds, 1.5),
        citations: mapCitations(data.citations ?? []),
      };

      return [assistant];
    } catch (err) {
      // Fallback to client-side Puter / hybrid assistant
      const fallbackText = await askLegalAssistant(trimmed, {
        language: payload.language === "hi" ? "hi" : "en",
        caseTitle: payload.caseTitle,
        context: `Mode: ${mode} · Legal Intelligence Dossier`,
      });
      const elapsedSeconds = Math.round((Date.now() - startTime) / 100) / 10;

      return [
        {
          id: `assistant-hybrid-${Date.now()}`,
          role: "assistant",
          content: fallbackText,
          language: payload.language === "hi" ? "hi" : "en",
          createdAt: new Date().toISOString(),
          thoughtDurationSeconds: Math.max(elapsedSeconds, 1.4),
          citations: [],
        },
      ];
    }
  },
};

function mapCitations(citations: CaseChatAnswer["citations"]): Citation[] {
  return citations.map((citation, index) => ({
    id: citation.sourceRef ?? `citation-${index + 1}`,
    kind: citation.kind === "graph" ? "provision" : "evidence",
    label: citation.label || citation.sourceRef || `S${index + 1}`,
    documentId: citation.documentId,
    documentName: citation.filename,
    page: citation.pageNumber,
    paragraph: citation.paragraphIndex,
    excerpt: citation.quote,
    url: citation.sourceUrl,
  }));
}
