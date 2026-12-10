import { motion, useReducedMotion } from "framer-motion";
import { Link } from "react-router-dom";
import { ChevronRight, FileText } from "lucide-react";
import type { CaseSummary } from "@/api/types";
import { formatRelative, titleCase } from "@/utils/format";
import { CaseStatus, Pill, PrivacyBadge } from "@/components/legal/Badges";
import { EASE } from "@/components/ui/Motion";

/** Responsive legal-matter list: editorial rows on desktop, stacked content on mobile. */
export function CasesWorkspaceList({ cases }: { cases: CaseSummary[] }) {
  const reduce = useReducedMotion();

  return (
    <ol className="divide-y divide-line-soft border-y border-line">
      {cases.map((item, index) => {
        const court = item.court || item.courtName;
        const hasPrimaryMeta = Boolean(item.caseNumber || court || item.caseType || item.bench);
        const hasSecondaryMeta = typeof item.documentCount === "number" || Boolean(item.privacy || item.updatedAt);

        return (
          <motion.li
            key={item.id}
            initial={reduce ? false : { opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reduce ? 0 : 0.28, ease: EASE, delay: reduce ? 0 : Math.min(index, 5) * 0.035 }}
          >
            <Link
              to={`/cases/${item.id}`}
              aria-label={`Open case: ${item.title}`}
              className="group grid min-w-0 gap-3 px-1 py-5 transition-[background-color,transform] duration-200 hover:bg-paper active:scale-[0.998] focus-visible:bg-paper sm:px-3 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center lg:gap-6"
            >
              <div className="min-w-0">
                <div className="flex min-w-0 items-start justify-between gap-3 lg:block">
                  <h2 className="min-w-0 break-words font-serif text-[1.18rem] font-medium leading-snug text-ink transition-colors group-hover:text-brass sm:text-[1.3rem]">
                    {item.title}
                  </h2>
                  <div className="shrink-0 lg:hidden">
                    <CaseStatus status={item.status} />
                  </div>
                </div>

                {hasPrimaryMeta && (
                  <p className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12.5px] leading-relaxed text-muted">
                    {item.caseNumber && <span>{item.caseNumber}</span>}
                    {item.caseNumber && court && <span aria-hidden>·</span>}
                    {court && <span>{court}</span>}
                    {(item.caseNumber || court) && item.bench && <span aria-hidden>·</span>}
                    {item.bench && <span>{item.bench}</span>}
                    {(item.caseNumber || court || item.bench) && item.caseType && <span aria-hidden>·</span>}
                    {item.caseType && <span>{titleCase(item.caseType)}</span>}
                  </p>
                )}

                {(item.citation || item.outcome || item.hasJudgmentDocument) && (
                  <div className="mt-2.5 flex flex-wrap items-center gap-2">
                    {item.citation && (
                      <Pill tone="brass" className="font-serif font-medium">
                        {item.citation}
                      </Pill>
                    )}
                    {item.outcome && (
                      <Pill tone="neutral" className="max-w-[320px] truncate" title={item.outcome}>
                        Outcome: {item.outcome}
                      </Pill>
                    )}
                    {item.hasJudgmentDocument && (
                      <Pill tone="navy">
                        Judgment Available
                      </Pill>
                    )}
                  </div>
                )}

                {hasSecondaryMeta && (
                  <div className="mt-3 flex flex-wrap items-center gap-2 lg:hidden">
                    {typeof item.documentCount === "number" && (
                      <span className="inline-flex items-center gap-1.5 text-[12px] text-muted">
                        <FileText className="h-3.5 w-3.5" aria-hidden />
                        {item.documentCount} {item.documentCount === 1 ? "document" : "documents"}
                      </span>
                    )}
                    {item.privacy && <PrivacyBadge level={item.privacy} />}
                    {item.updatedAt && <span className="text-[12px] text-muted">Updated {formatRelative(item.updatedAt)}</span>}
                  </div>
                )}
              </div>

              <div className="hidden shrink-0 items-center justify-end gap-3 lg:flex">
                {typeof item.documentCount === "number" && (
                  <span className="inline-flex items-center gap-1.5 text-[12px] text-muted">
                    <FileText className="h-3.5 w-3.5" aria-hidden />
                    {item.documentCount}
                    <span className="sr-only">{item.documentCount === 1 ? "document" : "documents"}</span>
                  </span>
                )}
                {item.privacy && <PrivacyBadge level={item.privacy} />}
                {item.updatedAt && <span className="whitespace-nowrap text-[12px] text-muted">Updated {formatRelative(item.updatedAt)}</span>}
                <CaseStatus status={item.status} />
                <ChevronRight className="h-4 w-4 text-line transition-all duration-300 group-hover:translate-x-0.5 group-hover:text-brass" aria-hidden />
              </div>

              <span className="inline-flex items-center gap-1 text-[12px] font-semibold text-walnut lg:hidden">
                Open case <ChevronRight className="h-3.5 w-3.5" aria-hidden />
              </span>
            </Link>
          </motion.li>
        );
      })}
    </ol>
  );
}