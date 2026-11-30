import type { AnalysisReport, CaseDetail } from "@/api/types";

export function createAnalysisExportBlob(caseRecord: CaseDetail, report: AnalysisReport): Blob {
  if (report.caseId !== caseRecord.id) {
    throw new Error("The analysis service returned a report for another case.");
  }
  if (report.status !== "ready") {
    throw new Error(
      report.status === "pending"
        ? "The case analysis is still in progress. Wait for it to finish, then retry the export."
        : report.failureReason || "A completed analysis report is not available to export."
    );
  }
  return new Blob([JSON.stringify({ case: caseRecord, analysis: report }, null, 2)], {
    type: "application/json;charset=utf-8",
  });
}
