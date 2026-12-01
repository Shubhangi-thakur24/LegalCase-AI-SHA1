import { useState } from "react";
import { ExternalLink, FileText } from "lucide-react";
import { resolveLegalDocumentUrl } from "@/api/library";
import { similarCasesApi } from "@/api/similarCases";
import { IntegratedLegalReaderModal } from "@/components/research/IntegratedLegalReaderModal";
import { useResource } from "@/hooks/useResource";
import { formatDate } from "@/utils/format";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { Button, ButtonLink } from "@/components/ui/Button";
import { LegalProvisionBadge, Pill, PrivacyBadge } from "@/components/legal/Badges";

/**
 * The backend's relevance score has no documented scale, so it is shown as the raw
 * retrieval-relevance value — never converted to a percentage, and never framed as
 * a legal outcome or probability. The raw number is displayed verbatim because the
 * backend's score scale (0–1 vs 0–100) is not part of the contract.
 */
function RelevanceValue({ value }: { value: number | string | null | undefined }) {
  if (value === undefined || value === null || Number.isNaN(Number(value))) {
    return <span className="text-[12px] text-muted">Not provided</span>;
  }
  return <span className="font-mono text-[14px] font-semibold text-ink">{String(value)}</span>;
}

export default function SimilarCasesPage() {
  const detail = useCase();
  const resource = useResource((signal) => similarCasesApi.list(detail.id, signal), [detail.id], { subject: "similar cases" });
  const [readerDocId, setReaderDocId] = useState<string | null>(null);
  const [resolvingId, setResolvingId] = useState<string | null>(null);
  const [resolveError, setResolveError] = useState<string | null>(null);

  const openSimilarCase = async (id: string, title: string, url?: string | null) => {
    if (!url || resolvingId) return;
    setResolvingId(id);
    setResolveError(null);
    try {
      const resolved = await resolveLegalDocumentUrl(url, title);
      setReaderDocId(resolved.doc_id);
    } catch (err) {
      setResolveError(err instanceof Error ? err.message : "Could not retrieve original document.");
    } finally {
      setResolvingId(null);
    }
  };

  return (
    <div>
      <div className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Similar cases</p>
          <h2 className="mt-2 font-serif text-[1.7rem] font-medium leading-tight text-ink">Similar Cases</h2>
          <p className="mt-2 max-w-xl text-[13.5px] leading-relaxed text-muted">
            Legally relevant materials retrieved by semantic similarity to this case. These are{" "}
            <span className="font-semibold text-ink">retrieval results, not predictions</span> — a similar result is not
            binding precedent or a prediction of outcome.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Pill tone="walnut">Retrieval, not prediction</Pill>
          <PrivacyBadge level="public" />
        </div>
      </div>

      <div className="mt-6">
        <ResourceBoundary
          resource={resource}
          loadingLabel="Searching for similar cases"
          isEmpty={(items) => items.length === 0}
          empty={
            <EmptyState
              className="mt-6"
              title="No similar cases found"
              description="No sufficiently relevant retrieval results are currently available for this case. Upload documents or generate an analysis, then check again."
              action={
                <ButtonLink to={`/cases/${detail.id}`} size="sm" variant="secondary">
                  Back to case
                </ButtonLink>
              }
            />
          }
        >
          {(items) => (
            <>
              <p className="mb-1 text-[12px] text-muted">
                {items.length} {items.length === 1 ? "result" : "results"} · ranked by retrieval relevance
              </p>
              <ol className="divide-y divide-line">
                {items.map((item, index) => (
                  <li key={item.id} className="grid gap-5 py-6 md:grid-cols-12 md:gap-8">
                    <div className="min-w-0 md:col-span-8">
                      <div className="flex flex-wrap items-center gap-2">
                        <span aria-hidden className="font-serif text-[13px] italic text-muted">
                          {String(index + 1).padStart(2, "0")}
                        </span>
                        <Pill tone="walnut">Retrieved case</Pill>
                      </div>
                      <h3 className="mt-2 font-serif text-[21px] leading-snug text-ink">
                        {item.url ? (
                          <a
                            href={item.url}
                            target="_blank"
                            rel="noreferrer"
                            className="transition-colors hover:text-brass"
                            aria-label={`Open ${item.title} in a new tab`}
                          >
                            {item.title}
                            <span className="sr-only"> (opens in a new tab)</span>
                          </a>
                        ) : (
                          item.title
                        )}
                      </h3>
                      {(item.court || item.date || item.citation) && (
                        <p className="mt-1 text-[12.5px] text-muted">
                          {[item.court, item.date ? formatDate(item.date) : null, item.citation].filter(Boolean).join(" · ")}
                        </p>
                      )}
                      {item.provisions && item.provisions.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-1.5">
                        {item.provisions.map((provision, index) => (
                            <LegalProvisionBadge key={`${item.id}-provision-${index}`} provision={typeof provision === "string" ? provision : [provision.provision || provision.section, provision.act].filter(Boolean).join(" · ") || "Provision"} />
                          ))}
                        </div>
                      )}
                      {item.reason && (
                        <p className="mt-3 max-w-2xl text-[13.5px] leading-relaxed text-ink/85">
                          <span className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-muted">
                            Why it was retrieved ·{" "}
                          </span>
                          {item.reason}
                        </p>
                      )}
                      {item.excerpt && (
                        <blockquote className="mt-3 max-w-2xl border-l-2 border-line pl-3 font-serif text-[15px] italic leading-relaxed text-ink/80">
                          <span className="text-[10px] font-semibold not-italic uppercase tracking-[0.14em] text-muted">
                            Source excerpt ·{" "}
                          </span>
                          “{item.excerpt}”
                        </blockquote>
                      )}
                      {item.comparison?.overall_assessment && (
                        <p className="mt-3 max-w-2xl border-l-2 border-navy/30 pl-3 text-[13px] leading-relaxed text-ink/80">
                          <span className="font-semibold">AI comparison · </span>{item.comparison.overall_assessment}
                        </p>
                      )}
                    </div>

                    <div className="space-y-4 md:col-span-4 md:pl-4">
                      <div>
                        <p className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-muted">
                          Retrieval relevance
                        </p>
                        <div className="mt-1.5">
                      <RelevanceValue value={item.relevance} />
                        </div>
                      </div>
                      {(item.source || item.url) && (
                        <div>
                          <p className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-muted">Source</p>
                          <p className="mt-1 text-[12.5px] text-muted">{item.source || "Not provided"}</p>
                          {item.url && (
                            <div className="mt-2 flex flex-wrap items-center gap-3">
                              <Button
                                type="button"
                                size="sm"
                                variant="secondary"
                                loading={resolvingId === item.id}
                                onClick={() => void openSimilarCase(item.id, item.title, item.url)}
                                leadingIcon={<FileText className="h-3.5 w-3.5" />}
                              >
                                Read Original Document
                              </Button>
                              <a
                                href={item.url}
                                target="_blank"
                                rel="noreferrer"
                                aria-label={`View source ${item.source} in a new tab`}
                                className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-ink transition-colors hover:text-brass"
                              >
                                Open Original Source
                                <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                                <span className="sr-only">(opens in a new tab)</span>
                              </a>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            </>
          )}
        </ResourceBoundary>
      </div>
      {resolveError && (
        <p role="alert" className="mt-3 text-sm text-rose-700">{resolveError}</p>
      )}
      <IntegratedLegalReaderModal
        docId={readerDocId}
        activeCaseId={detail.id}
        onClose={() => setReaderDocId(null)}
      />
    </div>
  );
}
