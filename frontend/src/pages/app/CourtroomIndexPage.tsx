import { Link } from "react-router-dom";
import { ChevronRight } from "lucide-react";
import { casesApi } from "@/api/cases";
import { useResource } from "@/hooks/useResource";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader, SectionTitle } from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { CaseStatus } from "@/components/legal/Badges";

const STEPS = [
  ["Opening argument", "Set out your position from the record, citing the passages you rely on."],
  ["Counterargument", "Opposing counsel answers with the strongest available reading of the same material."],
  ["Rebuttal", "Respond to the specific points raised rather than restating your opening."],
  ["Evaluation", "The bench reviews structure, grounding and responsiveness — not who would win."],
];

export default function CourtroomIndexPage() {
  const cases = useResource((signal) => casesApi.list({ status: "active", pageSize: 20, signal }), [], { subject: "your cases" });

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Courtroom simulation"
        title="Step into the case."
        description="Practise structured legal argument against an AI opposing counsel, with an evaluator giving feedback on reasoning. Hearings are held inside a case so arguments stay grounded in its documents."
        meta={<span className="text-[12px] text-muted">Educational simulation · does not predict real outcomes or provide legal advice</span>}
      />

      <div className="mt-8 grid gap-10 lg:grid-cols-12 lg:gap-12">
        <section className="lg:col-span-7">
          <SectionTitle title="Choose a case to enter the courtroom" />
          <div className="mt-2">
            <ResourceBoundary
              resource={cases}
              loadingLabel="Loading cases"
              isEmpty={(page) => page.items.length === 0}
              empty={
                <EmptyState
                  className="mt-4"
                  title="No active cases to argue"
                  description="Create a case and upload its documents; the simulation draws arguments and evidence from them."
                  action={
                    <ButtonLink to="/cases/new" size="sm">
                      Create a case
                    </ButtonLink>
                  }
                />
              }
            >
              {(page) => (
                <ul className="divide-y divide-line-soft">
                  {page.items.map((item) => (
                    <li key={item.id}>
                      <Link to={`/cases/${item.id}/courtroom`} className="group -mx-3 flex items-center gap-4 px-3 py-4 transition-colors hover:bg-paper">
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-serif text-[18px] font-medium text-ink">{item.title}</p>
                          <p className="mt-0.5 text-[12.5px] text-muted">{[item.caseNumber, item.court].filter(Boolean).join(" · ")}</p>
                        </div>
                        <CaseStatus status={item.status} className="hidden sm:inline-flex" />
                        <span className="text-[12px] font-semibold text-walnut">Enter courtroom</span>
                        <ChevronRight className="h-4 w-4 text-line transition-all group-hover:translate-x-0.5 group-hover:text-brass" aria-hidden />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </ResourceBoundary>
          </div>
        </section>

        <aside className="lg:col-span-5">
          <SectionTitle title="How a hearing runs" />
          <ol className="mt-4 space-y-4">
            {STEPS.map(([title, detail], index) => (
              <li key={title} className="flex gap-4">
                <span className="w-6 shrink-0 font-serif text-[13px] italic text-brass">0{index + 1}</span>
                <div>
                  <p className="font-serif text-[16px] text-ink">{title}</p>
                  <p className="mt-0.5 text-[13px] leading-relaxed text-muted">{detail}</p>
                </div>
              </li>
            ))}
          </ol>
          <div className="mt-8 border-l border-brass/50 pl-5">
            <p className="text-[10px] font-semibold tracking-[0.18em] text-brass">PLEASE NOTE</p>
            <p className="mt-2 text-[13px] leading-relaxed text-muted">
              Feedback concerns the quality of reasoning — structure, grounding and responsiveness. It is not a forecast of any court's decision and does not represent a real proceeding.
            </p>
          </div>
        </aside>
      </div>
    </ContentContainer>
  );
}
