import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Check, CircleAlert, Clock, Globe, LoaderCircle, TriangleAlert } from "lucide-react";
import type { CaseLanguage, CaseStatusValue, Citation, DocumentEntity, ProcessingStatusValue } from "@/api/types";
import { cn } from "@/utils/cn";
import { titleCase, toRatio } from "@/utils/format";

/**
 * One badge family. Every legal marker in the application is built on the same
 * pill so evidence, citations, provisions, statuses and agents read as siblings.
 *
 * Tone keys retain their component API; all brand accents use the brown palette.
 *   brass: source evidence; navy (espresso): legal sources and provisions
 *   walnut: retrieved cases; indigo (copper): AI interpretation and agents
 */
export type Tone = "brass" | "navy" | "walnut" | "indigo" | "neutral" | "success" | "warning" | "danger";

const PILL: Record<Tone, string> = {
  brass: "border-brass/45 bg-ivory text-walnut",
  navy: "border-navy/30 bg-paper text-navy",
  walnut: "border-walnut/40 bg-parchment text-walnut",
  indigo: "border-indigo-ai/35 bg-indigo-soft text-indigo-ai",
  neutral: "border-line bg-paper text-muted",
  success: "border-success/35 bg-success-soft text-success",
  warning: "border-warning/40 bg-warning-soft text-warning",
  danger: "border-danger/35 bg-danger-soft text-danger",
};

const DOT: Record<Tone, string> = {
  brass: "bg-brass",
  navy: "bg-navy",
  walnut: "bg-walnut",
  indigo: "bg-indigo-ai",
  neutral: "bg-muted/60",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
};

export function Pill({
  tone = "neutral",
  children,
  dot = false,
  icon,
  className,
  title,
}: {
  tone?: Tone;
  children: ReactNode;
  dot?: boolean;
  icon?: ReactNode;
  className?: string;
  title?: string;
}) {
  return (
    <span
      title={title}
      className={cn(
        "inline-flex max-w-full items-center gap-1.5 rounded-[2px] border px-2 py-[3px] text-[10px] font-semibold uppercase tracking-[0.12em]",
        PILL[tone],
        className
      )}
    >
      {dot && <span aria-hidden className={cn("h-1.5 w-1.5 shrink-0 rounded-full", DOT[tone])} />}
      {icon}
      <span className="truncate">{children}</span>
    </span>
  );
}

/* ------------------------------------------------------------ evidence */

export function EvidenceBadge({ page, paragraph, label = "Evidence", className }: { page?: number; paragraph?: number | string; label?: string; className?: string }) {
  const hasPage = page != null && page !== 0 && !isNaN(Number(page));
  const hasParagraph = paragraph != null && paragraph !== "" && paragraph !== "null";
  const locator = [hasPage ? `p. ${page}` : null, hasParagraph ? `¶ ${paragraph}` : null].filter(Boolean).join(" ");
  return (
    <Pill tone="brass" dot className={className}>
      {label}
      {locator && ` · ${locator}`}
    </Pill>
  );
}

const CITATION_TONE: Record<string, { tone: Tone; label: string }> = {
  evidence: { tone: "brass", label: "Evidence" },
  legal_source: { tone: "navy", label: "Legal source" },
  retrieved_case: { tone: "walnut", label: "Retrieved case" },
  web: { tone: "navy", label: "Tavily Web Search" },
};

export function citationMeta(kind?: string | null) {
  return (kind && CITATION_TONE[kind]) ? CITATION_TONE[kind] : CITATION_TONE.evidence;
}

export function TavilySearchBadge({
  className,
  compact = false,
  status = "active",
}: {
  className?: string;
  compact?: boolean;
  status?: "active" | "searching";
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-sky-300/80 bg-sky-50/90 px-2.5 py-0.5 text-[10px] font-semibold text-sky-800 shadow-2xs backdrop-blur-xs transition hover:bg-sky-100/90 hover:border-sky-400",
        className
      )}
      title="Tavily Internet Search Engine: Live web retrieval across Supreme Court, High Courts, Gazette notifications, and statutory repositories"
    >
      <Globe className={cn("h-3 w-3 text-sky-600", status === "searching" ? "animate-spin" : "")} />
      <span>Tavily Internet Search</span>
      {!compact && (
        <span className="rounded bg-sky-200/80 px-1 py-0.2 text-[8.5px] font-bold uppercase tracking-wider text-sky-900">
          {status === "searching" ? "Searching…" : "Active"}
        </span>
      )}
    </span>
  );
}

export function CitationBadge({ citation, caseId, index, className }: { citation: Citation; caseId?: string; index?: number; className?: string }) {
  const meta = citationMeta(citation.kind);
  const isWeb = citation.kind === "web" || !!citation.url;
  const hasPage = citation.page != null && citation.page !== 0 && !isNaN(Number(citation.page));
  const hasParagraph = citation.paragraph != null && citation.paragraph !== "" && citation.paragraph !== "null";
  const locator = [hasPage ? `p. ${citation.page}` : null, hasParagraph ? `¶ ${citation.paragraph}` : null].filter(Boolean).join(" ");
  const text = (
    <>
      {index !== undefined && <span className="font-serif text-[11px] italic normal-case tracking-normal">[{index}]</span>}
      {isWeb && <Globe className="h-2.5 w-2.5 text-sky-600 inline mr-1 shrink-0" />}
      {citation.provision ?? citation.label}
      {locator && ` · ${locator}`}
    </>
  );
  const pill = (
    <Pill tone={isWeb ? "navy" : meta.tone} dot={!isWeb} className={cn(className, (citation.documentId && caseId) || citation.url ? "transition-colors hover:border-current" : undefined)} title={citation.label}>
      {text}
    </Pill>
  );
  if (citation.documentId && caseId) {
    return (
      <Link to={`/cases/${caseId}/documents/${citation.documentId}`} className="inline-flex max-w-full" aria-label={`Open ${citation.label}`}>
        {pill}
      </Link>
    );
  }
  if (citation.url) {
    return (
      <a href={citation.url} target="_blank" rel="noreferrer" className="inline-flex max-w-full" aria-label={`Open ${citation.label} in a new tab`}>
        {pill}
      </a>
    );
  }
  return pill;
}

export function LegalProvisionBadge({ provision, act, className }: { provision: string; act?: string; className?: string }) {
  return (
    <Pill tone="navy" dot className={className} title={act ? `${provision} · ${act}` : provision}>
      {provision}
      {act && <span className="font-medium normal-case tracking-normal text-muted"> · {act}</span>}
    </Pill>
  );
}

const ENTITY_LABEL: Record<string, string> = {
  person: "Person",
  organisation: "Organisation",
  organization: "Organisation",
  date: "Date",
  provision: "Provision",
  court: "Court",
  amount: "Amount",
  location: "Place",
};

export function entityLabel(type: string) {
  return ENTITY_LABEL[type] ?? titleCase(type);
}

export function EntityBadge({ entity, className }: { entity: DocumentEntity; className?: string }) {
  const tone: Tone = entity.type === "provision" ? "navy" : entity.type === "court" ? "walnut" : "neutral";
  return (
    <Pill tone={tone} className={cn("normal-case tracking-normal text-[12px] font-medium", className)} title={`${entityLabel(entity.type)}${entity.page ? ` · p. ${entity.page}` : ""}`}>
      <span className="text-[9.5px] font-semibold uppercase tracking-[0.12em] opacity-70">{entityLabel(entity.type)}</span>
      <span className="text-ink">{entity.value}</span>
    </Pill>
  );
}

export function AgentBadge({ name, className }: { name: string; className?: string }) {
  return (
    <Pill tone="indigo" dot className={className}>
      {name.replace(/_/g, " ")}
    </Pill>
  );
}

export function PrivacyBadge({ level, className }: { level: "private" | "shared" | "public" | "PRIVATE" | "RESTRICTED" | "PUBLIC" | string; className?: string }) {
  const norm = level.toLowerCase();
  if (norm === "public") return <Pill tone="success" className={className}>Public · Open Docket</Pill>;
  if (norm === "restricted" || norm === "shared") return <Pill tone="indigo" className={className}>Restricted · Chamber Team</Pill>;
  return <Pill tone="walnut" className={className}>Private · Solo Chamber</Pill>;
}

export function LanguageBadge({ language, className }: { language: CaseLanguage | string; className?: string }) {
  const label = language === "hi" ? "हिन्दी" : language === "mixed" ? "EN · हिन्दी" : language.toUpperCase();
  return (
    <Pill tone="neutral" className={cn(language !== "en" && "font-devanagari normal-case tracking-normal text-[11.5px]", className)}>
      {label}
    </Pill>
  );
}

/* -------------------------------------------------------------- status */

const CASE_STATUS: Record<CaseStatusValue, { tone: Tone; label: string }> = {
  open: { tone: "brass", label: "Open" },
  draft: { tone: "neutral", label: "Draft" },
  active: { tone: "brass", label: "Active" },
  under_review: { tone: "warning", label: "Under review" },
  closed: { tone: "navy", label: "Closed" },
  archived: { tone: "neutral", label: "Archived" },
};

export function CaseStatus({ status, className }: { status: CaseStatusValue | string; className?: string }) {
  const meta = CASE_STATUS[status as CaseStatusValue] ?? { tone: "neutral" as Tone, label: titleCase(status) };
  return (
    <Pill tone={meta.tone} dot className={className}>
      {meta.label}
    </Pill>
  );
}

const PROCESSING: Record<ProcessingStatusValue, { tone: Tone; label: string; icon: ReactNode }> = {
  queued: { tone: "neutral", label: "Queued", icon: <Clock className="h-3 w-3" aria-hidden /> },
  processing: {
    tone: "indigo",
    label: "Processing",
    icon: (
      <span className="relative flex items-center justify-center">
        <LoaderCircle className="h-3 w-3 animate-spin" aria-hidden />
        <span className="absolute -top-0.5 -right-0.5 h-1.5 w-1.5 rounded-full bg-copper animate-ping" aria-hidden />
      </span>
    ),
  },
  processed: { tone: "success", label: "Processed", icon: <Check className="h-3 w-3" aria-hidden /> },
  failed: { tone: "danger", label: "Failed", icon: <CircleAlert className="h-3 w-3" aria-hidden /> },
  needs_review: { tone: "warning", label: "Needs review", icon: <TriangleAlert className="h-3 w-3" aria-hidden /> },
};

export function ProcessingStatus({ status, className }: { status: ProcessingStatusValue | string; className?: string }) {
  const meta = PROCESSING[status as ProcessingStatusValue] ?? { tone: "neutral" as Tone, label: titleCase(status), icon: null };
  return (
    <Pill tone={meta.tone} icon={meta.icon} className={className}>
      {meta.label}
    </Pill>
  );
}

/** Document-level status is the processing pipeline status; kept as a named alias for clarity at call sites. */
export const DocumentStatus = ProcessingStatus;

/* ---------------------------------------------------------- confidence */

export function ConfidenceIndicator({
  value,
  label = "Confidence",
  tone = "ai",
  className,
}: {
  value?: number | null;
  label?: string;
  tone?: "ai" | "retrieval";
  className?: string;
}) {
  const ratio = toRatio(value);
  if (ratio === null) return null;
  const percent = Math.round(ratio * 100);
  const qualifier = ratio >= 0.75 ? "High" : ratio >= 0.5 ? "Moderate" : "Low";
  const fill = tone === "ai" ? "bg-indigo-ai" : "bg-brass";
  const track = tone === "ai" ? "bg-indigo-ai/15" : "bg-brass/20";
  const text = tone === "ai" ? "text-indigo-ai" : "text-walnut";
  return (
    <div className={cn("min-w-[150px]", className)} role="img" aria-label={`${label} ${percent} percent, ${qualifier.toLowerCase()}`}>
      <div className="flex items-center justify-between gap-3 text-[10.5px] font-semibold uppercase tracking-[0.14em] text-muted">
        <span>{label}</span>
        <span className={text}>
          {percent}% · {qualifier}
        </span>
      </div>
      <div className={cn("mt-1.5 h-[3px] w-full", track)}>
        <div className={cn("h-full", fill)} style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
}
