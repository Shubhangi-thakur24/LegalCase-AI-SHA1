import { request, toList } from "./client";
import type { SimilarCase } from "./types";

/** GET /cases/{id}/similar → SimilarCase[] */
export const similarCasesApi = {
  async list(caseId: string, signal?: AbortSignal): Promise<SimilarCase[]> {
    const data = await request<unknown>(`/cases/${encodeURIComponent(caseId)}/similar`, { signal });
    return toList<SimilarCase>(data);
  },
};
