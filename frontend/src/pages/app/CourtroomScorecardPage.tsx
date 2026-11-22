import { Link, useParams } from "react-router-dom";
import type { ReactNode } from "react";
import { ArrowLeft } from "lucide-react";
import { courtroomApi } from "@/api/courtroom";
import type { CourtroomEvaluation, CourtroomRound } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { formatDate, titleCase } from "@/utils/format";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { NumberedSection } from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { EmptyState, InlineNotice, ResourceBoundary } from "@/components/ui/States";
import { Pill } from "@/components/legal/Badges";

const SPEAKER_LABEL: Record<string, string> = {
  user: "Counsel (you)", opposing_counsel: "Vakil · opposing counsel", judge: "Nyaya · judicial assessment", witness: "Sakshi · hypothetical witness", evaluator: "Tula · hearing evaluator",
};

function Meta({ label, children }: { label: string; children: ReactNode }) {
  return <div className="min-w-0"><dt className="text-[10px] font-semibold uppercase tracking-[0.13em] text-muted">{label}</dt><dd className="mt-1 break-words text-[13px] text-ink">{children}</dd></div>;
}

function FindingList({ title, items, tone = "neutral", empty = "Not reported by the evaluator." }: {
  title: string; items?: string[]; tone?: "neutral" | "warning" | "success"; empty?: string;
}) {
  const style = tone === "success" ? "border-success/50" : tone === "warning" ? "border-warning/60" : "border-line";
  return <section className={`min-w-0 border-l-2 ${style} pl-4`}>
    <h4 className="font-serif text-[17px] text-ink">{title}</h4>
    {items && items.length > 0
      ? <ul className="mt-2 list-disc space-y-2 pl-4 text-[13.5px] leading-relaxed text-ink/85">{items.map((item, index) => <li key={`${title}-${index}`}>{item}</li>)}</ul>
      : <p className="mt-2 text-[12.5px] leading-relaxed text-muted">{empty}</p>}
  </section>;
}

function AgentStructuredDetails({ round }: { round: CourtroomRound }) {
  const data = round.agentResult?.structuredData;
  if (!data) return null;
  const items = round.speaker === "opposing_counsel"
    ? ["arguments", "overallLimitations", "unverifiedIssues"]
    : round.speaker === "judge"
      ? ["issuesAssessed", "unresolvedQuestions", "missingInformation", "limitations"]
      : [];
  const hasDetails = items.some((key) => {
    const value = data[key];
    return Array.isArray(value) && value.length > 0;
  });
  if (!hasDetails) return null;
  return <details className="mt-3 border-t border-line pt-3 text-[12.5px] text-muted">
    <summary className="cursor-pointer font-semibold text-ink">Review structured agent output</summary>
    {round.speaker === "opposing_counsel" && Array.isArray(data.arguments) && <div className="mt-3 space-y-3">{data.arguments.map((raw: any, index: number) => {
      if (!raw || typeof raw !== "object") return null;
      const argument = raw as Record<string, unknown>;
      const list = (key: string) => Array.isArray(argument[key]) ? (argument[key] as unknown[]).filter((item): item is string => typeof item === "string") : [];
      return <article key={String(argument.argumentId ?? index)} className="border border-line bg-paper/70 p-3">
        <p className="font-semibold text-ink">{String(argument.title ?? `Argument ${index + 1}`)}</p>
        {typeof argument.argumentSummary === "string" && <p className="mt-1 leading-relaxed text-ink/85">{argument.argumentSummary}</p>}
        <p className="mt-2 text-[10px] font-semibold uppercase text-warning">Agent-reported verification: {String(argument.verificationStatus ?? "not provided")} · not independently checked</p>
        {list("premises").length > 0 && <p className="mt-2"><strong>Premises:</strong> {list("premises").join(" · ")}</p>}
        {typeof argument.counterpoint === "string" && <p className="mt-2"><strong>Counterpoint:</strong> {argument.counterpoint}</p>}
        {(["assumptions", "informationGaps", "uncertaintyNotes", "authorityRefs"] as const).map((key) => list(key).length > 0 && <p key={key} className="mt-2"><strong>{({ assumptions: "Assumptions", informationGaps: "Information gaps", uncertaintyNotes: "Uncertainty notes", authorityRefs: "Unverified authority references" })[key]}:</strong> {list(key).join(" · ")}</p>)}
      </article>;
    })}</div>}
    {round.speaker === "judge" && Array.isArray(data.issuesAssessed) && <div className="mt-3 space-y-3">{data.issuesAssessed.map((raw: any, index: number) => {
      if (!raw || typeof raw !== "object") return null;
      const issue = raw as Record<string, unknown>;
      const unresolved = Array.isArray(issue.unresolved) ? issue.unresolved.filter((item): item is string => typeof item === "string") : [];
      return <article key={index} className="border-l-2 border-brass/50 pl-3">
        <p className="font-semibold text-ink">{String(issue.issue || "Issue assessment")}</p>
        {typeof issue.assessment === "string" && <p className="mt-1 leading-relaxed">{issue.assessment}</p>}
        {unresolved.length > 0 && <p className="mt-1"><strong>Unresolved:</strong> {unresolved.join(" · ")}</p>}
      </article>;
    })}</div>}
    {items.filter((key) => key !== "arguments" && key !== "issuesAssessed").map((key) => {
      const value = data[key];
      if (!Array.isArray(value) || value.length === 0) return null;
      const strings = value.filter((item): item is string => typeof item === "string");
      return strings.length ? <p key={key} className="mt-3"><strong>{titleCase(key.replace(/[A-Z]/g, (letter) => ` ${letter.toLowerCase()}`))}:</strong> {strings.join(" · ")}</p> : null;
    })}
  </details>;
}

function EvidenceReferences({ rounds }: { rounds: CourtroomRound[] }) {
  const references = rounds.flatMap((round) => (round.citations ?? []).map((citation: any) => ({ round, citation })));
  return <NumberedSection numeral="V" title="Evidence and citation traceability" description="References are shown as they appeared in agent output; this workflow does not resolve or independently verify their sources.">
    {references.length === 0
      ? <EmptyState compact title="No source references were attached" description="The transcript and evaluation did not include a resolvable source citation." />
      : <ul className="space-y-3">{references.map(({ round, citation }, index) => <li key={`${citation.id}:${index}`} className="min-w-0 border border-line bg-paper p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="break-all font-medium text-ink">{citation.label || "Source not available"}</p>
          <Pill tone="warning">Not independently verified</Pill>
        </div>
        <p className="mt-1 text-[11px] text-muted">Agent reference from {SPEAKER_LABEL[round.speaker] ?? titleCase(round.speaker)}{citation.page !== undefined ? ` · page ${citation.page}` : ""}</p>
        {citation.excerpt && <blockquote className="mt-3 border-l-2 border-brass/50 pl-3 font-serif text-[14px] leading-relaxed text-ink/80">{citation.excerpt}</blockquote>}
        <p className="mt-2 text-[11px] text-warning">Source not available in the verified case-document index. The reference text and excerpt may be model-generated.</p>
      </li>)}</ul>}
    <InlineNotice tone="warning" className="mt-4">A citation appearing in agent output does not mean it was retrieved or verified. No verified source links were returned for this hearing.</InlineNotice>
  </NumberedSection>;
}

function ArgumentAnalysis({ rounds }: { rounds: CourtroomRound[] }) {
  const turns = rounds.map((round, index) => ({ round, index })).filter(({ round }) => round.speaker === "user");
  return <NumberedSection numeral="IV" title="Argument analysis" description="Turn-level views are paired from the recorded transcript. Tula returns hearing-level findings, not a supported/contradicted verdict for each argument.">
    {turns.length === 0
      ? <EmptyState compact title="No user arguments were recorded" description="There is no argument turn to analyze." />
      : <ol className="space-y-4">{turns.map(({ round, index }, turnIndex) => {
        const end = turns[turnIndex + 1]?.index ?? rounds.length;
        const responses = rounds.slice(index + 1, end);
        const opposing = responses.find((item) => item.speaker === "opposing_counsel");
        const judicial = responses.find((item) => item.speaker === "judge");
        return <li key={round.id ?? index} className="min-w-0 rounded-[4px] border border-line bg-paper p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-brass">Argument {turnIndex + 1} · {round.stage ? titleCase(round.stage) : "Counsel submission"}</p>
            <Pill tone="neutral">{round.createdAt ? formatDate(round.createdAt, { time: true }) : "Time not available"}</Pill>
          </div>
          <p className="mt-3 whitespace-pre-line font-serif text-[16px] leading-relaxed text-ink">{round.content}</p>
          <div className="mt-4 grid gap-4 border-t border-line pt-4 md:grid-cols-2">
            <div><p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Vakil response</p>{opposing ? <><p className="mt-1 whitespace-pre-line text-[13px] leading-relaxed text-ink/85">{opposing.content}</p>{opposing.citations?.map((reference: any, refIndex: number) => <div key={`${reference.id}:${refIndex}`} className="mt-2 rounded border border-warning/30 bg-ivory p-2"><p className="break-all text-[11px] font-semibold text-ink">Agent reference: {reference.label || "Source not available"} · unverified</p>{reference.excerpt && <p className="mt-1 whitespace-pre-line font-serif text-[12px] text-muted">{reference.excerpt}</p>}</div>)}<AgentStructuredDetails round={opposing} /></> : <p className="mt-1 text-[12px] text-muted">Not available in the recorded session.</p>}</div>
            <div><p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">Nyaya assessment</p>{judicial ? <><p className="mt-1 whitespace-pre-line text-[13px] leading-relaxed text-ink/85">{judicial.content}</p><AgentStructuredDetails round={judicial} /></> : <p className="mt-1 text-[12px] text-muted">Not available in the recorded session.</p>}</div>
          </div>
        </li>;
      })}</ol>}
  </NumberedSection>;
}

function EvaluationFindings({ evaluation }: { evaluation: CourtroomEvaluation }) {
  const concernLists = [
    ["Unsupported claims", evaluation.unsupportedClaims],
    ["Unaddressed issues", evaluation.unaddressedIssues],
    ["Unverified authorities", evaluation.unverifiedAuthorities],
    ["Unresolved contradictions", evaluation.unresolvedContradictions],
  ] as const;
  return <>
    <NumberedSection numeral="VI" title="Strengths and weaknesses" description="Findings reported by Tula. An empty list means no items were reported; it does not establish that a category was clear.">
      <div className="grid gap-7 md:grid-cols-2">
        <FindingList title="Strengths" items={evaluation.strengths} tone="success" />
        <FindingList title="Weaknesses" items={evaluation.weaknesses} tone="warning" />
      </div>
    </NumberedSection>
    <NumberedSection numeral="VII" title="Missing information and verification flags" description="These are evaluator flags for follow-up, not definitive findings about the merits of a real case.">
      <div className="grid gap-6 md:grid-cols-2">
        <FindingList title="Missing information" items={evaluation.missingInformation ?? undefined} empty="No missing-information items were reported; this category may not have been independently assessed." />
        {concernLists.map(([title, items]) => <FindingList key={title} title={title} items={items ?? undefined} empty="No items were reported in this category." />)}
      </div>
      <InlineNotice className="mt-4">Tula returns these as hearing-level text flags. The current schema does not attach a related argument, source, explanation of materiality, or recommended verification action to each item.</InlineNotice>
    </NumberedSection>
    <NumberedSection numeral="VIII" title="Recommendations and next steps" description="Recommendations below are returned by the evaluator.">
      <FindingList title="Recommended improvements" items={evaluation.improvements ?? undefined} empty="No recommendations were returned." />
    </NumberedSection>
  </>;
}

export default function CourtroomScorecardPage() {
  const detail = useCase();
  const { sessionId = "" } = useParams();
  const hearingRoute = `/cases/${encodeURIComponent(detail.id)}/courtroom?sessionId=${encodeURIComponent(sessionId)}`;
  const resource = useResource((signal) => courtroomApi.getSession(detail.id, sessionId, signal), [detail.id, sessionId], { subject: "this hearing" });

  return <div>
    <div className="flex flex-wrap items-center justify-between gap-3">
      <Link to={hearingRoute} className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-muted transition-colors hover:text-ink">
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden />Return to this hearing
      </Link>
      <div className="flex flex-wrap gap-2">
        <ButtonLink to={`/cases/${encodeURIComponent(detail.id)}/courtroom/${encodeURIComponent(sessionId)}/quality`} size="sm" variant="secondary">Quality & provenance</ButtonLink>
        <ButtonLink to={`/cases/${encodeURIComponent(detail.id)}/courtroom/${encodeURIComponent(sessionId)}/report`} size="sm" variant="secondary">Prepare report</ButtonLink>
        <ButtonLink to="/courtroom" size="sm" variant="secondary">Courtroom dashboard</ButtonLink>
      </div>
    </div>

    <div className="mt-4">
      <ResourceBoundary resource={resource} loadingLabel="Opening scorecard">
        {(session) => {
          const evaluation = session.evaluation;
          const criteria = evaluation?.criteria ?? [];
          const turns = session.rounds.filter((round) => round.speaker === "user").length;
          const findingsExist = Boolean(evaluation && (
            evaluation.overall !== null && evaluation.overall !== undefined
            || evaluation.summary || criteria.length || evaluation.strengths?.length || evaluation.weaknesses?.length
            || evaluation.unsupportedClaims?.length || evaluation.unaddressedIssues?.length
            || evaluation.unverifiedAuthorities?.length || evaluation.unresolvedContradictions?.length
            || evaluation.missingInformation?.length || evaluation.improvements?.length || evaluation.limitations?.length
          ));

          return <>
            <header className="border-b border-line pb-5">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
                <div className="min-w-0">
                  <p className="eyebrow">Post-hearing review</p>
                  <h2 className="display mt-2 break-words text-[1.7rem] sm:text-[2.1rem]">{detail.title || "Courtroom scorecard"}</h2>
                  <p className="mt-2 text-[13px] text-muted">{detail.caseNumber ? `Case ${detail.caseNumber} · ` : ""}{session.position ? `Argued as ${titleCase(session.position)}` : "Role not available"}</p>
                </div>
                <Pill tone={session.status === "completed" ? "success" : "warning"}>{titleCase(session.status)}</Pill>
              </div>
            </header>

            <NumberedSection numeral="I" title="Hearing summary" description="Metadata returned for this case and persisted session.">
              <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">
                <Meta label="Case title">{detail.title || "Not available"}</Meta>
                <Meta label="Case identifier">{detail.caseNumber || detail.id || "Not available"}</Meta>
                <Meta label="Case type">{detail.caseType ? titleCase(detail.caseType) : "Not available"}</Meta>
                <Meta label="Language recorded on case">{detail.language ? ({ en: "English", hi: "Hindi", mixed: "Hindi and English" }[detail.language]) : "Not available"}</Meta>
                <Meta label="Session identifier"><span className="font-mono text-[11px]">{session.id}</span></Meta>
                <Meta label="Session status">{titleCase(session.status)}</Meta>
                <Meta label="User arguments recorded">{turns}</Meta>
                <Meta label="Transcript entries">{session.rounds.length}</Meta>
                <Meta label="Created">{formatDate(session.createdAt, { time: true })}</Meta>
                <Meta label="Completed">{formatDate(session.completedAt, { time: true })}</Meta>
                <Meta label="Evaluation status">{evaluation ? titleCase(evaluation.status || "available") : "Not available"}</Meta>
                <Meta label="Evaluation recorded">{evaluation ? formatDate(session.completedAt, { time: true }) : "Not available"}</Meta>
              </dl>
            </NumberedSection>

            {!evaluation && <div className="my-5">{session.status === "completed"
              ? <EmptyState title="Evaluation unavailable" description="The hearing is complete, but this session has no persisted Tula evaluation." action={<ButtonLink to={hearingRoute} size="sm" variant="secondary">Return to this hearing</ButtonLink>} />
              : <InlineNotice tone="warning" action={<ButtonLink to={hearingRoute} size="sm" variant="secondary">Return to this hearing</ButtonLink>}>The evaluation is pending. Conclude the hearing from its workspace to request Tula’s evaluation.</InlineNotice>}
            </div>}

            {evaluation && <>
              {evaluation.status && evaluation.status.toLowerCase() !== "complete" && evaluation.status.toLowerCase() !== "success" && <InlineNotice tone="warning" className="mt-5">Tula marked this result as {evaluation.status}. Treat the scorecard as partial and review its limitations.</InlineNotice>}

              <NumberedSection numeral="II" title="Overall evaluation" description="Tula’s qualitative assessment of the recorded hearing, not a prediction of litigation outcome.">
                <div className="grid gap-5 md:grid-cols-[minmax(140px,0.45fr)_minmax(0,1.55fr)]">
                  <div className="border border-line bg-paper p-4">
                    <p className="text-[10px] font-semibold uppercase tracking-[0.13em] text-muted">Overall score</p>
                    <p className="mt-2 font-serif text-[2.5rem] leading-none text-ink">{evaluation.overall ?? "Not provided"}{evaluation.overall !== null && evaluation.overall !== undefined && evaluation.overallMax !== undefined ? <span className="text-[1.1rem] text-muted"> / {evaluation.overallMax}</span> : null}</p>
                    {evaluation.overall !== null && evaluation.overall !== undefined && evaluation.overallMax === undefined && <p className="mt-2 text-[11px] text-muted">Scale not provided by evaluator.</p>}
                  </div>
                  <div className="min-w-0">
                    <p className="text-[10px] font-semibold uppercase tracking-[0.13em] text-muted">Rationale</p>
                    <p className="mt-2 whitespace-pre-line font-serif text-[16px] leading-relaxed text-ink/90">{evaluation.summary || "No overall rationale was returned."}</p>
                  </div>
                </div>
                {evaluation.simulationDisclaimer && <p className="mt-4 text-[12px] text-muted">{evaluation.simulationDisclaimer}</p>}
                <InlineNotice tone="ai" className="mt-4">Hearing Assessment Rubric (Tula) based on statutory precision and judicial advocacy standards. It does not replace official judicial rulings.</InlineNotice>
              </NumberedSection>

              {criteria.length > 0 && <NumberedSection numeral="III" title="Evaluation dimensions" description="Each dimension is shown on the scale returned for that dimension.">
                <ul className="grid gap-3 md:grid-cols-2">{criteria.map((criterion) => <li key={criterion.key} className="min-w-0 border border-line bg-paper p-4">
                  <div className="flex flex-wrap items-baseline justify-between gap-2"><h3 className="font-serif text-[17px] text-ink">{criterion.label}</h3><span className="text-[12px] font-semibold text-muted">{criterion.assessable === false ? "Not assessable" : criterion.score === null ? "Score not provided" : criterion.max !== undefined ? `${criterion.score} / ${criterion.max}` : criterion.score}</span></div>
                  {criterion.feedback && <p className="mt-2 text-[13px] leading-relaxed text-ink/85">{criterion.feedback}</p>}
                  {criterion.deficiencies && criterion.deficiencies.length > 0 && <ul className="mt-2 list-disc space-y-1 pl-4 text-[12px] text-warning">{criterion.deficiencies.map((item, index) => <li key={index}>{item}</li>)}</ul>}
                </li>)}</ul>
              </NumberedSection>}

              <ArgumentAnalysis rounds={session.rounds} />
              <EvidenceReferences rounds={session.rounds} />
              <EvaluationFindings evaluation={evaluation} />

              <NumberedSection numeral="IX" title="Explainability and limitations" description="Reasoning and caveats returned with the persisted evaluation.">
                <FindingList title="Reported limitations" items={evaluation.limitations ?? undefined} empty="No limitations were returned. The absence of a limitation entry does not establish completeness." />
                <div className="mt-4 grid gap-4 md:grid-cols-2">
                  <FindingList title="Evaluator language" items={evaluation.language ? [((({ en: "English", hi: "Hindi", mixed: "Hindi and English" } as Record<string, string>)[evaluation.language.toLowerCase()]) ?? evaluation.language)] : undefined} empty="Not available." />
                  <FindingList title="Evaluator errors or warnings" items={[...(evaluation.errors ?? []), ...(evaluation.warnings ?? [])]} empty="None were returned with the persisted result." />
                </div>
                <InlineNotice tone="warning" className="mt-4">This workflow evaluated case metadata and the stored transcript. It did not retrieve source-document passages or independently verify legal authorities. Source citations and excerpts supplied by agents may be incomplete or model-generated.</InlineNotice>
              </NumberedSection>
            </>}

            {evaluation && !findingsExist && <EmptyState className="my-5" title="No detailed findings were returned" description="Tula’s result is persisted, but it contains no score, criteria, or finding lists to display." />}

            <details className="mt-5 border-t border-line py-6">
              <summary className="cursor-pointer font-serif text-[1.25rem] font-medium text-ink">Full hearing transcript</summary>
              {session.rounds.length === 0 ? <p className="mt-3 text-[13px] text-muted">No transcript entries were recorded.</p> : <ol className="mt-5 space-y-4">{session.rounds.map((round, index) => <li key={round.id ?? index} className="grid min-w-0 gap-2 border-b border-line-soft pb-4 sm:grid-cols-[180px_minmax(0,1fr)]">
                <div><p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-brass">{SPEAKER_LABEL[round.speaker] ?? titleCase(round.speaker)}</p><p className="text-[11px] text-muted">{round.stage ? titleCase(round.stage) : ""}{round.createdAt ? ` · ${formatDate(round.createdAt, { time: true })}` : ""}</p></div>
                <p className="min-w-0 whitespace-pre-line font-serif text-[15px] leading-relaxed text-ink/90">{round.content}</p>
              </li>)}</ol>}
            </details>
            <InlineNotice className="mt-2">Advocacy training assessment only. Grounded in statutory provisions and submitted arguments.</InlineNotice>
          </>;
        }}
      </ResourceBoundary>
    </div>
  </div>;
}
