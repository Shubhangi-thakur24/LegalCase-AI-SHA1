import type { Paginated, HistoryEntry } from "@/api/types";
import type { Resource } from "@/hooks/useResource";
import { ActivityList } from "@/components/legal/Lists";
import { SectionTitle } from "@/components/layout/PageHeader";
import { ErrorState, LoadingState } from "@/components/ui/States";

type ActivityResource = Resource<Paginated<HistoryEntry>> & { reload: () => void };

export function CaseActivityOverview({ resource }: { resource: ActivityResource }) {
  return (
    <section aria-labelledby="case-recent-activity">
      <SectionTitle title={<span id="case-recent-activity">Recent activity</span>} />
      <div className="mt-4">
        {resource.status === "loading" && resource.data === undefined && <LoadingState compact label="Loading activity" />}
        {resource.status === "error" && <ErrorState error={resource.error} onRetry={resource.reload} compact />}
        {(resource.status === "success" || (resource.status === "loading" && resource.data)) && (
          resource.data && resource.data.items.length > 0
            ? <ActivityList entries={resource.data.items} compact />
            : <p className="py-2 text-[13.5px] text-muted">No recent activity is available.</p>
        )}
      </div>
    </section>
  );
}