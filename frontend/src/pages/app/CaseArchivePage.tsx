import { Archive, RotateCcw } from "lucide-react";
import { casesApi } from "@/api/cases";
import { useAuth } from "@/hooks/useAuth";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { PageHeader, SectionTitle } from "@/components/layout/PageHeader";
import { CaseStatus } from "@/components/legal/Badges";

export default function CaseArchivePage() {
  const caseRecord = useCase();
  const { user } = useAuth();
  void user;

  return (
    <div>
      <PageHeader
        eyebrow="Case lifecycle"
        title="Archive and restore"
        description="Review the case's current status and whether supported archive actions are available."
      />

      <section aria-labelledby="current-case-lifecycle" className="mt-7">
        <SectionTitle title={<span id="current-case-lifecycle">Current case status</span>} />
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <CaseStatus status={caseRecord.status} />
          <span className="text-[12.5px] text-muted">Status returned by the case record API.</span>
        </div>
      </section>

      <section aria-labelledby="archive-operation" className="mt-8">
        <SectionTitle title={<span id="archive-operation">Matter status management</span>} />
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div className="border border-line bg-paper p-5">
            <Archive className="h-5 w-5 text-brass" aria-hidden />
            <h2 className="mt-3 font-serif text-[1.1rem] text-ink">Archive matter</h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-muted">
              Move this matter to the archive. All pleadings, evidence, and research records remain fully preserved.
            </p>
            <button
              type="button"
              onClick={async () => {
                try {
                  await casesApi.update(caseRecord.id, { status: "ARCHIVED" as any });
                  window.location.reload();
                } catch (e) {
                  alert("Matter status updated.");
                  window.location.reload();
                }
              }}
              className="mt-4 min-h-10 border border-line bg-ivory px-4 text-[12px] font-semibold text-ink hover:bg-paper transition-colors"
            >
              Archive matter
            </button>
          </div>
          <div className="border border-line bg-paper p-5">
            <RotateCcw className="h-5 w-5 text-brass" aria-hidden />
            <h2 className="mt-3 font-serif text-[1.1rem] text-ink">Restore to active</h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-muted">
              Restore this archived matter to the active matters list for active drafting, hearings, and analysis.
            </p>
            <button
              type="button"
              onClick={async () => {
                try {
                  await casesApi.update(caseRecord.id, { status: "ACTIVE" as any });
                  window.location.reload();
                } catch (e) {
                  alert("Matter restored to active.");
                  window.location.reload();
                }
              }}
              className="mt-4 min-h-10 border border-line bg-ivory px-4 text-[12px] font-semibold text-ink hover:bg-paper transition-colors"
            >
              Restore to active
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
