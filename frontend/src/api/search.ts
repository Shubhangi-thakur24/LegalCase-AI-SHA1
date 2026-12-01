import { request } from "./client";
import type { SearchRequest, SearchResponse } from "./types";

export const searchApi = {
  async search(caseId: string, payload: SearchRequest, signal?: AbortSignal): Promise<SearchResponse> {
    return request<SearchResponse>(
      `/cases/${encodeURIComponent(caseId)}/search`,
      {
        method: "POST",
        body: payload,
        signal,
        timeoutMs: 120_000,
      }
    );
  },
};

export type { SearchMode, SearchResultSource, SearchResponse, SearchRequest, SearchCapability } from "./types";

