import { request } from "./client";

export interface ScholarlyAuthor {
  name: string;
  affiliation?: string;
  orcid?: string;
}

export interface ScholarlyPaper {
  id: string;
  title: string;
  authors: ScholarlyAuthor[];
  abstract?: string;
  publication_date?: string;
  venue?: string;
  doi?: string;
  keywords: string[];
  pdf_url?: string;
  source_url?: string;
  citation_count: number;
  open_access: boolean;
  provider: string;
  methodology?: string;
  findings?: string;
  references_count: number;
}

export interface ScholarlySearchResponse {
  query: string;
  total_results: number;
  page: number;
  page_size: number;
  results: ScholarlyPaper[];
  providers_searched: string[];
  retrieval_timestamp: string;
}

export const scholarlyApi = {
  async search(query: string, venue?: string, limit: number = 10, offset: number = 0, signal?: AbortSignal): Promise<ScholarlySearchResponse> {
    const params = new URLSearchParams({
      query,
      limit: String(limit),
      offset: String(offset),
    });
    if (venue) params.append("venue", venue);

    return request<ScholarlySearchResponse>(`/scholarly/search?${params.toString()}`, {
      method: "GET",
      signal,
      timeoutMs: 30_000,
    });
  },

  async getPaper(paperId: string, signal?: AbortSignal): Promise<ScholarlyPaper> {
    return request<ScholarlyPaper>(`/scholarly/papers/${encodeURIComponent(paperId)}`, {
      method: "GET",
      signal,
      timeoutMs: 30_000,
    });
  },
};
