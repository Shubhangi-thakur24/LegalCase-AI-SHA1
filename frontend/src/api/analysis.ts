import { request } from "./client";
import type { AnalysisReport } from "./types";

/**
 * GET  /cases/{id}/analysis   → AnalysisReport (404 when none has been generated)
 * POST /cases/{id}/analysis   → AnalysisReport with status "pending" | "ready"
 */
export const analysisApi = {
  get(caseId: string, signal?: AbortSignal, language?: "en" | "hi"): Promise<AnalysisReport> {
    const qs = language ? `?language=${encodeURIComponent(language)}` : "";
    return request<AnalysisReport>(`/cases/${encodeURIComponent(caseId)}/analysis${qs}`, { signal });
  },

  generate(caseId: string, language: "en" | "hi"): Promise<AnalysisReport> {
    return request<AnalysisReport>(`/cases/${encodeURIComponent(caseId)}/analysis`, {
      method: "POST",
      body: { language },
      timeoutMs: 120_000,
    });
  },
};
