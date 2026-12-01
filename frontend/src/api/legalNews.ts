import { request } from "./client";

export interface LegalNewsArticle {
  id: string; headline: string; url: string; publisher: string; publishedAt: string | null;
  retrievedAt: string; category: string; description: string | null; summary: string | null;
  whyItMatters: string | null; summaryIsAi: boolean; sourceType: string;
}
export interface LegalNewsResponse {
  items: LegalNewsArticle[]; status: "healthy" | "refreshing" | "unavailable" | "pending";
  lastUpdated: string | null; lastErrorAt: string | null;
}
export const legalNewsApi = {
  latest: (signal?: AbortSignal) => request<LegalNewsResponse>("/legal-news?limit=12", { signal }),
  refresh: () => request<{ status: string }>("/legal-news/refresh", { method: "POST" }),
};
