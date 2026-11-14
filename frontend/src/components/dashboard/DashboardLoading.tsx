import { LegalObjectLoader } from "@/components/ui/LegalObjectLoader";

/** Loading composition mirrors the final dashboard without displaying fake records. */
export function DashboardLoading() {
  return (
    <div className="mt-8" aria-label="Dashboard loading">
      <div className="border-y border-line bg-paper/45 px-5 sm:px-8">
        <LegalObjectLoader
          label="Loading your workspace"
          detail="Retrieving your current cases, document states and recent activity."
        />
      </div>
      <div className="mt-8 grid gap-8 lg:grid-cols-12 lg:gap-12">
        <div className="space-y-7 lg:col-span-8">
          <LoadingSection title="Current cases" label="Loading cases…" />
          <LoadingSection title="Recent activity" label="Loading recent activity…" />
        </div>
        <aside className="space-y-7 lg:col-span-4">
          <LoadingSection title="Document processing" label="Checking processing states…" />
          <LoadingSection title="Attention required" label="Checking documents that need review…" />
        </aside>
      </div>
    </div>
  );
}

function LoadingSection({ title, label }: { title: string; label: string }) {
  return (
    <section aria-label={`${title} loading`} className="border-t border-line pt-3">
      <h2 className="font-serif text-[1.25rem] font-medium text-ink">{title}</h2>
      <p className="mt-2 text-[12.5px] text-muted">{label}</p>
    </section>
  );
}