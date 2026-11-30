import React from "react";
import { Link } from "react-router-dom";
import { ChevronRight, FileText, Calendar } from "lucide-react";
import type { CaseSummary } from "@/api/types";
import { formatRelative, titleCase } from "@/utils/format";
import { CaseStatus, Pill } from "@/components/legal/Badges";

interface DashboardCaseCardProps {
  caseItem: CaseSummary;
}

export const DashboardCaseCard: React.FC<DashboardCaseCardProps> = ({ caseItem }) => {
  const court = caseItem.court || caseItem.courtName;

  return (
    <Link
      to={`/cases/${caseItem.id}`}
      className="group relative flex flex-col justify-between rounded-[6px] border border-line bg-paper p-5 transition-all duration-200 hover:border-brass/70 hover:shadow-paper focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brass"
    >
      <div>
        <div className="flex items-start justify-between gap-3">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-brass">
            {caseItem.caseNumber || "Case Matter"}
          </span>
          <CaseStatus status={caseItem.status} />
        </div>

        <h3 className="mt-2.5 font-serif text-[17px] font-medium leading-snug text-ink transition-colors group-hover:text-brass">
          {caseItem.title}
        </h3>

        {(court || caseItem.caseType) && (
          <p className="mt-2 text-[12.5px] text-muted flex flex-wrap items-center gap-1.5">
            {court && <span>{court}</span>}
            {court && caseItem.caseType && <span aria-hidden>·</span>}
            {caseItem.caseType && <span>{titleCase(caseItem.caseType)}</span>}
          </p>
        )}

        {caseItem.citation && (
          <div className="mt-3">
            <Pill tone="brass" className="font-serif text-[11px]">
              {caseItem.citation}
            </Pill>
          </div>
        )}
      </div>

      <div className="mt-5 flex items-center justify-between border-t border-line-soft pt-3 text-[11.5px] text-muted">
        <span className="flex items-center gap-1.5">
          <FileText className="h-3.5 w-3.5 text-muted/70" aria-hidden />
          {typeof caseItem.documentCount === "number" ? `${caseItem.documentCount} docs` : "Workspace active"}
        </span>

        {caseItem.updatedAt && (
          <span className="flex items-center gap-1.5">
            <Calendar className="h-3.5 w-3.5 text-muted/70" aria-hidden />
            {formatRelative(caseItem.updatedAt)}
          </span>
        )}

        <ChevronRight className="h-4 w-4 text-muted/50 transition-transform group-hover:translate-x-0.5 group-hover:text-brass" />
      </div>
    </Link>
  );
};

export default DashboardCaseCard;
