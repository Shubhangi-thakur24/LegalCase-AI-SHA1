import { request } from "./client";

export interface LegalNewsArticle {
  id: string; headline: string; url: string; imageUrl: string | null; publisher: string; publishedAt: string | null;
  retrievedAt: string; category: string; description: string | null; summary: string | null;
  whyItMatters: string | null; summaryIsAi: boolean; sourceType: string;
}
export interface LegalNewsResponse {
  items: LegalNewsArticle[]; status: "healthy" | "refreshing" | "unavailable" | "pending";
  lastUpdated: string | null; lastErrorAt: string | null;
}
export const legalNewsApi = {
  latest: (signal?: AbortSignal, retry = false) => request<LegalNewsResponse>(`/legal-news?limit=12${retry ? "&retry=true" : ""}`, { signal }),
  refresh: () => request<{ status: string }>("/legal-news/refresh", { method: "POST" }),
};
