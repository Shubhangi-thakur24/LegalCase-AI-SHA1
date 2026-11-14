import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw } from "lucide-react";
import { analysisApi } from "@/api/analysis";
import { describeError, type UserFacingError } from "@/api/client";
import type { AnalysisReport } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { formatDate } from "@/utils/format";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { NumberedSection } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, InlineNotice, ResourceBoundary } from "@/components/ui/States";
import { AgentBadge, CitationBadge, ConfidenceIndicator, LegalProvisionBadge } from "@/components/legal/Badges";
import { SourceCard, evidenceToCitation } from "@/components/legal/SourceCard";

const POLL_MS = 8000;

function Prose({ text }: { text: string }) {
  return <p className="max-w-3xl whitespace-pre-line font-serif text-[17px] leading-[1.75] text-ink/90">{text}</p>;
}

function NumberedList({ items }: { items: string[] }) {
  return (
    <ol className="max-w-3xl space-y-3">
      {items.map((item, index) => (
        <li key={index} className="flex gap-4">
          <span className="w-6 shrink-0 font-serif text-[13px] italic text-brass">{String(index + 1).padStart(2, "0")}</span>
          <p className="font-serif text-[16.5px] leading-relaxed text-ink/90">{item}</p>
        </li>
      ))}
    </ol>
  );
}

/**
 * Renders only sections for which the backend returned data — no decorative
 * sections, no fabricated findings, no outcome prediction.
 */
function Report({ report, caseId }: { report: AnalysisReport; caseId: string }) {
  const has = <T,>(value: T[] | undefined): value is T[] => Array.isArray(value) && value.length > 0;
  let numeral = 0;
  const next = () => ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"][numeral++] ?? String(numeral);

  return (
    <div>
      {report.summary && (
        <NumberedSection numeral={next()} title="Summary" id="summary" description="AI-generated analysis. Verify each point against the cited sources.">
          <Prose text={report.summary} />
        </NumberedSection>
      )}
      {has(report.facts) && (
        <NumberedSection numeral={next()} title="Facts" id="facts" description="As drawn from the documents in this case.">
          <NumberedList items={report.facts} />
        </NumberedSection>
      )}
      {has(report.legalIssues) && (
        <NumberedSection numeral={next()} title="Legal issues" id="issues">
          <NumberedList items={report.legalIssues} />
        </NumberedSection>
      )}
      {has(report.relevantSections) && (
        <NumberedSection
          numeral={next()}
          title="Relevant provisions"
          id="sections"
          description="Provisions identified for this case. They are candidates for review, not determinations that a provision applies."
        >
          <ul className="max-w-3xl divide-y divide-line-soft">
            {report.relevantSections.map((section, index) => (
              <li key={`${section.provision}-${index}`} className="flex flex-col gap-2 py-3 sm:flex-row sm:items-start sm:gap-5">
                <LegalProvisionBadge provision={section.provision} act={section.act} className="shrink-0" />
                {section.note && <p className="text-[14px] leading-relaxed text-ink/85">{section.note}</p>}
              </li>
            ))}
          </ul>
        </NumberedSection>
      )}
      {has(report.evidence) && (
        <NumberedSection numeral={next()} title="Evidence" id="evidence" description="Passages relied on, with page and paragraph.">
          <div className="grid max-w-5xl gap-3 md:grid-cols-2">
            {report.evidence.map((item, index) => (
              <SourceCard key={item.id} citation={evidenceToCitation(item)} caseId={caseId} index={index + 1} />
            ))}
          </div>
        </NumberedSection>
      )}
      {has(report.similarCases) && (
        <NumberedSection
          numeral={next()}
          title="Similar cases"
          id="similar"
          description={
            <>
              Retrieved by relevance to this case — retrieval similarity is not a prediction of court outcomes.{" "}
                <Link to={`/cases/${caseId}/similar-cases`} className="link-brass">
                  Open the full list
                </Link>
            </>
          }
        >
          <ul className="max-w-3xl divide-y divide-line-soft">
            {report.similarCases.map((item) => (
              <li key={item.id} className="py-3">
                <p className="font-serif text-[17px] leading-snug text-ink">
                  {item.url ? (
                    <a href={item.url} target="_blank" rel="noreferrer" className="transition-colors hover:text-brass">
                      {item.title}
                    </a>
                  ) : (
                    item.title
                  )}
                </p>
                <p className="mt-0.5 text-[12.5px] text-muted">
                  {[item.court, item.date ? formatDate(item.date) : null, item.citation].filter(Boolean).join(" · ")}
                </p>
                {item.reason && <p className="mt-1.5 text-[13.5px] leading-relaxed text-ink/80">{item.reason}</p>}
              </li>
            ))}
          </ul>
        </NumberedSection>
      )}
      {report.reasoning && (
        <NumberedSection numeral={next()} title="Reasoning" id="reasoning" description="AI-generated. How the evidence and the law connect, step by step.">
          <Prose text={report.reasoning} />
        </NumberedSection>
      )}
      {has(report.limitations) && (
        <NumberedSection numeral={next()} title="Limitations" id="limitations" description="What this analysis could not establish.">
          <ul className="max-w-3xl space-y-2.5 border-l-2 border-warning/60 pl-4">
            {report.limitations.map((item, index) => (
              <li key={index} className="text-[14.5px] leading-relaxed text-ink/85">
                {item}
              </li>
            ))}
          </ul>
        </NumberedSection>
      )}
      {has(report.sources) && (
        <NumberedSection numeral={next()} title="Sources" id="sources" description="Documents and sources this analysis relied on.">
          <div className="flex flex-wrap gap-2">
            {report.sources.map((citation, index) => (
              <CitationBadge key={citation.id} citation={citation} caseId={caseId} index={index + 1} />
            ))}
          </div>
        </NumberedSection>
      )}
      <div className="border-t border-line pt-5 text-[12px] leading-relaxed text-muted">
        AI-generated analysis for understanding and research. Verify each point against the cited sources; this is not
        legal advice and does not predict any court outcome.
      </div>
    </div>
  );
}

export default function CaseAnalysisPage() {
  const detail = useCase();
  const resource = useResource((signal) => analysisApi.get(detail.id, signal), [detail.id], { subject: "the analysis" });
  const [working, setWorking] = useState(false);
  const [actionError, setActionError] = useState<UserFacingError | null>(null);

  const report = resource.status === "success" ? resource.data : undefined;
  const pending = report?.status === "pending";
  const [fieldError, setFieldError] = useState<string | null>(null);

  /* Poll only while the backend reports the analysis as pending. */
  useEffect(() => {
    if (!pending) return;
    const timer = window.setInterval(() => resource.reload(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [pending, resource.reload]);

  const generate = async () => {
    setWorking(true);
    setActionError(null);
    setFieldError(null);
    try {
      const report = await analysisApi.generate(detail.id);
      resource.setData(report);
    } catch (error) {
      const described = describeError(error, "the analysis");
      setActionError(described);
      setFieldError(Object.entries(described.fieldErrors)[0]?.[1] ?? null);
    } finally {
      setWorking(false);
    }
  };

  const runDenied = actionError?.kind === "forbidden";

  return (
    <div>
      <div className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="eyebrow">Legal analysis</p>
          <h2 className="mt-2 font-serif text-[1.7rem] font-medium leading-tight text-ink">Evidence-grounded analysis of this case.</h2>
          <p className="mt-2 max-w-xl text-[13.5px] leading-relaxed text-muted">
            Specialised agents read the documents, retrieve the law and connect the two. Every section points back to a
            page or a source. This analysis supports understanding; it does not predict court outcomes.
          </p>
        </div>
        {report?.status === "ready" && !runDenied && (
          <div className="flex flex-col items-start gap-2 sm:items-end">
            {generateButton("Regenerate")}
            {report.generatedAt && <span className="text-[11.5px] text-muted">Generated {formatDate(report.generatedAt, { time: true })}</span>}
          </div>
        )}
      </div>

      {actionError && report?.status !== "failed" && (
        <ErrorState error={actionError} compact className="mt-5" extra={fieldError ? <p className="mt-2 text-[13px] text-ink/85">{fieldError}</p> : undefined} />
      )}

      <div className="mt-2">
        <ResourceBoundary
          resource={resource}
          loadingLabel="Loading analysis"
          notFound={
            <EmptyState
              className="mt-6"
              title="No case analysis is available yet."
              description="Generate an analysis once the case has at least one processed document. It takes a few moments and can be regenerated as documents change."
              action={
                runDenied ? undefined : (
                  <Button size="sm" onClick={() => void generate()} loading={working} leadingIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden />}>
                    Run analysis
                  </Button>
                )
              }
            />
          }
          forbidden={
            <ErrorState
              compact
              error={{
                kind: "forbidden",
                title: "You do not have access to this analysis.",
                detail: "Your account does not have permission to view the analysis for this case.",
                retryable: false,
                fieldErrors: {},
              }}
              extra={<Link to={`/cases/${detail.id}`} className="link-brass">Back to case</Link>}
            />
          }
        >
          {(report) => (
            <>
              {report.status === "pending" && (
                <InlineNotice
                  tone="ai"
                  className="mt-5"
                  action={<Button variant="secondary" size="sm" onClick={resource.reload}>Check now</Button>}
                >
                  Analysis is in progress. This page refreshes on its own every few seconds.
                </InlineNotice>
              )}
              {report.status === "failed" && (
                <div className="mt-5">
                  {runDenied ? (
                    <ErrorState
                      compact
                      error={{
                        kind: "forbidden",
                        title: "You do not have permission to run analysis.",
                        detail: "Your account is not permitted to run analysis for this case.",
                        retryable: false,
                        fieldErrors: {},
                      }}
                      extra={<Link to={`/cases/${detail.id}`} className="link-brass">Back to case</Link>}
                    />
                  ) : (
                    <ErrorState
                      error={{
                        kind: "processing",
                        title: "Analysis did not complete",
                        detail: report.failureReason ?? "The service could not finish this analysis. You can try again.",
                        retryable: true,
                        fieldErrors: {},
                      }}
                      onRetry={() => void generate()}
                    />
                  )}
                </div>
              )}
              {report.status === "ready" && (
                <>
                  {(report.agents?.length || report.confidence != null) && (
                    <div className="mt-5">
                      <div className="flex flex-wrap items-center gap-4">
                        {report.agents?.map((agent) => (
                              <AgentBadge key={agent} name={agent} />
                            ))}
                        {report.confidence != null && (
                          <ConfidenceIndicator value={report.confidence} label="Analysis confidence" className="max-w-[260px]" />
                        )}
                      </div>
                      {report.confidence != null && (
                        <p className="mt-2 max-w-2xl text-[11.5px] leading-relaxed text-muted">
                          Confidence reflects this analysis run. It is not a prediction of a court outcome.
                        </p>
                      )}
                    </div>
                  )}
                  <div className="mt-6">
                    <Report report={report} caseId={detail.id} />
                  </div>
                </>
              )}
            </>
          )}
        </ResourceBoundary>
      </div>
    </div>
  );

  function generateButton(label: string) {
    return (
      <Button size="sm" onClick={() => void generate()} loading={working} leadingIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden />}>
        {label}
      </Button>
    );
  }
}
