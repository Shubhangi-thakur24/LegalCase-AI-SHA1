import { request, toList, withQuery } from "./client";
import type { ResearchResult } from "./types";

export interface ResearchParams {
  q: string;
  type?: string;
  language?: string;
  signal?: AbortSignal;
}

/** GET /research?q=&type=&language= → ResearchResult[] (public legal sources only) */
export const researchApi = {
  async search({ q, type, language, signal }: ResearchParams): Promise<ResearchResult[]> {
    const data = await request<unknown>(withQuery("/research", { q, type: type || undefined, language: language || undefined }), {
      signal,
      timeoutMs: 60_000,
    });
    return toList<ResearchResult>(data);
  },
};
