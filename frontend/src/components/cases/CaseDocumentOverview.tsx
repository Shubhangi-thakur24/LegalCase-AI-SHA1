import { Link } from "react-router-dom";
import type { CaseDocument } from "@/api/types";
import { SectionTitle } from "@/components/layout/PageHeader";
import { ProcessingStatus } from "@/components/legal/Badges";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/States";

/** Backend-derived document totals and current processing states for one case. */
export function CaseDocumentOverview({ caseId, documents }: { caseId: string; documents: CaseDocument[] }) {
  if (documents.length === 0) {
    return (
      <section aria-labelledby="case-documents-overview">
        <SectionTitle title={<span id="case-documents-overview">Documents</span>} />
        <EmptyState
          compact
          className="mt-4"
          title="No documents have been added to this case yet."
          description="Upload a legal document to begin extraction and case-specific analysis."
          action={
            <ButtonLink to={`/cases/${caseId}/documents`} size="sm">
              Upload document
            </ButtonLink>
          }
        />
      </section>
    );
  }

  const processed = documents.filter((document) => document.status === "processed").length;
  const processing = documents.filter((document) => document.status === "queued" || document.status === "processing");
  const attention = documents.filter((document) => document.status === "failed" || document.status === "needs_review").length;

  return (
    <section aria-labelledby="case-documents-overview">
      <SectionTitle
        title={<span id="case-documents-overview">Documents</span>}
        description="Current totals and processing states for this case."
        action={
          <Link to={`/cases/${caseId}/documents`} className="link-brass">
            Open documents
          </Link>
        }
      />

      <dl className="mt-4 grid grid-cols-2 gap-px border border-line bg-line sm:grid-cols-4">
        <Metric label="Total" value={documents.length} />
        <Metric label="Processed" value={processed} />
        <Metric label="In progress" value={processing.length} />
        <Metric label="Attention" value={attention} />
      </dl>

      {processing.length > 0 && (
        <div className="mt-5">
          <p className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">Currently processing</p>
          <ul className="mt-2 divide-y divide-line-soft">
            {processing.map((document) => (
              <li key={document.id}>
                <Link
                  to={`/cases/${caseId}/documents/${document.id}`}
                  className="flex items-center justify-between gap-3 py-3 text-[13.5px] transition-colors hover:text-brass"
                >
                  <span className="min-w-0 break-words font-serif text-[15.5px] text-ink">{document.name}</span>
                  <ProcessingStatus status={document.status} />
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <div className="bg-paper px-4 py-4">
      <dt className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">{label}</dt>
      <dd className="mt-1 font-serif text-[1.6rem] leading-none text-ink">{value}</dd>
    </div>
  );
}