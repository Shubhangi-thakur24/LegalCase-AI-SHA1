import { request, toList } from "./client";
import type { CourtroomSession } from "./types";

const base = (caseId: string) => `/cases/${encodeURIComponent(caseId)}/courtroom/sessions`;

/**
 * GET  /cases/{id}/courtroom/sessions
 * POST /cases/{id}/courtroom/sessions { position }
 * GET  /cases/{id}/courtroom/sessions/{sid}
 * POST /cases/{id}/courtroom/sessions/{sid}/arguments { content }
 * POST /cases/{id}/courtroom/sessions/{sid}/conclude
 */
export const courtroomApi = {
  async listSessions(caseId: string, signal?: AbortSignal): Promise<CourtroomSession[]> {
    const data = await request<unknown>(base(caseId), { signal });
    return toList<CourtroomSession>(data).map((session) => ({ ...session, rounds: session.rounds ?? [] }));
  },

  createSession(caseId: string, payload: { position: "petitioner" | "respondent" }): Promise<CourtroomSession> {
    return request<CourtroomSession>(base(caseId), { method: "POST", body: payload });
  },

  async getSession(caseId: string, sessionId: string, signal?: AbortSignal): Promise<CourtroomSession> {
    const session = await request<CourtroomSession>(`${base(caseId)}/${encodeURIComponent(sessionId)}`, { signal });
    return { ...session, rounds: session.rounds ?? [] };
  },

  async submitArgument(caseId: string, sessionId: string, payload: { content: string }): Promise<CourtroomSession> {
    const session = await request<CourtroomSession>(`${base(caseId)}/${encodeURIComponent(sessionId)}/arguments`, {
      method: "POST",
      body: payload,
      timeoutMs: 120_000,
    });
    return { ...session, rounds: session.rounds ?? [] };
  },

  async concludeSession(caseId: string, sessionId: string): Promise<CourtroomSession> {
    const session = await request<CourtroomSession>(`${base(caseId)}/${encodeURIComponent(sessionId)}/conclude`, {
      method: "POST",
      body: {},
      timeoutMs: 120_000,
    });
    return { ...session, rounds: session.rounds ?? [] };
  },
};
