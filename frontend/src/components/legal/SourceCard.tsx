import { Link } from "react-router-dom";
import { ExternalLink } from "lucide-react";
import type { Citation, EvidenceItem } from "@/api/types";
import { cn } from "@/utils/cn";
import { citationMeta } from "./Badges";

const SURFACE: Record<string, { wrap: string; label: string }> = {
  evidence: { wrap: "border-brass/45 bg-ivory", label: "text-brass" },
  legal_source: { wrap: "border-navy/25 bg-paper", label: "text-navy" },
  retrieved_case: { wrap: "border-walnut/35 bg-parchment/60", label: "text-walnut" },
};

export function evidenceToCitation(item: EvidenceItem): Citation {
  return {
    id: item.id,
    kind: "evidence",
    label: item.label ?? item.documentName ?? "Evidence",
    documentId: item.documentId,
    documentName: item.documentName,
    page: item.page,
    paragraph: item.paragraph,
    excerpt: item.excerpt,
  };
}

/** Source material shown beside analysis or conversation, never styled as AI output. */
export function SourceCard({ citation, caseId, index, compact = false, className }: { citation: Citation; caseId?: string; index?: number; compact?: boolean; className?: string }) {
  const meta = citationMeta(citation.kind);
  const surface = (citation.kind && SURFACE[citation.kind]) ? SURFACE[citation.kind] : SURFACE.evidence;
  const hasPage = citation.page != null && citation.page !== 0 && !isNaN(Number(citation.page));
  const hasParagraph = citation.paragraph != null && citation.paragraph !== "" && citation.paragraph !== "null";
  const locator = [
    citation.documentName,
    hasPage ? `p. ${citation.page}` : null,
    hasParagraph ? `¶ ${citation.paragraph}` : null,
    citation.provision,
    citation.caseTitle,
  ].filter(Boolean);
  const documentHref = citation.documentId && caseId ? `/cases/${caseId}/documents/${citation.documentId}` : null;
  const statuteCode = citation.statuteActId?.split("_")[0]?.toUpperCase();
  const statuteHref = citation.statuteActId && citation.statuteSection
    ? `/laws/${encodeURIComponent(citation.statuteActId)}/${encodeURIComponent(citation.statuteSection)}`
    : null;

  return (
    <article className={cn("rounded-[4px] border", compact ? "p-3.5" : "p-4", surface.wrap, className)}>
      <div className="flex items-start justify-between gap-3">
        <p className={cn("text-[9.5px] font-bold uppercase tracking-[0.16em]", surface.label)}>
          {index !== undefined && <span className="mr-1.5 font-serif text-[11px] italic normal-case tracking-normal">[{index}]</span>}
          {meta.label}
        </p>
        {citation.url && (
          <a href={citation.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[11px] font-semibold text-muted transition-colors hover:text-ink" aria-label={`Open ${citation.label} in a new tab`}>
            Open <ExternalLink className="h-3 w-3" aria-hidden />
          </a>
        )}
      </div>
      <p className="mt-1.5 font-serif text-[15px] leading-snug text-ink">{citation.label}</p>
      {statuteHref && (
        <>
          <p className="mt-2 text-[11px] text-muted">{citation.sectionTitle || citation.provision || `Section ${citation.statuteSection}`} · {citation.corpus || "Verified legal source"}</p>
          <span className="mt-2 inline-flex rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700">{statuteCode || "STATUTE"}</span>
          <Link to={statuteHref} className="link-brass mt-2 block !text-[12px]">Read section</Link>
        </>
      )}
      {citation.excerpt && !compact && <p className="mt-2 font-serif text-[14px] italic leading-relaxed text-ink/80">“{citation.excerpt}”</p>}
      {locator.length > 0 && <p className="mt-2.5 text-[11.5px] text-muted">{locator.join(" · ")}</p>}
      {documentHref && (
        <Link to={documentHref} className="link-brass mt-2 !text-[12px]">
          Open in document
        </Link>
      )}
    </article>
  );
}
