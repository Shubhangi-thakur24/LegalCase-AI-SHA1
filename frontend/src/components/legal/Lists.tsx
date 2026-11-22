import { Link } from "react-router-dom";
import { ChevronRight, FileText } from "lucide-react";
import { motion, useReducedMotion } from "framer-motion";
import { EASE } from "@/components/ui/Motion";
import type { CaseDocument, CaseSummary, HistoryEntry } from "@/api/types";
import { cn } from "@/utils/cn";
import { formatDate, formatRelative, titleCase } from "@/utils/format";
import { CaseStatus, LanguageBadge, Pill, ProcessingStatus } from "./Badges";

/* --------------------------------------------------------------- cases */

export function CaseList({ cases, compact = false }: { cases: CaseSummary[]; compact?: boolean }) {
  const reduce = useReducedMotion();
  return (
    <ul className="divide-y divide-line-soft">
      {cases.map((item, index) => {
        const court = item.court || item.courtName;
        return (
          <motion.li
            key={item.id}
            initial={reduce ? false : { opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reduce ? 0 : 0.25, ease: EASE, delay: reduce ? 0 : Math.min(index, 6) * 0.03 }}
          >
            <Link to={`/cases/${item.id}`} className="group -mx-3 flex items-center gap-4 px-3 py-4 transition-colors duration-300 hover:bg-paper">
              <div className="min-w-0 flex-1">
                <p className={cn("truncate font-serif font-medium text-ink", compact ? "text-[16px]" : "text-[18px]")}>{item.title}</p>
                <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12.5px] text-muted">
                  {item.citation && <span className="font-semibold text-walnut">{item.citation}</span>}
                  {item.citation && (item.caseNumber || court || item.bench) && <span aria-hidden>·</span>}
                  {item.caseNumber && <span>{item.caseNumber}</span>}
                  {item.caseNumber && (court || item.bench) && <span aria-hidden>·</span>}
                  {court && <span>{court}</span>}
                  {court && item.bench && <span aria-hidden>·</span>}
                  {item.bench && <span>{item.bench}</span>}
                  {item.updatedAt && <span>· Updated {formatRelative(item.updatedAt)}</span>}
                  {item.outcome && (
                    <Pill tone="brass" className="ml-1 text-[10.5px]">
                      {item.outcome}
                    </Pill>
                  )}
                </div>
              </div>
              <div className="hidden items-center gap-3 sm:flex">
                {typeof item.documentCount === "number" && (
                  <span className="inline-flex items-center gap-1 text-[12px] text-muted">
                    <FileText className="h-3.5 w-3.5" aria-hidden /> {item.documentCount}
                  </span>
                )}
                <CaseStatus status={item.status} />
              </div>
              <ChevronRight className="h-4 w-4 shrink-0 text-line transition-all duration-300 group-hover:translate-x-0.5 group-hover:text-brass" aria-hidden />
            </Link>
          </motion.li>
        );
      })}
    </ul>
  );
}

/* ------------------------------------------------------------- history */

const HISTORY_LABEL: Record<string, string> = {
  case_created: "Case created",
  case_updated: "Case updated",
  document_uploaded: "Document uploaded",
  document_processed: "Document processed",
  analysis_generated: "Analysis generated",
  chat: "Question asked",
  courtroom_session: "Courtroom hearing",
  research_query: "Research",
  sign_in: "Signed in",
  agent: "AI Agent",
  agent_varg_classified: "Varg · Document Classifier",
  agent_pehchaan_extracted: "Pehchaan · Legal NER",
  agent_saar_summarized: "Saar · Document Summarizer",
  agent_khoj_researched: "Khoj · Legal Research",
  agent_satya_verified: "Satya · Citation Verifier",
  agent_milaan_retrieved: "Milaan · Precedent Search",
  agent_saman_matched: "Saman · Similar Cases",
  agent_vakil_argued: "Vakil · Opposing Counsel",
  agent_sakshi_testified: "Sakshi · Witness Simulation",
  agent_nyaya_assessed: "Nyaya · Judicial Bench",
  agent_tula_evaluated: "Tula · Hearing Evaluator",
  agent_sutradhar_orchestrated: "Sutradhar · Master Orchestrator",
};

export function historyLabel(type: string) {
  return HISTORY_LABEL[type] ?? titleCase(type);
}

export function historyHref(entry: HistoryEntry): string | undefined {
  if (entry.href) return entry.href;
  if (entry.caseId) return `/cases/${entry.caseId}`;
  return undefined;
}

function historyTone(type: string, action?: string) {
  if (type === "agent" || (action && action.startsWith("agent_"))) {
    if (action?.includes("vakil")) return "bg-rose-600";
    if (action?.includes("nyaya")) return "bg-indigo-600";
    if (action?.includes("satya")) return "bg-emerald-600";
    if (action?.includes("khoj")) return "bg-purple-600";
    if (action?.includes("varg")) return "bg-sky-600";
    if (action?.includes("pehchaan")) return "bg-teal-600";
    if (action?.includes("sakshi")) return "bg-amber-600";
    if (action?.includes("tula")) return "bg-emerald-600";
    return "bg-orange-600";
  }
  if (type === "courtroom_session") return "bg-navy";
  if (type.startsWith("document")) return "bg-brass";
  if (type === "analysis_generated" || type === "chat") return "bg-indigo-ai";
  return "bg-line";
}

export function ActivityList({ entries, compact = false }: { entries: HistoryEntry[]; compact?: boolean }) {
  return (
    <ol className="relative border-l border-line">
      {entries.map((entry) => {
        const href = historyHref(entry);
        const isAgent = entry.type === "agent" || (entry.action && entry.action.startsWith("agent_"));
        const body = (
          <>
            <div className="flex flex-wrap items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">
              <span>{historyLabel(entry.action in HISTORY_LABEL ? entry.action : entry.type)}</span>
              {isAgent && (
                <span className="inline-flex items-center rounded bg-orange-100 px-1.5 py-0.5 text-[9.5px] font-bold text-orange-800">
                  Agent
                </span>
              )}
              <span className="font-medium normal-case tracking-normal"> · {formatRelative(entry.createdAt)}</span>
            </div>
            <p className="mt-0.5 font-serif text-[16px] leading-snug text-ink">{entry.title}</p>
            {entry.detail && !compact && <p className="mt-0.5 text-[13px] leading-relaxed text-muted">{entry.detail}</p>}
            {entry.caseTitle && <p className="mt-0.5 text-[12px] text-muted">{entry.caseTitle}</p>}
          </>
        );
        return (
          <li key={entry.id} className="relative pb-6 pl-6 last:pb-0">
            <span aria-hidden className={cn("absolute -left-[5px] top-1.5 h-[9px] w-[9px] rounded-full border-2 border-ivory", historyTone(entry.type, entry.action))} />
            {href ? (
              <Link to={href} className="block transition-colors duration-300 hover:text-brass">
                {body}
              </Link>
            ) : (
              body
            )}
          </li>
        );
      })}
    </ol>
  );
}

/* ----------------------------------------------------------- documents */

export function DocumentTable({ documents, showCase = false }: { documents: CaseDocument[]; showCase?: boolean }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-left text-[13.5px]">
        <thead>
          <tr className="border-b border-line text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">
            <th scope="col" className="py-2.5 pr-4 font-semibold">Document</th>
            {showCase && <th scope="col" className="py-2.5 pr-4 font-semibold">Case</th>}
            <th scope="col" className="py-2.5 pr-4 font-semibold">Type</th>
            <th scope="col" className="py-2.5 pr-4 font-semibold">Language</th>
            <th scope="col" className="py-2.5 pr-4 font-semibold">Status</th>
            <th scope="col" className="py-2.5 pr-4 font-semibold">Uploaded</th>
            <th scope="col" className="py-2.5 text-right font-semibold">
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line-soft">
          {documents.map((doc) => {
            const href = `/cases/${doc.caseId}/documents/${doc.id}`;
            return (
              <tr key={doc.id} className="transition-colors duration-300 hover:bg-paper">
                <td className="py-3.5 pr-4">
                  <Link to={href} className="font-serif text-[16px] font-medium text-ink transition-colors hover:text-brass">
                    {doc.name}
                  </Link>
                  {doc.pages ? <span className="block text-[12px] text-muted">{doc.pages} pages</span> : null}
                </td>
                {showCase && (
                  <td className="py-3.5 pr-4 text-muted">
                    {doc.caseTitle ? (
                      <Link to={`/cases/${doc.caseId}`} className="transition-colors hover:text-ink">
                        {doc.caseTitle}
                      </Link>
                    ) : (
                      "n/a"
                    )}
                  </td>
                )}
                <td className="py-3.5 pr-4 text-muted">{doc.type ? titleCase(doc.type) : "n/a"}</td>
                <td className="py-3.5 pr-4">{doc.language ? <LanguageBadge language={doc.language} /> : <span className="text-muted">n/a</span>}</td>
                <td className="py-3.5 pr-4">
                  <ProcessingStatus status={doc.status} />
                </td>
                <td className="py-3.5 pr-4 text-muted">{formatDate(doc.uploadedAt)}</td>
                <td className="py-3.5 text-right">
                  <Link to={href} className="link-brass">
                    Open
                  </Link>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
