import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";

/** Loading composition mirrors the final dashboard without displaying fake records. */
export function DashboardLoading() {
  return (
    <div className="space-y-6" aria-busy="true">
      <LegalObjectLoader compact label="Loading dashboard" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-hidden="true">
        {[0, 1, 2, 3].map((slot) => (
          <div key={slot} className="skeleton-shimmer h-28 rounded-[6px] border border-line-soft bg-paper/75 p-4" />
        ))}
      </div>
    </div>
  );
}
