import { request, toList } from "./client";
import type { CourtroomQA, CourtroomReport, CourtroomSession } from "./types";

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

  async submitArgument(caseId: string, sessionId: string, payload: {
    content: string;
    requestId: string;
    inputSource?: "typed" | "voice";
    inputLanguage?: "en" | "hi" | "mixed" | "unknown";
    recognitionLocale?: string | null;
    languageDetectionMethod?: "script_heuristic" | "recognizer_locale" | "provider" | "unknown";
    sourceReferences?: Array<{ id: string; label: string; kind?: string; documentId?: string; chunkId?: string; citation?: string; url?: string; page?: number; retrievalMethod?: string; status?: string; supportStatus?: string }>;
  }): Promise<CourtroomSession> {
    const session = await request<CourtroomSession>(`${base(caseId)}/${encodeURIComponent(sessionId)}/arguments`, {
      method: "POST",
      body: {
        content: payload.content,
        request_id: payload.requestId,
        input_source: payload.inputSource ?? "typed",
        input_language: payload.inputLanguage ?? "unknown",
        recognition_locale: payload.recognitionLocale ?? null,
        language_detection_method: payload.languageDetectionMethod ?? "unknown",
        source_references: (payload.sourceReferences ?? []).map((ref) => ({
          id: ref.id,
          label: ref.label,
          kind: ref.kind ?? "unknown",
          document_id: ref.documentId ?? null,
          chunk_id: ref.chunkId ?? null,
          page: ref.page ?? null,
          citation: ref.citation ?? null,
          url: ref.url ?? null,
          retrieval_method: ref.retrievalMethod ?? null,
          status: ref.status ?? "unverified",
          support_status: ref.supportStatus ?? "unverified",
        })),
      },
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

  transcribeAudio(caseId: string, sessionId: string, audio: Blob): Promise<{ transcript: string; languageCode?: string | null }> {
    const form = new FormData();
    form.append("audio", audio, "recording.webm");
    return request(`${base(caseId)}/${encodeURIComponent(sessionId)}/voice/transcribe`, { method: "POST", body: form, timeoutMs: 120_000 });
  },

  synthesizeSpeech(caseId: string, sessionId: string, voiceRole: "lawyer" | "judge" | "witness" | "evaluator", text: string): Promise<{ audioBase64: string; mimeType: string }> {
    return request(`${base(caseId)}/${encodeURIComponent(sessionId)}/voice/synthesize`, { method: "POST", body: { voice_role: voiceRole, text }, timeoutMs: 120_000 });
  },

  getSessionQuality(caseId: string, sessionId: string, signal?: AbortSignal): Promise<CourtroomQA> {
    return request(`${base(caseId)}/${encodeURIComponent(sessionId)}/quality`, { signal });
  },

  getSessionReport(caseId: string, sessionId: string, signal?: AbortSignal): Promise<CourtroomReport> {
    return request(`${base(caseId)}/${encodeURIComponent(sessionId)}/report`, { signal });
  },
};
