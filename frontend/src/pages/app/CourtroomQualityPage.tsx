import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ShieldCheck } from "lucide-react";
import { courtroomApi } from "@/api/courtroom";
import type { CourtroomQA, CourtroomQACheck, CourtroomQAResult } from "@/api/types";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { ButtonLink } from "@/components/ui/Button";
import { InlineNotice, ResourceBoundary } from "@/components/ui/States";
import { NumberedSection } from "@/components/layout/PageHeader";
import { Pill } from "@/components/legal/Badges";
import { useResource } from "@/hooks/useResource";
import { formatDate, titleCase } from "@/utils/format";

const STATUS: Record<CourtroomQAResult, { tone: "success" | "warning" | "danger" | "neutral"; label: string }> = {
  passed: { tone: "success", label: "Passed" },
  warning: { tone: "warning", label: "Warning" },
  failed: { tone: "danger", label: "Failed" },
  not_checked: { tone: "neutral", label: "Not checked" },
  unable_to_determine: { tone: "neutral", label: "Unable to determine" },
};

function object(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {};
}

function text(value: unknown, fallback = "Not recorded"): string {
  return typeof value === "string" && value.trim() ? value : typeof value === "number" ? String(value) : fallback;
}

function CheckRow({ check }: { check: CourtroomQACheck }) {
  const status = STATUS[check.result] ?? STATUS.unable_to_determine;
  return <li className="border-b border-line-soft py-4 last:border-0">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0"><h3 className="font-serif text-[17px] text-ink">{check.name}</h3>
        <p className="mt-1 text-[13px] leading-relaxed text-muted">{check.explanation}</p>
        {check.relatedReference && <p className="mt-1 break-all font-mono text-[10px] text-muted">{check.relatedReference}</p>}
        {check.correctiveAction && <p className="mt-2 text-[12px] leading-relaxed text-warning">Next step: {check.correctiveAction}</p>}
        {check.checkedAt && <p className="mt-1 text-[10px] text-muted">Checked {formatDate(check.checkedAt, { time: true })}</p>}
      </div>
      <Pill tone={status.tone} dot>{status.label}</Pill>
    </div>
  </li>;
}

function Provenance({ data }: { data: Record<string, unknown> }) {
  const agentOutputs = object(data.agentOutputs);
  const tula = object(agentOutputs.tula);
  const agentRows = ["nyaya", "vakil"].map((key) => {
    const outputs = Array.isArray(agentOutputs[key]) ? agentOutputs[key].map(object) : [];
    return { key, value: outputs.length ? outputs.map((item) => `turn ${text(item.turnId, "ID unavailable")} · ${text(item.status, "status unavailable")}${item.recordedAt ? ` · ${formatDate(String(item.recordedAt), { time: true })}` : ""}`).join("; ") : "No output recorded" };
  });
  agentRows.push({ key: "tula", value: Object.keys(tula).length ? `Evaluation status: ${text(tula.evaluationStatus)} · processing status: ${text(tula.processingStatus)}` : "No evaluation recorded" });
  const scalarKeys: Array<[string, string]> = [
    ["caseId", "Case identifier"], ["sessionId", "Session identifier"], ["evaluationId", "Evaluation identifier"],
    ["evaluationRecordedAt", "Evaluation recorded at"], ["evaluationTimestampSource", "Evaluation timestamp source"], ["evaluationSource", "Evaluation source"], ["modelIdentifier", "Model identifier"],
    ["modelVersion", "Model version"], ["promptConfigurationVersion", "Prompt/configuration version"], ["reportId", "Report identifier"],
  ];
  const turnIds = Array.isArray(data.hearingTurnIds) ? data.hearingTurnIds.map((item) => text(item)).join(", ") : "Not recorded";
  const docs = Array.isArray(data.sourceDocumentIds) ? data.sourceDocumentIds.map((item) => text(item)).join(", ") : "Not recorded";
  const limitations = Array.isArray(data.limitations) ? data.limitations.map((item) => text(item)).join("; ") : "Not recorded";
  return <>
    <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">{scalarKeys.map(([key, label]) => <div key={key} className="min-w-0">
      <dt className="text-[10px] font-semibold uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-1 break-all text-[12px] text-ink">{text(data[key])}</dd>
    </div>)}</dl>
    <div className="mt-5 grid gap-4 md:grid-cols-2">
      <div><h3 className="text-[10px] font-semibold uppercase tracking-wide text-muted">Persisted agent outputs</h3><ul className="mt-2 space-y-2">{agentRows.map((item) => <li key={item.key} className="text-[12px] text-ink"><span className="font-semibold">{titleCase(item.key)}:</span> {item.value}</li>)}</ul></div>
      <div className="space-y-3 text-[12px] text-ink"><p><span className="font-semibold">Hearing turn references:</span> {turnIds}</p><p><span className="font-semibold">Referenced document IDs:</span> {docs}</p><p><span className="font-semibold">Recorded limitations:</span> {limitations}</p></div>
    </div>
  </>;
}

function EvidenceList({ qa }: { qa: CourtroomQA }) {
  if (!qa.evidenceReferences.length) return <p className="text-[13px] text-muted">No evidence or citation references were persisted. Evidence integrity checks were not run.</p>;
  return <ol className="space-y-3">{qa.evidenceReferences.map((item, index) => {
    const documentCheck = object(item.documentCheck);
    const locatorCheck = object(item.locatorCheck);
    const tone = text(documentCheck.result) === "passed" ? "success" : text(documentCheck.result) === "failed" ? "danger" : "warning";
    return <li key={text(item.referenceId, String(index))} className="border border-line bg-paper p-4">
      <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="font-serif text-[16px] text-ink">{text(item.citation, `Reference ${index + 1}`)}</h3><Pill tone={tone} dot>{text(documentCheck.result, "Not checked")}</Pill></div>
      <dl className="mt-3 grid gap-3 text-[11px] sm:grid-cols-2">
        <div><dt className="text-muted">Document/source</dt><dd className="mt-1 break-all text-ink">{text(item.documentId, text(item.sourceId))}</dd></div>
        <div><dt className="text-muted">Locator</dt><dd className="mt-1 text-ink">{text(item.chunkId, item.page ? `Page ${String(item.page)}` : text(item.paragraphId))}</dd></div>
        <div><dt className="text-muted">Paragraph check</dt><dd className="mt-1 text-ink">{text(object(item.paragraphCheck).result)}</dd></div>
        <div><dt className="text-muted">Source record</dt><dd className="mt-1 text-ink">{text(item.sourceRecordMatch)}</dd></div>
        <div><dt className="text-muted">Agent-reported verification</dt><dd className="mt-1 text-ink">{text(item.agentReportedVerificationStatus)}</dd></div>
        <div><dt className="text-muted">Independent verification</dt><dd className="mt-1 text-warning">{text(item.independentVerification, "Not recorded")}</dd></div>
        <div><dt className="text-muted">Citation retrieval</dt><dd className="mt-1 text-ink">{text(item.retrievalStatus)}</dd></div>
        <div><dt className="text-muted">Stored source import</dt><dd className="mt-1 text-ink">{text(item.sourceImportState)}</dd></div>
        <div><dt className="text-muted">Excerpt match in source</dt><dd className="mt-1 text-ink">{text(item.documentExcerptMatch)}</dd></div>
      </dl>
      <p className="mt-3 text-[11px] leading-relaxed text-muted">{text(documentCheck.explanation)} {text(locatorCheck.explanation)}</p>
      {typeof item.excerpt === "string" && item.excerpt && <blockquote className="mt-3 border-l-2 border-brass pl-3 font-serif text-[13px] leading-relaxed text-ink/85">{item.excerpt}</blockquote>}
      <p className="mt-2 text-[10px] leading-relaxed text-muted">{text(item.verificationNote)}</p>
    </li>;
  })}</ol>;
}

function AuditTrail({ qa }: { qa: CourtroomQA }) {
  if (!qa.auditEvents.length) return <p className="text-[13px] text-muted">No audit event is available for this session.</p>;
  return <ol className="divide-y divide-line-soft">{qa.auditEvents.map((event) => <li key={event.id} className="py-3 first:pt-0">
    <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-[12px] font-semibold text-ink">{titleCase(event.action.replace(/_/g, " "))}</p><time className="text-[10px] text-muted" dateTime={event.createdAt}>{formatDate(event.createdAt, { time: true })}</time></div>
    <p className="mt-1 break-all text-[10px] text-muted">Actor {text(event.actorId)} · {text(event.status, "Status unavailable")} · {Number(event.detail.checksTotal ?? 0)} checks</p>
  </li>)}</ol>;
}

export default function CourtroomQualityPage() {
  const detail = useCase();
  const { sessionId = "" } = useParams();
  const hearingRoute = `/cases/${encodeURIComponent(detail.id)}/courtroom?sessionId=${encodeURIComponent(sessionId)}`;
  const scorecardRoute = `/cases/${encodeURIComponent(detail.id)}/courtroom/${encodeURIComponent(sessionId)}`;
  const reportRoute = `${scorecardRoute}/report`;
  const resource = useResource((signal) => courtroomApi.getSessionQuality(detail.id, sessionId, signal), [detail.id, sessionId], { subject: "courtroom quality checks", revalidateOnFocus: false });

  return <div>
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-5">
      <Link to={scorecardRoute} className="inline-flex min-h-10 items-center gap-1.5 text-[12.5px] font-semibold text-muted hover:text-ink"><ArrowLeft className="h-3.5 w-3.5" aria-hidden />Return to scorecard</Link>
      <div className="flex flex-wrap gap-2"><ButtonLink to={hearingRoute} size="sm" variant="secondary">Hearing</ButtonLink><ButtonLink to={scorecardRoute} size="sm" variant="secondary">Scorecard</ButtonLink><ButtonLink to={reportRoute} size="sm" variant="secondary">Report</ButtonLink></div>
    </div>
    <header className="py-6"><p className="eyebrow">Courtroom quality assurance</p><h1 className="display mt-2 text-[1.8rem]">Evaluation traceability</h1><p className="mt-2 max-w-2xl text-[13.5px] leading-relaxed text-muted">Checks run against stored session, evaluation, evidence, source-import, and audit records. No agents are rerun.</p></header>
    <ResourceBoundary resource={resource} loadingLabel="Checking stored courtroom records">
      {(qa) => <>
        <div className="grid gap-3 border-y border-line py-4 sm:grid-cols-3">
          <p className="text-[12px] text-ink"><span className="font-semibold">Session:</span> {qa.sessionId}</p>
          <p className="text-[12px] text-ink"><span className="font-semibold">Session status:</span> {titleCase(qa.sessionStatus ?? "unknown")}</p>
          <p className="text-[12px] text-ink"><span className="font-semibold">Evaluation status:</span> {text(qa.evaluationStatus)}</p>
        </div>
        <InlineNotice tone="warning" className="mt-5"><span className="inline-flex items-start gap-2"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />{qa.disclaimer}</span></InlineNotice>
        <NumberedSection numeral="I" title="Quality checks" description="Each status reflects only the records available to this session.">
          <ul>{qa.checks.map((check) => <CheckRow key={check.key} check={check} />)}</ul>
        </NumberedSection>
        <NumberedSection numeral="II" title="Evaluation provenance" description="Fields absent from the persisted schema are shown as not recorded.">
          <Provenance data={qa.provenance} />
        </NumberedSection>
        <NumberedSection numeral="III" title="Evidence and citation traceability" description="A citation string, source retrieval, source-record match, and independent verification are separate states.">
          <EvidenceList qa={qa} />
        </NumberedSection>
        <NumberedSection numeral="IV" title="Audit trail" description="Read-only event history for this authorized courtroom session.">
          <AuditTrail qa={qa} />
        </NumberedSection>
      </>}
    </ResourceBoundary>
  </div>;
}
