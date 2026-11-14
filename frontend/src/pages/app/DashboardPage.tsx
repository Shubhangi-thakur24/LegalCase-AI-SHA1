import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus } from "lucide-react";
import { casesApi } from "@/api/cases";
import { documentsApi } from "@/api/documents";
import { historyApi } from "@/api/history";
import { dataServiceConnected } from "@/api/client";
import { useAuth } from "@/hooks/useAuth";
import { useResource } from "@/hooks/useResource";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader, SectionTitle } from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, NotConnectedState, ResourceBoundary } from "@/components/ui/States";
import { ActivityList, CaseList } from "@/components/legal/Lists";
import { DashboardLoading } from "@/components/dashboard/DashboardLoading";
import { DashboardDocumentState } from "@/components/dashboard/DashboardDocumentState";

const DOCUMENT_REFRESH_MS = 12_000;

function greetingFor(hour: number) {
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

export default function DashboardPage() {
  const { user } = useAuth();
  const firstName = user?.fullName.trim().split(/\s+/)[0] || null;
  const greeting = greetingFor(new Date().getHours());
  const [pollDocuments, setPollDocuments] = useState(false);

  const cases = useResource(
    (signal) => casesApi.list({ status: "active", pageSize: 6, signal }),
    [],
    { enabled: dataServiceConnected, subject: "your active cases" }
  );
  const documents = useResource(
    (signal) => documentsApi.listAcrossCases(
      { status: ["queued", "processing", "failed", "needs_review"], pageSize: 20 },
      signal
    ),
    [],
    {
      enabled: dataServiceConnected,
      subject: "document processing states",
      pollMs: pollDocuments ? DOCUMENT_REFRESH_MS : null,
    }
  );
  const activity = useResource(
    (signal) => historyApi.list({ pageSize: 8, signal }),
    [],
    { enabled: dataServiceConnected, subject: "recent activity" }
  );

  useEffect(() => {
    const current = documents.data;
    if (!current) return;
    setPollDocuments(current.some((document) => document.status === "queued" || document.status === "processing"));
  }, [documents.data]);

  const initiallyLoading = dataServiceConnected
    && cases.status === "loading" && cases.data === undefined
    && documents.status === "loading" && documents.data === undefined
    && activity.status === "loading" && activity.data === undefined;

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Overview"
        title={
          <>
            {greeting}{firstName ? <>, <span className="font-normal italic text-walnut">{firstName}</span></> : null}.
          </>
        }
        description="Your legal intelligence workspace. Review current matters, document processing and recent changes."
        actions={
          <ButtonLink to="/cases/new" size="sm" leadingIcon={<Plus className="h-3.5 w-3.5" aria-hidden />}>
            New case
          </ButtonLink>
        }
      />

      {!dataServiceConnected ? (
        <NotConnectedState className="mt-8" />
      ) : initiallyLoading ? (
        <DashboardLoading />
      ) : (
        <div className="mt-8 grid gap-10 lg:grid-cols-12 lg:gap-12">
          <div className="space-y-10 lg:col-span-8">
            <section aria-labelledby="active-cases">
              <SectionTitle
                title={<span id="active-cases">Active cases</span>}
                description="Matters currently active in your workspace."
                action={
                  <div className="flex items-center gap-4">
                    {cases.status === "success" && (
                      <span className="text-[11.5px] text-muted">
                        {cases.data.total} active {cases.data.total === 1 ? "case" : "cases"}
                      </span>
                    )}
                    <Link to="/cases" className="link-brass">
                      All cases
                    </Link>
                  </div>
                }
              />
              <ResourceBoundary
                resource={cases}
                loadingLabel="Loading active cases"
                isEmpty={(page) => page.items.length === 0}
                empty={
                  <EmptyState
                    compact
                    className="mt-4"
                    title="No active cases right now"
                    description="Create a case, or open the full case list to continue a draft or archived matter."
                    action={
                      <div className="flex flex-wrap justify-center gap-3">
                        <ButtonLink to="/cases/new" size="sm">Create case</ButtonLink>
                        <ButtonLink to="/cases" size="sm" variant="secondary">All cases</ButtonLink>
                      </div>
                    }
                  />
                }
              >
                {(page) => <CaseList cases={page.items} />}
              </ResourceBoundary>
            </section>

            <section aria-labelledby="recent-activity">
              <SectionTitle
                title={<span id="recent-activity">Recent activity</span>}
                description="Events recorded by your workspace, ordered by backend timestamp."
                action={
                  <Link to="/history" className="link-brass">
                    Full history
                  </Link>
                }
              />
              <div className="mt-5">
                <ResourceBoundary
                  resource={activity}
                  loadingLabel="Loading recent activity"
                  isEmpty={(page) => page.items.length === 0}
                  empty={<p className="py-2 text-[13.5px] text-muted">No recent activity.</p>}
                >
                  {(page) => <ActivityList entries={page.items} compact />}
                </ResourceBoundary>
              </div>
            </section>
          </div>

          <aside className="lg:col-span-4">
            <DashboardDocumentState resource={documents} />
          </aside>
        </div>
      )}
    </ContentContainer>
  );
}