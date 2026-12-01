import { useMemo } from "react";
import { historyApi } from "@/api/history";
import type { HistoryEntry } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { dayLabel } from "@/utils/format";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { ActivityList } from "@/components/legal/Lists";

function groupByDay(entries: HistoryEntry[]) {
  const groups = new Map<string, HistoryEntry[]>();
  for (const entry of entries) {
    const key = new Date(entry.createdAt).toDateString();
    groups.set(key, [...(groups.get(key) ?? []), entry]);
  }
  return Array.from(groups.entries());
}

export default function HistoryPage() {
  const resource = useResource((signal) => historyApi.list({ pageSize: 60, signal }), [], { subject: "your history" });
  const groups = useMemo(() => (resource.status === "success" ? groupByDay(resource.data.items) : []), [resource]);

  return (
    <ContentContainer>
      <PageHeader eyebrow="History" title="What has happened in your workspace." description="Uploads, processing, analyses, questions, research and hearings — in order, with the case each belongs to." />
      <div className="mt-6">
        <ResourceBoundary
          resource={resource}
          loadingLabel="Loading history"
          isEmpty={(page) => page.items.length === 0}
          empty={<EmptyState title="No activity yet" description="As you work with cases and documents, a record of it appears here." />}
        >
          {() => (
            <div className="space-y-10">
              {groups.map(([day, entries]) => (
                <section key={day} aria-label={dayLabel(entries[0].createdAt)}>
                  <p className="mb-5 text-[10.5px] font-semibold uppercase tracking-[0.18em] text-muted">{dayLabel(entries[0].createdAt)}</p>
                  <ActivityList entries={entries} />
                </section>
              ))}
            </div>
          )}
        </ResourceBoundary>
      </div>
    </ContentContainer>
  );
}
