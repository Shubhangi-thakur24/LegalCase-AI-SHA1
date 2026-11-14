import { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { Plus, Search, AlertTriangle, X, FolderOpen } from "lucide-react";
import { casesApi } from "@/api/cases";
import { documentsApi } from "@/api/documents";
import { dataServiceConnected } from "@/api/client";
import { useResource } from "@/hooks/useResource";
import { useDashboardMotion } from "@/hooks/useDashboardMotion";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, NotConnectedState, ResourceBoundary } from "@/components/ui/States";
import { DashboardLoading } from "@/components/dashboard/DashboardLoading";
import { DashboardCaseCard } from "@/components/dashboard/DashboardCaseCard";

const DOCUMENT_REFRESH_MS = 15_000;

export default function DashboardPage() {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState("");

  const cases = useResource(
    (signal) => casesApi.list({ status: "active", pageSize: 20, signal }),
    [],
    { enabled: dataServiceConnected, subject: "your active cases" }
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

  const activeCases = cases.data?.items ?? [];

  const filteredCases = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return activeCases;
    return activeCases.filter((item) => {
      const title = item.title?.toLowerCase() ?? "";
      const caseNumber = item.caseNumber?.toLowerCase() ?? "";
      const court = (item.court || item.courtName)?.toLowerCase() ?? "";
      const type = item.caseType?.toLowerCase() ?? "";
      return title.includes(q) || caseNumber.includes(q) || court.includes(q) || type.includes(q);
    });
  }, [activeCases, searchQuery]);

  const { containerRef } = useDashboardMotion(".case-card", [filteredCases.length, searchQuery]);

  const attentionItems = attentionDocs.data ?? [];
  const hasAttention = attentionItems.length > 0;

  return (
    <ContentContainer>
      {/* Top Header Bar */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <h1 className="font-serif text-2xl font-semibold tracking-tight text-ink sm:text-3xl">
            Active Matters
          </h1>
          {cases.status === "success" && (
            <span className="rounded-full border border-line bg-paper px-2.5 py-0.5 text-[11.5px] font-medium text-muted">
              {cases.data.total} {cases.data.total === 1 ? "matter" : "matters"}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2.5">
          <ButtonLink
            to="/cases/new"
            size="sm"
            leadingIcon={<Plus className="h-3.5 w-3.5" aria-hidden />}
            className="shadow-sm"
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
        <div className="mt-6 space-y-5">
          {/* Active Matters In-Memory Filter */}
          <div
            role="search"
            className="group relative flex items-center rounded-lg border border-line bg-paper px-3.5 py-2.5 shadow-xs transition-all duration-200 focus-within:border-navy focus-within:ring-2 focus-within:ring-navy/10"
          >
            <Search className="h-4 w-4 shrink-0 text-muted transition-colors group-focus-within:text-ink" aria-hidden />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter active matters by title, CNR, or court..."
              aria-label="Filter active cases"
              className="h-full w-full bg-transparent px-3 text-[13.5px] text-ink outline-hidden placeholder:font-serif placeholder:italic placeholder:text-muted/65"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                aria-label="Clear filter"
                className="rounded-sm p-1 text-muted hover:text-ink transition-colors"
              >
                <X className="h-3.5 w-3.5" aria-hidden />
              </button>
            )}
          </div>

          {/* Conditional Alert Banner (0 height when caught up) */}
          {hasAttention && (
            <div className="alert-strip flex items-center justify-between rounded-md border-l-3 border-amber-500 bg-amber-500/10 px-4 py-3 text-[13px] text-ink transition-all">
              <div className="flex items-center gap-2.5 min-w-0">
                <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" aria-hidden />
                <span className="truncate">
                  <strong>{attentionItems.length} {attentionItems.length === 1 ? "document requires" : "documents require"} attention:</strong>{" "}
                  {attentionItems[0]?.name}
                  {attentionItems.length > 1 ? ` and ${attentionItems.length - 1} more` : ""}
                </span>
              </div>
              <Link
                to="/documents"
                className="ml-3 shrink-0 text-[12px] font-semibold text-amber-900 transition-colors hover:text-ink hover:underline"
              >
                Review documents →
              </Link>
            </div>
          )}

          {/* Active Case Grid (2-Column Responsive Layout) */}
          <ResourceBoundary
            resource={cases}
            loadingLabel="Loading active matters"
            isEmpty={() => activeCases.length === 0}
            empty={
              <EmptyState
                compact
                className="mt-6"
                title="No active cases right now"
                description="Create a new matter or open the full archive to resume work."
                action={
                  <div className="flex flex-wrap justify-center gap-3">
                    <ButtonLink to="/cases/new" size="sm">Create case</ButtonLink>
                    <ButtonLink to="/cases" size="sm" variant="secondary">All cases</ButtonLink>
                  </div>
                }
              />
            }
          >
            {() => (
              filteredCases.length === 0 ? (
                <div className="rounded-lg border border-dashed border-line bg-paper/50 py-12 text-center">
                  <FolderOpen className="mx-auto h-8 w-8 text-muted/60" aria-hidden />
                  <p className="mt-3 font-serif text-[16px] text-ink">No active matters matching &ldquo;{searchQuery}&rdquo;</p>
                  <p className="mt-1 text-[12.5px] text-muted">Try a different keyword or research this query across public legal sources.</p>
                  <div className="mt-4 flex flex-wrap justify-center gap-3">
                    <button
                      type="button"
                      onClick={() => setSearchQuery("")}
                      className="rounded-md border border-line bg-paper px-3 py-1.5 text-[12px] font-medium text-ink hover:border-brass/40"
                    >
                      Clear search
                    </button>
                    <ButtonLink
                      to={`/research?q=${encodeURIComponent(searchQuery)}`}
                      size="sm"
                      variant="secondary"
                    >
                      Search legal sources
                    </ButtonLink>
                  </div>
                </div>
              ) : (
                <div
                  ref={containerRef}
                  className="grid grid-cols-1 gap-4 md:grid-cols-2"
                >
                  {filteredCases.map((item) => (
                    <DashboardCaseCard key={item.id} caseItem={item} />
                  ))}
                </div>
              )
            )}
          </ResourceBoundary>

          {/* Subtle Bottom Navigation Navigation */}
          {activeCases.length > 0 && (
            <div className="flex items-center justify-between border-t border-line-soft pt-4 text-[12px] text-muted">
              <Link to="/cases" className="link-brass font-medium">
                View all cases (including drafts & archived) →
              </Link>
              <Link to="/history" className="transition-colors hover:text-ink">
                Full activity history
              </Link>
            </div>
          )}
        </div>
      )}
    </ContentContainer>
  );
}
