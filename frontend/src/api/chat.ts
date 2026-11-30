import { request } from "./client";
import type { ChatMessage, Citation } from "./types";
import { askLegalAssistant } from "@/services/hybridAdapter";
import { tokenStorage } from "@/services/tokenStorage";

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
    legalProvision?: string;
    statuteActId?: string;
    statuteSection?: string;
    sectionTitle?: string;
    corpus?: string;
  }>;
  evidenceFound: boolean;
  warnings: string[];
  suggestedQueries?: string[];
  suggested_queries?: string[];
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
    try {
      const stored = localStorage.getItem(`case_chat_thread_${caseId}`);
      if (stored) {
        const parsed = JSON.parse(stored);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return { caseId, messages: parsed };
        }
      }
    } catch {
      // ignore parse errors
    }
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
      rolePersona?: string;
      attachedFiles?: Array<{ name: string; size?: number; type?: string; content?: string }>;
      attachedImages?: Array<{ name: string; url?: string }>;
      history?: Array<{ role: "user" | "assistant"; content: string }>;
    }
  ): Promise<ChatMessage[]> {
    const trimmed = payload.content.trim();
    if (!trimmed && (!payload.attachedFiles?.length && !payload.attachedImages?.length)) return [];

    const startTime = Date.now();
    const mode = payload.mode || (payload.useWebSearch ? "web" : "all");

    // Compose query incorporating any role persona and attachment descriptions
    let queryWithContext = trimmed || "Review and analyze the attached files/images in relation to this case.";
    if (payload.rolePersona && payload.rolePersona !== "default") {
      queryWithContext = `[Persona / Role Directive: ${payload.rolePersona}]\n${queryWithContext}`;
    }
    if (payload.attachedFiles && payload.attachedFiles.length > 0) {
      const fileSummaries = payload.attachedFiles
        .map((f) =>
          f.content
            ? `[Attached Document: ${f.name}]\n${f.content}`
            : `[Attached Document: ${f.name} (${Math.round((f.size || 0) / 1024)} KB)]`
        )
        .join("\n\n");
      queryWithContext = `${queryWithContext}\n\n${fileSummaries}`;
    }
    if (payload.attachedImages && payload.attachedImages.length > 0) {
      const imgSummaries = payload.attachedImages
        .map((img) => `[Attached Image / Exhibit: ${img.name}]`)
        .join("\n");
      queryWithContext = `${queryWithContext}\n\n${imgSummaries}`;
    }

    // 1. Direct Web Research mode
    if (mode === "web") {
      try {
        const data = await request<WebResearchAnswer>(
          `/cases/${encodeURIComponent(caseId)}/web-research`,
          {
            method: "POST",
            body: {
              query: queryWithContext,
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
          rolePersona: payload.rolePersona || null,
          citations: (data.sources ?? []).map((s: any, index: number) => ({
            id: s.id || `web-source-${index + 1}`,
            kind: "evidence",
            label: s.label || `Source ${index + 1}`,
            documentId: s.documentId ?? s.document_id,
            page: s.page,
            excerpt: s.excerpt,
            url: s.url,
          })),
        };
        return [assistant];
      } catch (err) {
        // Fallback to hybrid adapter if web research endpoint fails
        const fallbackText = await askLegalAssistant(queryWithContext, {
          language: payload.language === "hi" ? "hi" : "en",
          caseTitle: payload.caseTitle,
          context: `Live Precedent & Web Research Mode${payload.rolePersona ? ` · Role: ${payload.rolePersona}` : ""}`,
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
            rolePersona: payload.rolePersona || null,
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
            query: queryWithContext,
            language: payload.language ?? "en",
            top_k: 6,
            mode,
            history: payload.history,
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
        rolePersona: payload.rolePersona || null,
        citations: mapCitations(data.citations ?? []),
        suggestedQueries: data.suggestedQueries ?? data.suggested_queries ?? [],
      };

      return [assistant];
    } catch (err) {
      // Fallback to client-side Puter / hybrid assistant
      const fallbackText = await askLegalAssistant(queryWithContext, {
        language: payload.language === "hi" ? "hi" : "en",
        caseTitle: payload.caseTitle,
        context: `Mode: ${mode} · Legal Intelligence Dossier${payload.rolePersona ? ` · Role: ${payload.rolePersona}` : ""}`,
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
          rolePersona: payload.rolePersona || null,
          citations: [],
        },
      ];
    }
  },

  async stream(
    caseId: string,
    payload: {
      content: string;
      language?: string;
      mode?: ChatFilterMode;
      caseTitle?: string;
      rolePersona?: string;
      attachedFiles?: Array<{ name: string; size?: number; type?: string; content?: string }>;
      attachedImages?: Array<{ name: string; url?: string }>;
      history?: Array<{ role: "user" | "assistant"; content: string }>;
    },
    callbacks: {
      onToken: (token: string) => void;
      onCitations?: (citations: Citation[]) => void;
      onAgentStep?: (step: any) => void;
      onDone?: (meta?: { metrics?: any; suggestedQueries?: string[] }) => void;
      onError?: (err: unknown) => void;
    },
    signal?: AbortSignal
  ): Promise<void> {
    const trimmed = payload.content.trim();
    if (!trimmed && (!payload.attachedFiles?.length && !payload.attachedImages?.length)) return;

    let queryWithContext = trimmed || "Review and analyze the attached files/images in relation to this case.";
    if (payload.rolePersona && payload.rolePersona !== "default") {
      queryWithContext = `[Persona / Role Directive: ${payload.rolePersona}]\n${queryWithContext}`;
    }
    if (payload.attachedFiles && payload.attachedFiles.length > 0) {
      const fileSummaries = payload.attachedFiles
        .map((f) =>
          f.content
            ? `[Attached Document: ${f.name}]\n${f.content}`
            : `[Attached Document: ${f.name} (${Math.round((f.size || 0) / 1024)} KB)]`
        )
        .join("\n\n");
      queryWithContext = `${queryWithContext}\n\n${fileSummaries}`;
    }
    if (payload.attachedImages && payload.attachedImages.length > 0) {
      const imgSummaries = payload.attachedImages
        .map((img) => `[Attached Image / Exhibit: ${img.name}]`)
        .join("\n");
      queryWithContext = `${queryWithContext}\n\n${imgSummaries}`;
    }

    const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/+$/, "");
    const token = tokenStorage.get();
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    try {
      const useLiveHybridResearch = !payload.mode || payload.mode === "all";
      const endpoint = useLiveHybridResearch
        ? `/cases/${encodeURIComponent(caseId)}/web-research/stream`
        : `/cases/${encodeURIComponent(caseId)}/chat/stream`;
      const response = await fetch(`${BASE_URL}${endpoint}`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          query: queryWithContext,
          language: payload.language ?? "en",
          top_k: 10,
          ...(useLiveHybridResearch
            ? { search_sources: ["tavily"] }
            : { mode: payload.mode, history: payload.history, role_persona: payload.rolePersona || "default" }),
        }),
        credentials: "include",
        signal,
      });

      if (!response.ok || !response.body) {
        throw new Error(`Stream request failed with status ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let completed = false;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";

        for (const block of parts) {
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

          if ((currentEvent === "agent_step" || currentEvent === "step") && currentData) {
            try {
              callbacks.onAgentStep?.(JSON.parse(currentData));
            } catch {
              // ignore parse errors
            }
          } else if ((currentEvent === "citations" || currentEvent === "sources") && currentData) {
            try {
              const parsed = JSON.parse(currentData);
              const rawCitations = Array.isArray(parsed) ? parsed : parsed.sources ?? [];
              callbacks.onCitations?.(mapCitations(rawCitations));
            } catch {
              // ignore parse errors
            }
          } else if (currentEvent === "error" && currentData) {
            let detail = "The chat stream failed.";
            try {
              const parsed = JSON.parse(currentData);
              detail = parsed.detail || parsed.message || detail;
            } catch {
              // Keep the safe default for malformed server errors.
            }
            throw new Error(detail);
          } else if (currentEvent === "token" && currentData) {
            try {
              const parsed = JSON.parse(currentData);
              if (parsed.delta) {
                callbacks.onToken(parsed.delta);
              }
            } catch {
              callbacks.onToken(currentData);
            }
          } else if (currentEvent === "done") {
            completed = true;
            let doneMeta: { metrics?: any; suggestedQueries?: string[] } | undefined;
            if (currentData && currentData !== "[DONE]") {
              try {
                const parsed = JSON.parse(currentData);
                doneMeta = {
                  metrics: parsed.metrics ?? parsed.metadata,
                  suggestedQueries: Array.isArray(parsed.suggested_queries)
                    ? parsed.suggested_queries
                    : Array.isArray(parsed.metadata?.suggested_queries)
                    ? parsed.metadata.suggested_queries
                    : [],
                };
              } catch {
                // ignore malformed done payload
              }
            }
            callbacks.onDone?.(doneMeta);
            return;
          }
        }
      }
      if (!completed) throw new Error("The chat stream ended before the response was complete.");
      callbacks.onDone?.();
    } catch (err) {
      if (signal?.aborted || (err as Error)?.name === "AbortError") {
        return;
      }
      callbacks.onError?.(err);
      try {
        const fallbackReplies = await chatApi.send(caseId, payload);
        if (fallbackReplies.length > 0) {
          callbacks.onToken(fallbackReplies[0].content);
          if (fallbackReplies[0].citations) {
            callbacks.onCitations?.(fallbackReplies[0].citations);
          }
          callbacks.onDone?.({ suggestedQueries: fallbackReplies[0].suggestedQueries });
          return;
        }
      } catch {
        // Suppress secondary fallback failure
      }
      callbacks.onDone?.();
    }
  },

  getChatName(caseId: string, defaultName: string): string {
    try {
      return localStorage.getItem(`case_chat_name_${caseId}`) || defaultName;
    } catch {
      return defaultName;
    }
  },

  saveChatName(caseId: string, name: string): void {
    try {
      localStorage.setItem(`case_chat_name_${caseId}`, name);
    } catch {
      // storage unavailable
    }
  },

  saveThread(caseId: string, messages: ChatMessage[]): void {
    try {
      localStorage.setItem(`case_chat_thread_${caseId}`, JSON.stringify(messages));
    } catch {
      // storage unavailable
    }
  },

  clearThread(caseId: string): void {
    try {
      localStorage.removeItem(`case_chat_thread_${caseId}`);
    } catch {
      // storage unavailable
    }
  },
};

function mapCitations(citations: CaseChatAnswer["citations"]): Citation[] {
  return citations.map((citation, index) => ({
    id: citation.sourceRef ?? `citation-${index + 1}`,
    kind: citation.kind === "graph" ? "provision" : citation.kind === "web" ? "web" : "evidence",
    label: citation.label || citation.sourceRef || `S${index + 1}`,
    documentId: citation.documentId,
    documentName: citation.filename,
    page: citation.pageNumber,
    paragraph: citation.paragraphIndex,
    excerpt: citation.quote,
    provision: citation.legalProvision,
    url: citation.sourceUrl,
    statuteActId: citation.statuteActId,
    statuteSection: citation.statuteSection,
    sectionTitle: citation.sectionTitle,
    corpus: citation.corpus,
  }));
}
