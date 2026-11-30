import { Link } from "react-router-dom";
import { Plus, AlertTriangle, Clock3, FileSearch, FolderOpen } from "lucide-react";
import { casesApi } from "@/api/cases";
import { documentsApi } from "@/api/documents";
import { historyApi } from "@/api/history";
import { dataServiceConnected } from "@/api/client";
import { useResource } from "@/hooks/useResource";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, NotConnectedState, ResourceBoundary } from "@/components/ui/States";
import { DashboardLoading } from "@/components/dashboard/DashboardLoading";
import { ActivityList } from "@/components/legal/Lists";

const DOCUMENT_REFRESH_MS = 15_000;

export default function DashboardPage() {
  const cases = useResource(
    (signal) => casesApi.list({ status: "active", pageSize: 20, signal }),
    [],
    { enabled: dataServiceConnected, subject: "your active cases" }
  );

  const activity = useResource(
    (signal) => historyApi.list({ pageSize: 6, signal }),
    [],
    { enabled: dataServiceConnected, subject: "recent workspace activity" }
  );

  const attentionDocs = useResource(
    (signal) => documentsApi.listAcrossCases(
      { status: ["failed", "needs_review"], pageSize: 10 },
      signal
    ),
    [],
    {
      enabled: dataServiceConnected,
      subject: "document review alerts",
      pollMs: DOCUMENT_REFRESH_MS,
    }
  );

  const initiallyLoading = dataServiceConnected
    && cases.status === "loading" && cases.data === undefined;

  const attentionItems = attentionDocs.data ?? [];
  const hasAttention = attentionItems.length > 0;

  return (
    <ContentContainer>
      {/* Top Header Bar */}
      <div className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Chambers Workspace</p>
          <div className="mt-1.5 flex items-center gap-3">
            <h1 className="display text-[1.9rem] sm:text-[2.25rem]">
              Your workspace
            </h1>
            {cases.status === "success" && (
              <span className="rounded-[3px] border border-line bg-paper px-2.5 py-0.5 text-[11.5px] font-medium text-muted">
                {cases.data.total} {cases.data.total === 1 ? "matter" : "matters"}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <ButtonLink to="/research" size="sm" variant="secondary">
            Legal Research
          </ButtonLink>
          <ButtonLink to="/courtroom" size="sm" variant="secondary">
            Courtroom
          </ButtonLink>
          <ButtonLink
            to="/cases/new"
            size="sm"
            leadingIcon={<Plus className="h-3.5 w-3.5" aria-hidden />}
          >
            New case
          </ButtonLink>
        </div>
      </div>

      {!dataServiceConnected ? (
        <NotConnectedState className="mt-8" />
      ) : initiallyLoading ? (
        <DashboardLoading />
      ) : (
        <div className="mt-6 space-y-8">
          {/* Conditional Alert Banner (0 height when caught up) */}
          {hasAttention && (
            <div className="alert-strip flex items-center justify-between rounded-[4px] border border-warning/35 border-l-[3px] border-l-warning bg-warning-soft/75 px-4 py-3 text-[13px] text-ink transition-all">
              <div className="flex items-center gap-2.5 min-w-0">
                <AlertTriangle className="h-4 w-4 shrink-0 text-warning" aria-hidden />
                <span className="truncate">
                  <strong>{attentionItems.length} {attentionItems.length === 1 ? "document requires" : "documents require"} attention:</strong>{" "}
                  {attentionItems[0]?.name}
                  {attentionItems.length > 1 ? ` and ${attentionItems.length - 1} more` : ""}
                </span>
              </div>
              <Link
                to="/documents"
                className="ml-3 shrink-0 text-[12px] font-semibold text-walnut transition-colors hover:text-ink hover:underline"
              >
                Review documents
              </Link>
            </div>
          )}
          {attentionDocs.status === "error" && (
            <p role="status" className="text-sm text-muted">
              Document review alerts could not be loaded. <Link to="/documents" className="font-semibold text-walnut underline">Check documents</Link>.
            </p>
          )}

          <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.85fr)]">
            <section aria-labelledby="continue-matter-heading">
              <div className="flex items-center justify-between border-b border-line pb-3">
                <h2 id="continue-matter-heading" className="font-serif text-lg text-ink">Continue a matter</h2>
                <Link to="/cases" className="text-xs font-semibold text-walnut hover:underline">All cases →</Link>
              </div>
              <ResourceBoundary
                resource={cases}
                loadingLabel="Loading active matters"
                isEmpty={(data) => data.items.length === 0}
                empty={<EmptyState compact className="mt-5" title="No active cases" description="Create a matter to organize its documents and legal work." action={<ButtonLink to="/cases/new" size="sm">Create case</ButtonLink>} />}
              >
                {(data) => (
                  <ul className="divide-y divide-line-soft">
                    {data.items.slice(0, 3).map((item) => (
                      <li key={item.id}>
                        <Link to={`/cases/${item.id}`} className="flex items-center justify-between gap-4 py-4 hover:text-brass">
                          <span className="min-w-0">
                            <span className="block truncate font-medium text-ink">{item.title}</span>
                            <span className="mt-1 block truncate text-xs text-muted">{[item.caseNumber, item.court || item.courtName].filter(Boolean).join(" · ") || "Active matter"}</span>
                          </span>
                          <span className="shrink-0 text-xs text-muted">{item.documentCount ?? 0} docs</span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </ResourceBoundary>
            </section>

            <section aria-labelledby="recent-activity-heading">
              <div className="flex items-center justify-between border-b border-line pb-3">
                <h2 id="recent-activity-heading" className="font-serif text-lg text-ink">Recent activity</h2>
                <Link to="/history" className="text-xs font-semibold text-walnut hover:underline">Full history →</Link>
              </div>
              <div className="mt-5">
                <ResourceBoundary
                  resource={activity}
                  loadingLabel="Loading recent activity"
                  isEmpty={(data) => data.items.length === 0}
                  empty={<p className="py-2 text-sm text-muted">Activity will appear here as you work on cases and documents.</p>}
                >
                  {(data) => <ActivityList entries={data.items} compact />}
                </ResourceBoundary>
              </div>
            </section>
          </div>

          <div className="flex flex-wrap gap-3 border-t border-line-soft pt-5 text-xs text-muted">
            <span className="inline-flex items-center gap-1.5"><Clock3 className="h-3.5 w-3.5 text-brass" aria-hidden /> All matter documents, intelligence pipelines and research are synchronized.</span>
            <Link to="/documents" className="inline-flex items-center gap-1.5 font-semibold text-walnut hover:underline"><FileSearch className="h-3.5 w-3.5" aria-hidden /> Browse documents</Link>
            <Link to="/cases" className="inline-flex items-center gap-1.5 font-semibold text-walnut hover:underline"><FolderOpen className="h-3.5 w-3.5" aria-hidden /> Manage cases</Link>
          </div>
        </div>
      )}
    </ContentContainer>
  );
}
