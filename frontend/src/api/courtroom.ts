import { request, toList } from "./client";
import type { CourtroomQA, CourtroomReport, CourtroomSession, CourtroomVoicePreferences } from "./types";

const base = (caseId: string) => `/cases/${encodeURIComponent(caseId)}/courtroom/sessions`;

export type VoiceRole =
  | "lawyer"
  | "judge"
  | "opposing_counsel"
  | "witness"
  | "legal_research"
  | "court_clerk"
  | "evaluator";

function serializeVoicePreferences(prefs?: Partial<CourtroomVoicePreferences> | null) {
  if (!prefs) return undefined;
  return {
    language_preference: prefs.languagePreference ?? "auto",
    accent: prefs.accent ?? "en-IN",
    voice_gender: prefs.voiceGender ?? "female",
    voice_style: prefs.voiceStyle ?? "formal",
    speaking_rate: prefs.speakingRate ?? 1.0,
    agent_voice_variation: prefs.agentVoiceVariation ?? true,
    camera_enabled: prefs.cameraEnabled ?? false,
  };
}

/**
 * Courtroom sessions, Adaptive Indian Voice settings, previews, and live controls.
 */
export const courtroomApi = {
  async listSessions(caseId: string, signal?: AbortSignal): Promise<CourtroomSession[]> {
    const data = await request<unknown>(base(caseId), { signal });
    return toList<CourtroomSession>(data).map((session) => ({ ...session, rounds: session.rounds ?? [] }));
  },

  createSession(
    caseId: string,
    payload: {
      position: "petitioner" | "respondent";
      roundsCount?: number;
      roundSeconds?: number;
      participants?: Record<string, boolean>;
      voicePreferences?: Partial<CourtroomVoicePreferences> | null;
    }
  ): Promise<CourtroomSession> {
    return request<CourtroomSession>(base(caseId), {
      method: "POST",
      body: {
        position: payload.position,
        rounds_count: payload.roundsCount ?? 3,
        round_seconds: payload.roundSeconds ?? 180,
        participants: payload.participants ?? undefined,
        voice_preferences: serializeVoicePreferences(payload.voicePreferences),
      },
    });
  },

  async getSession(caseId: string, sessionId: string, signal?: AbortSignal): Promise<CourtroomSession> {
    const session = await request<CourtroomSession>(`${base(caseId)}/${encodeURIComponent(sessionId)}`, { signal });
    return { ...session, rounds: session.rounds ?? [] };
  },

  async submitArgument(
    caseId: string,
    sessionId: string,
    payload: {
      content: string;
      requestId: string;
      inputSource?: "typed" | "voice";
      inputLanguage?: "en" | "hi" | "mixed" | "unknown";
      responseLanguage?: "en" | "hi";
      recognitionLocale?: string | null;
      languageDetectionMethod?: "script_heuristic" | "recognizer_locale" | "provider" | "unknown";
      sourceReferences?: Array<{
        id: string;
        label: string;
        kind?: string;
        documentId?: string;
        chunkId?: string;
        citation?: string;
        url?: string;
        page?: number;
        retrievalMethod?: string;
        status?: string;
        supportStatus?: string;
      }>;
    }
  ): Promise<CourtroomSession> {
    const session = await request<CourtroomSession>(`${base(caseId)}/${encodeURIComponent(sessionId)}/arguments`, {
      method: "POST",
      body: {
        content: payload.content,
        request_id: payload.requestId,
        input_source: payload.inputSource ?? "typed",
        input_language: payload.inputLanguage ?? "unknown",
        ...(payload.responseLanguage ? { response_language: payload.responseLanguage } : {}),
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

  transcribeAudio(
    caseId: string,
    sessionId: string,
    audio: Blob
  ): Promise<{ transcript: string; languageCode?: string | null; detectedLanguage?: string; provider?: string }> {
    const form = new FormData();
    form.append("audio", audio, "recording.webm");
    return request(`${base(caseId)}/${encodeURIComponent(sessionId)}/voice/transcribe`, {
      method: "POST",
      body: form,
      timeoutMs: 120_000,
    });
  },

  transcribeStandalone(
    audio: Blob,
    languageHint = "auto"
  ): Promise<{ transcript: string; detectedLanguage?: string; provider?: string }> {
    const form = new FormData();
    form.append("audio", audio, "recording.webm");
    return request(`/courtroom/voice/transcribe?language_hint=${encodeURIComponent(languageHint)}`, {
      method: "POST",
      body: form,
      timeoutMs: 120_000,
    });
  },

  synthesizeSpeech(
    caseId: string,
    sessionId: string,
    voiceRole: VoiceRole,
    text: string,
    opts?: {
      voicePreferences?: Partial<CourtroomVoicePreferences> | null;
      turnId?: string;
      detectedLanguage?: "en" | "hi" | "mixed" | "unknown";
      signal?: AbortSignal;
    }
  ): Promise<{
    audioBase64: string;
    mimeType: string;
    provider?: string;
    voiceId?: string | null;
    language?: string;
    accent?: string;
    cancelled?: boolean;
  }> {
    return request(`${base(caseId)}/${encodeURIComponent(sessionId)}/voice/synthesize`, {
      method: "POST",
      signal: opts?.signal,
      body: {
        voice_role: voiceRole,
        text,
        voice_preferences: serializeVoicePreferences(opts?.voicePreferences),
        turn_id: opts?.turnId ?? null,
        detected_language: opts?.detectedLanguage ?? null,
      },
      timeoutMs: 120_000,
    });
  },

  interruptSpeech(caseId: string, sessionId: string, turnId?: string): Promise<{ interrupted: boolean }> {
    return request(`${base(caseId)}/${encodeURIComponent(sessionId)}/voice/interrupt`, {
      method: "POST",
      body: { turn_id: turnId ?? null },
    });
  },

  getVoiceStatus(signal?: AbortSignal): Promise<{
    providers: Record<string, any>;
    verifiedIndianVoices: Array<{ id: string; label: string; gender: string; provider: string; accents: string[]; tone?: string }>;
    accents: Array<{ id: string; label: string }>;
    genders: Array<{ id: string; label: string }>;
    styles: Array<{ id: string; label: string }>;
    savedPreferences: CourtroomVoicePreferences;
    features: Record<string, boolean>;
  }> {
    return request("/courtroom/voice/status", { signal });
  },

  saveVoicePreferences(prefs: Partial<CourtroomVoicePreferences>): Promise<{ saved: boolean; voicePreferences: CourtroomVoicePreferences }> {
    return request("/courtroom/voice/preferences", {
      method: "PUT",
      body: serializeVoicePreferences(prefs),
    });
  },

  updateSessionVoicePreferences(
    caseId: string,
    sessionId: string,
    prefs: Partial<CourtroomVoicePreferences>
  ): Promise<{ saved: boolean; voicePreferences: CourtroomVoicePreferences }> {
    return request(`/cases/${encodeURIComponent(caseId)}/courtroom/sessions/${encodeURIComponent(sessionId)}/voice-preferences`, {
      method: "PATCH",
      body: serializeVoicePreferences(prefs),
    });
  },

  previewVoice(
    payload: {
      text?: string;
      role?: VoiceRole;
      voicePreferences?: Partial<CourtroomVoicePreferences>;
    },
    signal?: AbortSignal
  ): Promise<{
    audioBase64: string;
    mimeType: string;
    provider?: string;
    voiceId?: string | null;
    language?: string;
    accent?: string;
    sampleText?: string;
  }> {
    return request("/courtroom/voice/preview", {
      method: "POST",
      signal,
      body: {
        text: payload.text ?? null,
        role: payload.role ?? "judge",
        voice_preferences: serializeVoicePreferences(payload.voicePreferences),
      },
      timeoutMs: 60_000,
    });
  },

  getSessionQuality(caseId: string, sessionId: string, signal?: AbortSignal): Promise<CourtroomQA> {
    return request(`${base(caseId)}/${encodeURIComponent(sessionId)}/quality`, { signal });
  },

  getSessionReport(caseId: string, sessionId: string, signal?: AbortSignal): Promise<CourtroomReport> {
    return request(`${base(caseId)}/${encodeURIComponent(sessionId)}/report`, { signal });
  },
};
