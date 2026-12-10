import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";

/** Cases loading state with no placeholder records or fabricated metadata. */
export function CasesLoading() {
  return (
    <div className="space-y-5" aria-busy="true">
      <LegalObjectLoader compact label="Loading cases" />
      <div className="divide-y divide-line-soft border-y border-line" aria-hidden="true">
        {[0, 1, 2, 3].map((slot) => (
          <div key={slot} className="skeleton-shimmer h-20 bg-paper/60" />
        ))}
      </div>
    </div>
  );
}
