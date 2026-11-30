import { documentsApi } from "@/api/documents";
import { useResource } from "@/hooks/useResource";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { PageHeader, SectionTitle } from "@/components/layout/PageHeader";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/States";
import { buildCaseAnalytics } from "@/utils/caseAnalytics";

const METRICS = [
  { key: "processed", label: "Processed" },
  { key: "inProgress", label: "Queued or processing" },
  { key: "needsReview", label: "Needs review" },
  { key: "failed", label: "Failed" },
] as const;

export default function CaseAnalyticsPage() {
  const caseRecord = useCase();
  const resource = useResource(
    (signal) => documentsApi.list(caseRecord.id, signal),
    [caseRecord.id],
    { subject: "documents for this case" }
  );

  return (
    <div>
      <PageHeader
        eyebrow="Case analytics"
        title="Document activity, from verified records."
        description="Counts are calculated from the case document list. No processing rates, legal predictions, or inferred evidence totals are shown."
      />

      <div className="mt-7">
        {resource.status === "loading" && <LoadingState label="Loading document analytics" />}
        {resource.status === "error" && <ErrorState error={resource.error} onRetry={resource.reload} />}
        {resource.status === "success" && resource.data.length === 0 && (
          <EmptyState
            title="No documents to measure"
            description="Analytics will appear when this case has documents in the case document service."
          />
        )}
        {resource.status === "success" && resource.data.length > 0 && (() => {
          const analytics = buildCaseAnalytics(resource.data);
          const maximum = Math.max(...METRICS.map(({ key }) => analytics[key]));
          return (
            <div className="space-y-7">
              <section aria-labelledby="document-total">
                <SectionTitle title={<span id="document-total">Documents in this case</span>} />
                <p className="mt-4 font-serif text-4xl text-ink" aria-label={`${analytics.totalDocuments} total documents`}>
                  {analytics.totalDocuments}
                </p>
                <p className="mt-1 text-[12.5px] text-muted">Total records returned by the case document list.</p>
              </section>

              <section aria-labelledby="processing-breakdown">
                <SectionTitle
                  title={<span id="processing-breakdown">Processing status</span>}
                  description="Each listed document is counted once, using its current status."
                />
                <ul aria-label="Document counts by processing status" className="mt-5 space-y-5">
                  {METRICS.map(({ key, label }) => {
                    const count = analytics[key];
                    const width = maximum > 0 ? `${(count / maximum) * 100}%` : "0%";
                    return (
                      <li key={key}>
                        <div className="flex items-baseline justify-between gap-4">
                          <span className="text-[13px] text-ink">{label}</span>
                          <span className="font-serif text-lg text-ink" aria-label={`${count} ${label.toLowerCase()}`}>
                            {count}
                          </span>
                        </div>
                        <div
                          className="mt-2 h-2 border border-line bg-ivory"
                          role="img"
                          aria-label={`${label}: ${count} of ${analytics.totalDocuments} documents`}
                        >
                          <div className="h-full bg-brass" style={{ width }} />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </section>

              <p className="border-l-2 border-line py-1 pl-3 text-[11.5px] leading-relaxed text-muted">
                Source: the authenticated GET /cases/{caseRecord.id}/documents response. Counts reflect the current
                response only; processing times and extracted-entity totals are not provided by this list.
              </p>
            </div>
          );
        })()}
      </div>
    </div>
  );
}
