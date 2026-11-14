import { request, toList } from "./client";
import type { ChatMessage, ChatThread } from "./types";

/**
 * GET  /cases/{id}/chat                      → { messages } | ChatMessage[]
 * POST /cases/{id}/chat/messages { content, language } → { message } | { messages } | ChatMessage[]
 */
export const chatApi = {
  async thread(caseId: string, signal?: AbortSignal): Promise<ChatThread> {
    const data = await request<unknown>(`/cases/${encodeURIComponent(caseId)}/chat`, { signal });
    const messages = Array.isArray(data)
      ? (data as ChatMessage[])
      : toList<ChatMessage>((data as { messages?: unknown })?.messages ?? data);
    return { caseId, messages };
  },

  async send(caseId: string, payload: { content: string; language?: string }): Promise<ChatMessage[]> {
    const data = await request<unknown>(`/cases/${encodeURIComponent(caseId)}/chat/messages`, {
      method: "POST",
      body: { content: payload.content, language: payload.language },
      timeoutMs: 90_000,
    });
    if (Array.isArray(data)) return data as ChatMessage[];
    const record = (data ?? {}) as { message?: ChatMessage; messages?: ChatMessage[] };
    if (record.messages) return record.messages;
    if (record.message) return [record.message];
    return [data as ChatMessage];
  },
};
