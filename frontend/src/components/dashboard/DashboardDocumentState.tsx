import { Link } from "react-router-dom";
import type { CaseDocument } from "@/api/types";
import type { Resource } from "@/hooks/useResource";
import { formatRelative } from "@/utils/format";
import { SectionTitle } from "@/components/layout/PageHeader";
import { ProcessingStatus } from "@/components/legal/Badges";
import { ErrorState, LoadingState } from "@/components/ui/States";

type DocumentResource = Resource<CaseDocument[]> & { reload: () => void };

export function DashboardDocumentState({ resource }: { resource: DocumentResource }) {
  if (resource.status === "loading" && resource.data === undefined) {
    return <LoadingState compact label="Checking document states" />;
  }
  if (resource.status === "error") {
    return <ErrorState error={resource.error} onRetry={resource.reload} compact />;
  }
  const data = resource.status === "success" || resource.status === "loading" ? resource.data : undefined;
  if (!data) return null;

  const processing = data.filter((document) => document.status === "queued" || document.status === "processing");
  const attention = data.filter((document) => document.status === "failed" || document.status === "needs_review");

  return (
    <div className="space-y-9">
      {processing.length > 0 && (
        <section aria-labelledby="document-processing">
          <SectionTitle
            title={<span id="document-processing">Document processing</span>}
            description="Current states reported by the document service."
            action={<Link to="/documents" className="link-brass">All documents</Link>}
          />
          <DocumentStateList documents={processing} />
        </section>
      )}

      <section aria-labelledby="attention-required">
        <SectionTitle
          title={<span id="attention-required">Attention required</span>}
          description="Documents that failed or are awaiting review."
          action={<Link to="/documents" className="link-brass">All documents</Link>}
        />
        {attention.length === 0 ? (
          <div className="border-l-2 border-success/55 py-1 pl-4">
            <p className="font-serif text-[16px] text-ink">You&apos;re all caught up.</p>
            <p className="mt-0.5 text-[12.5px] leading-relaxed text-muted">Nothing currently requires your attention.</p>
          </div>
        ) : (
          <DocumentStateList documents={attention} />
        )}
      </section>
    </div>
  );
}

function DocumentStateList({ documents }: { documents: CaseDocument[] }) {
  return (
    <ul className="divide-y divide-line-soft">
      {documents.map((document) => (
        <li key={document.id}>
          <Link
            to={`/cases/${document.caseId}/documents/${document.id}`}
            className="group block py-3 transition-colors hover:text-brass"
          >
            <div className="flex items-start justify-between gap-3">
              <p className="min-w-0 break-words font-serif text-[15.5px] text-ink transition-colors group-hover:text-brass">{document.name}</p>
              <ProcessingStatus status={document.status} />
            </div>
            {(document.caseTitle || document.uploadedAt) && (
              <p className="mt-1 text-[12px] text-muted">
                {document.caseTitle}
                {document.caseTitle && document.uploadedAt && " · "}
                {document.uploadedAt && formatRelative(document.uploadedAt)}
              </p>
            )}
          </Link>
        </li>
      ))}
    </ul>
  );
}