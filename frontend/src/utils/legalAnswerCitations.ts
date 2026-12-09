import type { Citation } from "@/api/types";
import type { LiveLegalSearchResult } from "@/api/research";

function safeSourceUrl(value?: string | null): string | null {
  if (!value) return null;
  if (value.startsWith("/") && !value.startsWith("//")) return value;
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol) && !url.username && !url.password ? url.href : null;
  } catch {
    return null;
  }
}

export function liveAnswerCitations(results: LiveLegalSearchResult[]): Citation[] {
  return results
    .filter((result) => result.hasReadableDocument && Boolean(result.fullText || result.excerpt))
    .slice(0, 10)
    .map((result, index) => ({
      id: String(index + 1),
      label: String(index + 1),
      kind: "legal_source",
      documentName: result.title,
      url: safeSourceUrl(result.officialReferenceUrl || result.sourceUrl),
    }));
}
