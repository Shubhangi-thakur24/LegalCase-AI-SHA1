import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, CheckCircle2, ExternalLink, FileText, Info, Scale, ShieldAlert } from "lucide-react";
import type { LegalCaseResearchResult, LegalCaseResearchSource } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Pill } from "@/components/legal/Badges";
import { cn } from "@/utils/cn";
import { SafeMarkdown } from "@/components/chat/safeMarkdown";

const OUTCOME_META: Record<string, { label: string; tone: "success" | "warning" | "danger" | "neutral" }> = {
  answered: { label: "Grounded synthesis", tone: "success" },
  insufficient_evidence: { label: "Insufficient evidence", tone: "warning" },
  no_evidence: { label: "No matching evidence", tone: "neutral" },
  generation_failed: { label: "Synthesis unavailable", tone: "danger" },
};

const NONE_VALUES = new Set(["", "none", "none.", "n/a", "not applicable", "-"]);

function hasText(value?: string | null): value is string {
  return Boolean(value && !NONE_VALUES.has(value.trim().toLowerCase()));
}

export function formatResearchError(error: unknown): { title: string; detail: string; kind: "private" | "rate_limit" | "error" } {
  const status = (error as { status?: number })?.status;
  const message = error instanceof Error ? error.message : String(error || "The research request could not be completed.");
  if (status === 403 || message.toLowerCase().includes("private")) {
    return {
      title: "Restricted by case confidentiality",
      detail: message || "External web research or unauthorized documents are blocked for PRIVATE cases.",
      kind: "private",
    };
  }
  if (status === 429) {
    return {
      title: "Research rate limit reached",
      detail: "Too many research queries in a short window. Wait a moment and try again.",
      kind: "rate_limit",
    };
  }
  return { title: "Research unavailable", detail: message, kind: "error" };
}

export function ResearchResultView({
  result,
  caseId,
  onAddSourceToDraft,
  draftSources,
  canAddToDraft = false,
  compact = false,
}: {
  result: LegalCaseResearchResult;
  caseId?: string;
  onAddSourceToDraft?: (source: LegalCaseResearchSource) => void;
  draftSources?: LegalCaseResearchSource[];
  canAddToDraft?: boolean;
  compact?: boolean;
}) {
  const outcomeMeta = OUTCOME_META[result.outcome] ?? { label: result.outcome || "Complete", tone: "neutral" as const };
  const citations = result.sources.map((source, index) => ({
    id: source.id,
    label: source.label?.replace(/^\[|\]$/g, "") || String(index + 1),
    documentId: source.documentId,
    documentName: source.title || source.filename,
    excerpt: source.excerpt,
    url: source.url,
  }));
  const isEmptyOutcome = result.outcome === "no_evidence" || result.outcome === "insufficient_evidence" || result.outcome === "generation_failed";
  const fallbackMessage =
    result.userMessage ||
    (result.outcome === "no_evidence"
      ? "No matching evidence was found in the authorized case documents or legal sources."
      : result.outcome === "insufficient_evidence"
        ? "The retrieved passages did not contain sufficient grounded evidence to answer this question."
        : "An answer could not be synthesized from the retrieved evidence.");

  if (compact) {
    const answer = result.shortAnswer || result.answer || fallbackMessage;
    const conciseAnswer = answer.length > 520 ? `${answer.slice(0, 517).trimEnd()}…` : answer;
    const sources = result.sources.filter((source) => source.url).slice(0, 5);
    return (
      <div className="space-y-3">
        <SafeMarkdown markdown={conciseAnswer} citations={citations} caseId={caseId} />
        {sources.length > 0 && (
          <div className="space-y-1.5 border-t border-line pt-2">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted">Sources</p>
            {sources.map((source) => (
              <a key={source.id} href={source.url!} target="_blank" rel="noreferrer" className="flex items-start gap-1.5 text-[12px] text-navy underline decoration-line underline-offset-2 hover:text-brass">
                <ExternalLink className="mt-0.5 h-3 w-3 shrink-0" aria-hidden />
                <span>{source.title || source.label || source.id}</span>
              </a>
            ))}
          </div>
        )}
        {result.warnings.length > 0 && <p className="text-[11px] text-muted">{result.warnings[0]}</p>}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Pill tone={outcomeMeta.tone} dot>
            {outcomeMeta.label}
          </Pill>
          <span className="text-[11px] font-medium text-muted">
            {result.evidenceCount} {result.evidenceCount === 1 ? "passage" : "passages"}
          </span>
        </div>
        <span className="text-[10.5px] text-muted">Authorized case filings &amp; statutory corpus</span>
      </div>

      {/* Explicit empty / insufficient / generation_failed state */}
      {isEmptyOutcome && !hasText(result.answer) && (
        <div
          role="status"
          className={cn(
            "rounded-[3px] border p-4 text-[13px]",
            result.outcome === "generation_failed"
              ? "border-danger/35 bg-danger-soft/40 text-danger"
              : "border-warning/40 bg-warning-soft/40 text-ink"
          )}
        >
          <div className="flex items-start gap-2.5">
            {result.outcome === "generation_failed" ? (
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
            ) : (
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
            )}
            <div className="space-y-1">
              <p className="font-semibold">{outcomeMeta.label}</p>
              <p className="leading-relaxed text-ink/85">{fallbackMessage}</p>
            </div>
          </div>
        </div>
      )}

      {/* Primary grounded answer */}
      {(hasText(result.shortAnswer) || hasText(result.answer)) && (
        <div className="rounded-[3px] border border-line bg-paper/80 p-4">
          <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-brass">
            <Scale className="h-3 w-3 shrink-0 text-brass" />
            <span>Short Answer &amp; Synthesis</span>
          </div>
          <div className="mt-2 font-serif text-[15.5px] leading-relaxed"><SafeMarkdown markdown={result.shortAnswer || result.answer || ""} citations={citations} caseId={caseId} /></div>
        </div>
      )}

      {/* Structured Sections */}
      <div className="space-y-2">
        {hasText(result.legalPrinciples) && (
          <details open className="rounded-[3px] border border-line bg-paper/60 p-3 text-[12.5px]">
            <summary className="cursor-pointer font-semibold text-ink">Legal Principles</summary>
            <div className="mt-2 leading-relaxed text-ink/90"><SafeMarkdown markdown={result.legalPrinciples || ""} citations={citations} caseId={caseId} /></div>
          </details>
        )}
        {hasText(result.supportingSources) && (
          <details className="rounded-[3px] border border-line bg-paper/60 p-3 text-[12.5px]">
            <summary className="cursor-pointer font-semibold text-ink">Supporting Sources Summary</summary>
            <div className="mt-2 leading-relaxed text-ink/90"><SafeMarkdown markdown={result.supportingSources || ""} citations={citations} caseId={caseId} /></div>
          </details>
        )}
        {hasText(result.conflictsAndGaps) && (
          <details className="rounded-[3px] border border-line bg-paper/60 p-3 text-[12.5px]">
            <summary className="cursor-pointer font-semibold text-ink">Conflicts and Gaps</summary>
            <div className="mt-2 leading-relaxed text-ink/90"><SafeMarkdown markdown={result.conflictsAndGaps || ""} citations={citations} caseId={caseId} /></div>
          </details>
        )}
        {hasText(result.limitations) && (
          <details className="rounded-[3px] border border-line bg-paper/60 p-3 text-[12.5px]">
            <summary className="cursor-pointer font-semibold text-ink">Limitations</summary>
            <div className="mt-2 leading-relaxed text-ink/90"><SafeMarkdown markdown={result.limitations || ""} citations={citations} caseId={caseId} /></div>
          </details>
        )}
      </div>

      {/* Statutory Crosswalk (IPC/CrPC/IEA -> BNS/BNSS/BSA 2023) */}
      {result.statutoryCrosswalk && result.statutoryCrosswalk.length > 0 && (
        <div className="rounded-[3px] border border-brass/40 bg-ivory p-3.5">
          <p className="text-[10.5px] font-semibold uppercase tracking-wider text-walnut">
            Statutory Crosswalk (IPC/CrPC/IEA ↔ BNS/BNSS/BSA 2023)
          </p>
          <div className="mt-2 space-y-1.5">
            {result.statutoryCrosswalk.map((cw, idx) => (
              <div key={`${cw.sourceStatute}-${cw.sourceSection}-${idx}`} className="flex flex-wrap items-center gap-2 text-[12px]">
                <Pill tone="navy">
                  {cw.sourceStatute} §{cw.sourceSection}
                </Pill>
                <ArrowRight className="h-3 w-3 text-brass" aria-hidden />
                <Pill tone="brass">
                  {cw.targetStatute} §{cw.targetSection}
                </Pill>
                <span className="text-ink/85">{cw.offenseTitle}</span>
                <span className="text-[11px] text-muted">({cw.equivalence})</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Verifiable Source Cards */}
      {result.sources.length > 0 && (
        <div className="space-y-2">
          <p className="text-[10.5px] font-semibold uppercase tracking-wider text-muted">
            Cited Authorities &amp; Case Passages ({result.sources.length})
          </p>
          <ul className="space-y-2">
            {result.sources.map((source) => {
              const verification = source.status || "unverified";
              const isVerified = verification === "verified";
              const alreadyAdded = Boolean(draftSources?.some((item) => item.id === source.id));

              return (
                <li key={source.id} className="rounded-[3px] border border-line border-l-2 border-l-brass bg-paper/70 p-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Pill tone={isVerified ? "success" : "warning"}>
                          {isVerified ? <CheckCircle2 className="h-2.5 w-2.5" /> : null}
                          {verification}
                        </Pill>
                        <Pill tone="neutral">{source.kind === "similar_judgment" ? "Judgment" : "Case Document"}</Pill>
                      </div>
                      <p className="mt-1.5 text-[12.5px] font-semibold text-ink">
                        {source.label || source.title || source.filename || source.id}
                        {source.page ? ` · Page ${source.page}` : ""}
                        {source.citation ? ` · ${source.citation}` : ""}
                      </p>
                    </div>
                    {onAddSourceToDraft && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="!text-ink"
                        onClick={() => onAddSourceToDraft(source)}
                        disabled={!(source.excerpt ?? "").trim() || !canAddToDraft || alreadyAdded}
                      >
                        {alreadyAdded ? "Added to argument" : "Add passage to draft"}
                      </Button>
                    )}
                  </div>

                  {source.excerpt && (
                    <p className="mt-2 whitespace-pre-line font-serif text-[13.5px] italic leading-relaxed text-ink/90">
                      “{source.excerpt}”
                    </p>
                  )}

                  <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px]">
                    {source.documentId && caseId && (
                      <Link
                        to={`/cases/${encodeURIComponent(caseId)}/documents/${encodeURIComponent(source.documentId)}`}
                        className="inline-flex items-center gap-1 font-medium text-navy underline hover:text-brass"
                      >
                        <FileText className="h-3 w-3" />
                        Open case document
                      </Link>
                    )}
                    {source.url && (
                      <a
                        href={source.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-navy underline hover:text-brass"
                      >
                        <ExternalLink className="h-3 w-3" />
                        Open source
                      </a>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {/* Warnings */}
      {result.warnings && result.warnings.length > 0 && (
        <ul className="list-disc space-y-1 rounded-[3px] border border-warning/30 bg-warning-soft/30 p-3 pl-7 text-[11.5px] text-ink/85">
          {result.warnings.map((warning, index) => (
            <li key={`${index}-${warning}`}>{warning}</li>
          ))}
        </ul>
      )}

      <div className="flex items-center gap-1.5 border-t border-line/50 pt-2.5 text-[10.5px] text-muted">
        <Info className="h-3 w-3 shrink-0 text-brass" />
        <span>Grounded strictly in authorized case records and statutory authorities. Verify original court files before submission.</span>
      </div>
    </div>
  );
}
