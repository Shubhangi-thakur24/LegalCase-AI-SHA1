import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BookOpenText, ChevronRight, FileText, Landmark, MessagesSquare, ScrollText } from "lucide-react";
import { documentsApi } from "@/api/documents";
import { historyApi } from "@/api/history";
import { useResource } from "@/hooks/useResource";
import { formatDate, isValidDate } from "@/utils/format";
import { SectionTitle } from "@/components/layout/PageHeader";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { ErrorState, LoadingState, PendingApi } from "@/components/ui/States";
import { Pill, ProcessingStatus } from "@/components/legal/Badges";
import { CaseDocumentOverview } from "@/components/cases/CaseDocumentOverview";
import { CaseActivityOverview } from "@/components/cases/CaseActivityOverview";

const DOCUMENT_REFRESH_MS = 10_000;

export default function CaseOverviewPage() {
  const detail = useCase();
  const [pollDocuments, setPollDocuments] = useState(false);
  const docs = useResource((signal) => documentsApi.list(detail.id, signal), [detail.id], {
    subject: "this case's documents",
    pollMs: pollDocuments ? DOCUMENT_REFRESH_MS : null,
  });
  const activity = useResource(
    (signal) => historyApi.list({ caseId: detail.id, pageSize: 6, signal }),
    [detail.id],
    { subject: "activity for this case" }
  );
  const documentCount = docs.data ? docs.data.length : detail.documentCount;

  useEffect(() => {
    if (!docs.data) return;
    setPollDocuments(docs.data.some((document) => document.status === "queued" || document.status === "processing"));
  }, [docs.data]);

  const links = [
    { label: "Documents", to: "documents", Icon: FileText, count: documentCount },
    { label: "Analysis", to: "analysis", Icon: ScrollText },
    { label: "Similar cases", to: "similar-cases", Icon: BookOpenText },
    { label: "Ask about this case", to: "chat", Icon: MessagesSquare },
    { label: "Courtroom simulation", to: "courtroom", Icon: Landmark },
  ];

  const dates = [
    { label: "Filed", value: detail.filingDate },
    { label: "Next hearing", value: detail.nextHearing },
    { label: "Created", value: detail.createdAt },
  ].filter((item): item is { label: string; value: string } => isValidDate(item.value));

  return (
    <div className="grid gap-10 lg:grid-cols-12 lg:gap-12">
      <div className="space-y-10 lg:col-span-8">
        <section>
          <SectionTitle title="Summary" />
          {detail.description ? (
            <p className="mt-4 max-w-2xl whitespace-pre-line font-serif text-[17px] leading-relaxed text-ink/90">{detail.description}</p>
          ) : (
            <p className="mt-4 text-[13.5px] text-muted">No background has been added to this case.</p>
          )}
          {(detail.caseType || detail.jurisdiction) && (
            <dl className="mt-6 grid gap-5 sm:grid-cols-2">
              {detail.caseType && (
                <div>
                  <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">Type of matter</dt>
                  <dd className="mt-1 text-[14px] text-ink">{detail.caseType}</dd>
                </div>
              )}
              {detail.jurisdiction && (
                <div>
                  <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">Jurisdiction</dt>
                  <dd className="mt-1 text-[14px] text-ink">{detail.jurisdiction}</dd>
                </div>
              )}
            </dl>
          )}
        </section>

        <section>
          {docs.status === "loading" && docs.data === undefined && <LoadingState label="Loading documents" />}
          {docs.status === "error" && docs.error.kind === "not_connected" && (
            <PendingApi>Document totals and processing states come from the document service.</PendingApi>
          )}
          {docs.status === "error" && docs.error.kind !== "not_connected" && (
            <ErrorState error={docs.error} onRetry={docs.reload} />
          )}
          {(docs.status === "success" || (docs.status === "loading" && docs.data)) && docs.data && (
            <CaseDocumentOverview caseId={detail.id} documents={docs.data} />
          )}
        </section>

        <section>
          <SectionTitle title="Parties" />
          {detail.parties && detail.parties.length > 0 ? (
            <dl className="mt-4 grid gap-5 sm:grid-cols-2">
              {detail.parties.map((party, index) => (
                <div key={`${party.role}-${index}`}>
                  <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">{party.role}</dt>
                  <dd className="mt-1 font-serif text-[17px] text-ink">{party.name}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="mt-4 text-[13.5px] text-muted">No parties have been recorded.</p>
          )}
        </section>

        {dates.length > 0 && (
          <section>
            <SectionTitle title="Key dates" />
            <dl className="mt-4 grid gap-5 sm:grid-cols-3">
              {dates.map((item) => (
                <div key={item.label}>
                  <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">{item.label}</dt>
                  <dd className="mt-1 font-serif text-[17px] text-ink">{formatDate(item.value)}</dd>
                </div>
              ))}
            </dl>
          </section>
        )}

        {detail.tags && detail.tags.length > 0 && (
          <section>
            <SectionTitle title="Tags" />
            <div className="mt-4 flex flex-wrap gap-2">
              {detail.tags.map((tag) => (
                <Pill key={tag}>{tag}</Pill>
              ))}
            </div>
          </section>
        )}
      </div>

      <aside className="space-y-10 lg:col-span-4">
        <section>
          <SectionTitle title="In this case" />
          <ul className="mt-1 divide-y divide-line-soft">
            {links.map(({ label, to, Icon, count }) => (
              <li key={to}>
                <Link to={`/cases/${detail.id}/${to}`} className="group flex items-center gap-3 py-3 text-[13.5px] text-ink transition-colors hover:text-brass">
                  <Icon className="h-4 w-4 text-brass" aria-hidden />
                  <span className="flex-1">{label}</span>
                  {typeof count === "number" && <span className="text-[12px] text-muted">{count}</span>}
                  <ChevronRight className="h-3.5 w-3.5 text-line transition-transform group-hover:translate-x-0.5 group-hover:text-brass" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        </section>

        {(docs.status === "success" || (docs.status === "loading" && docs.data)) && (() => {
          const items = docs.data ?? [];
          const attention = items.filter((doc) => doc.status === "failed" || doc.status === "needs_review");
          return (
            <section>
              <SectionTitle title="Needs attention" description="Documents that failed or need review." />
              <div className="mt-3">
                {items.length === 0 ? (
                  <p className="py-2 text-[13.5px] text-muted">No documents uploaded yet.</p>
                ) : attention.length === 0 ? (
                  <p className="py-2 text-[13.5px] text-muted">Nothing currently requires review.</p>
                ) : (
                  <ul className="divide-y divide-line-soft">
                    {attention.map((doc) => (
                      <li key={doc.id}>
                        <Link to={`/cases/${detail.id}/documents/${doc.id}`} className="flex items-center justify-between gap-3 py-3 text-[13.5px] text-ink transition-colors hover:text-brass">
                          <span className="min-w-0 break-words font-serif text-[15px]">{doc.name}</span>
                          <ProcessingStatus status={doc.status} />
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </section>
          );
        })()}

        <CaseActivityOverview resource={activity} />
      </aside>
    </div>
  );
}
