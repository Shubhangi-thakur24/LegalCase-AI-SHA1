import { motion, useReducedMotion } from "framer-motion";
import { Link } from "react-router-dom";
import { ChevronRight, FileText } from "lucide-react";
import type { CaseDocument } from "@/api/types";
import { formatBytes, formatDate, isValidDate, titleCase } from "@/utils/format";
import { LanguageBadge, ProcessingStatus } from "@/components/legal/Badges";
import { EASE } from "@/components/ui/Motion";

/** Responsive, case-scoped document rows; optional metadata is omitted when absent. */
export function CaseDocumentList({ caseId, documents }: { caseId: string; documents: CaseDocument[] }) {
  const reduce = useReducedMotion();

  return (
    <ol className="divide-y divide-line-soft border-y border-line">
      {documents.map((document, index) => (
        <motion.li
          key={document.id}
          initial={reduce ? false : { opacity: 0, y: 7 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: reduce ? 0 : 0.35, ease: EASE, delay: reduce ? 0 : Math.min(index, 6) * 0.035 }}
        >
          <div className="min-w-0 px-1 py-4 sm:px-3">
            <Link
              to={`/cases/${caseId}/documents/${document.id}`}
              aria-label={`Open document: ${document.name}`}
              className="group grid min-w-0 gap-3 transition-colors hover:bg-paper focus-visible:bg-paper lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center lg:gap-6"
            >
            <div className="flex min-w-0 items-start gap-3">
              <span className="mt-0.5 grid h-9 w-9 shrink-0 place-items-center border border-line bg-ivory text-walnut" aria-hidden>
                <FileText className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex min-w-0 items-start justify-between gap-3 lg:block">
                  <h3 className="min-w-0 break-all font-serif text-[1.05rem] font-medium leading-snug text-ink transition-colors group-hover:text-brass sm:break-words sm:text-[1.15rem]">
                    {document.name}
                  </h3>
                  <div className="shrink-0 lg:hidden">
                    <ProcessingStatus status={document.status} />
                  </div>
                </div>

                <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1.5 text-[12px] text-muted">
                  {document.type && <span>{titleCase(document.type)}</span>}
                  {document.language && <LanguageBadge language={document.language} />}
                  {(document.tags ?? []).slice(0, 3).map((tag) => (
                    <span
                      key={tag}
                      className="rounded border border-indigo-200 bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-indigo-700"
                    >
                      {tag}
                    </span>
                  ))}
                  {typeof document.pages === "number" && (
                    <span>{document.pages} {document.pages === 1 ? "page" : "pages"}</span>
                  )}
                  {typeof document.sizeBytes === "number" && <span>{formatBytes(document.sizeBytes)}</span>}
                  {isValidDate(document.uploadedAt) && <span>Uploaded {formatDate(document.uploadedAt)}</span>}
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between gap-3 pl-12 lg:justify-end lg:pl-0">
              <div className="hidden lg:block">
                <ProcessingStatus status={document.status} />
              </div>
              <span className="inline-flex items-center gap-1 text-[12px] font-semibold text-walnut">
                Open <ChevronRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden />
              </span>
            </div>
            </Link>
            {typeof document.metadata?.sourceUrl === "string" && (
              <a href={document.metadata.sourceUrl} target="_blank" rel="noreferrer" className="ml-12 mt-1 inline-flex min-h-8 items-center text-[11px] text-walnut underline underline-offset-2 hover:text-copper">
                Official source
              </a>
            )}
          </div>
        </motion.li>
      ))}
    </ol>
  );
}
