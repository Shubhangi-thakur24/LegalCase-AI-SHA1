import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { documentsApi } from "@/api/documents";
import type { DocumentEntity } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { formatBytes, formatDate, isValidDate, titleCase } from "@/utils/format";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { useShell } from "@/components/layout/AppShell";
import { SectionTitle } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { EmptyState, InlineNotice, ResourceBoundary } from "@/components/ui/States";
import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";
import { EntityBadge, LanguageBadge, ProcessingStatus, entityLabel } from "@/components/legal/Badges";
import { SourceCard, evidenceToCitation } from "@/components/legal/SourceCard";
import { DocumentTextViewer } from "@/components/documents/DocumentTextViewer";
import { DocumentProcessingDetails } from "@/components/documents/DocumentProcessingDetails";
import { OriginalJudgmentViewer } from "@/components/documents/OriginalJudgmentViewer";

const PROCESSING_POLL_MS = 10_000;

function groupEntities(entities: DocumentEntity[]) {
  const groups = new Map<string, DocumentEntity[]>();
  for (const entity of entities) {
    const key = entity.type || "other";
    groups.set(key, [...(groups.get(key) ?? []), entity]);
  }
  return Array.from(groups.entries());
}

export default function DocumentViewerPage() {
  const caseDetail = useCase();
  const { documentId = "" } = useParams();
  const { setDocumentTitle } = useShell();
  const [pollProcessing, setPollProcessing] = useState(false);
  const [activeTab, setActiveTab] = useState<"extracted" | "original">("original");
  const resource = useResource(
    (signal) => documentsApi.get(caseDetail.id, documentId, signal),
    [caseDetail.id, documentId],
    {
      subject: "this document",
      pollMs: pollProcessing ? PROCESSING_POLL_MS : null,
    }
  );
  const document = resource.data;

  useEffect(() => {
    setDocumentTitle(document?.name ?? null);
    return () => setDocumentTitle(null);
  }, [document?.name, setDocumentTitle]);

  useEffect(() => {
    if (!document) return;
    setPollProcessing(document.status === "queued" || document.status === "processing");
  }, [document]);

  const groups = useMemo(() => groupEntities((document?.entities ?? []).map((e: any, idx: number) => ({ id: e.id || String(idx), name: e.name || e.value || '', type: e.type || 'entity', ...e }))), [document?.entities]);

  return (
    <div>
      <Link
        to={`/cases/${caseDetail.id}/documents`}
        className="inline-flex min-h-10 items-center gap-1.5 text-[12.5px] font-semibold text-muted transition-colors hover:text-ink"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
        Documents
      </Link>

      <div className="mt-3">
        <ResourceBoundary
          resource={resource}
          loadingLabel="Opening document"
          loading={
            <LegalObjectLoader
              label="Opening document"
              detail="Retrieving the document record and confirming access."
            />
          }
          notFound={
            <EmptyState
              title="Document not found"
              description="The document does not exist, is no longer available, or cannot be opened from this case."
              action={
                <ButtonLink to={`/cases/${caseDetail.id}/documents`} size="sm" variant="secondary">
                  Back to documents
                </ButtonLink>
              }
            />
          }
          forbidden={
            <AccessRestrictedState
              resource="this document"
              backTo={`/cases/${caseDetail.id}/documents`}
              backLabel="Back to documents"
            />
          }
        >
          {(current) => {
            const inProgress = current.status === "queued" || current.status === "processing";
            return (
              <>
                <header className="border-b border-line pb-5">
                  <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                    <div className="min-w-0">
                      <p className="eyebrow">{current.type ? titleCase(current.type) : "Document"}</p>
                      <h2 className="display mt-2 break-all text-[1.55rem] sm:break-words sm:text-[2rem]">{current.name}</h2>
                      <div className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-2 text-[12.5px] text-muted">
                        <ProcessingStatus status={current.status} />
                        {current.language && <LanguageBadge language={current.language} />}
                        {typeof current.pages === "number" && <span>{current.pages} {current.pages === 1 ? "page" : "pages"}</span>}
                        {typeof current.sizeBytes === "number" && <span>{formatBytes(current.sizeBytes)}</span>}
                        {isValidDate(current.uploadedAt) && <span>Uploaded {formatDate(current.uploadedAt)}</span>}
                        {isValidDate(current.processedAt) && <span>Processed {formatDate(current.processedAt)}</span>}
                      </div>
                    </div>
                    {inProgress && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={resource.reload}
                        leadingIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden />}
                      >
                        Check status
                      </Button>
                    )}
                  </div>
                </header>

                <div aria-live="polite" aria-atomic="true">
                  {inProgress && (
                    <InlineNotice tone="ai" className="mt-5">
                      The document service reports this document as {current.status}. Extracted information appears when it becomes available.
                    </InlineNotice>
                  )}
                  {current.status === "failed" && (
                    <InlineNotice tone="warning" className="mt-5">
                      Document processing did not complete. No retry action is available through the current document API.
                    </InlineNotice>
                  )}
                  {current.status === "needs_review" && (
                    <InlineNotice tone="warning" className="mt-5">
                      The document service marked this document for review. Compare extracted information with the source document before relying on it.
                    </InlineNotice>
                  )}
                </div>

                <div className="mt-8">
                  <div className="flex gap-2 border-b border-line mb-8">
                    <button
                      onClick={() => setActiveTab("extracted")}
                      className={`px-4 py-2 text-sm font-medium border-b-2 ${activeTab === "extracted" ? "border-ink text-ink" : "border-transparent text-muted hover:text-muted"}`}
                    >
                      Extracted Text
                    </button>
                    <button
                      onClick={() => setActiveTab("original")}
                      className={`px-4 py-2 text-sm font-medium border-b-2 ${activeTab === "original" ? "border-ink text-ink" : "border-transparent text-muted hover:text-muted"}`}
                    >
                      Original Judgment
                    </button>
                  </div>
                  {activeTab === "extracted" ? (
                    <div className="grid items-start gap-10 lg:grid-cols-12 lg:gap-12">
                      <div className="min-w-0 lg:col-span-8">
                        <DocumentTextViewer document={current} />
                        <p className="mt-3 text-[11.5px] leading-relaxed text-muted">
                          The original-file preview is unavailable. The panel above shows extracted text returned by document processing.
                        </p>
                      </div>

                      <aside className="min-w-0 space-y-9 lg:col-span-4">
                        <DocumentProcessingDetails document={current} />

                        <section aria-labelledby="document-entities">
                          <SectionTitle title={<span id="document-entities">Entities</span>} description="Entities returned by document processing." />
                          {groups.length === 0 ? (
                            <p className="mt-3 text-[13px] text-muted">No entities have been extracted from this document.</p>
                          ) : (
                            <div className="mt-4 space-y-4">
                              {groups.map(([type, entities]) => (
                                <div key={type}>
                                  <p className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">
                                    {entityLabel(type)} · {entities.length}
                                  </p>
                                  <div className="mt-2 flex flex-wrap gap-1.5">
                                    {entities.map((entity, index) => (
                                      <EntityBadge key={entity.id ?? `${type}-${index}-${entity.value}`} entity={entity} />
                                    ))}
                                  </div>
                                </div>
                              ))}
                            </div>
                          )}
                        </section>

                        <section aria-labelledby="document-evidence">
                          <SectionTitle title={<span id="document-evidence">Evidence references</span>} description="References returned for this document." />
                          {current.evidence && current.evidence.length > 0 ? (
                            <div className="mt-4 space-y-3">
                              {current.evidence.map((item, index) => (
                                <SourceCard
                                  key={item.id}
                                  citation={evidenceToCitation({ ...item, label: (item as any).label || (item as any).documentName || 'Evidence' })}
                                  caseId={caseDetail.id}
                                  index={index + 1}
                                />
                              ))}
                            </div>
                          ) : (
                            <p className="mt-3 text-[13px] leading-relaxed text-muted">No evidence references are available for this document.</p>
                          )}
                        </section>
                      </aside>
                    </div>
                  ) : (
                    <OriginalJudgmentViewer
                      document={current}
                      caseId={caseDetail.id}
                      sourceUrl={current.sourceUrl ?? ""}
                      citation={current.citation ?? ""}
                    />
                  )}
                </div>
              </>
            );
          }}
        </ResourceBoundary>
      </div>
    </div>
  );
}
