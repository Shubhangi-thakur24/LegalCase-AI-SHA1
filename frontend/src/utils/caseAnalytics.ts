import type { CaseDocument } from "@/api/types";

export interface CaseAnalytics {
  totalDocuments: number;
  processed: number;
  inProgress: number;
  needsReview: number;
  failed: number;
}

export function buildCaseAnalytics(documents: CaseDocument[]): CaseAnalytics {
  return documents.reduce<CaseAnalytics>(
    (counts, document) => {
      counts.totalDocuments += 1;
      if (document.status === "processed") counts.processed += 1;
      else if (document.status === "queued" || document.status === "processing") counts.inProgress += 1;
      else if (document.status === "needs_review") counts.needsReview += 1;
      else if (document.status === "failed") counts.failed += 1;
      return counts;
    },
    { totalDocuments: 0, processed: 0, inProgress: 0, needsReview: 0, failed: 0 }
  );
}
