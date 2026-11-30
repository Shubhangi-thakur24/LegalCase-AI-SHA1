import { useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Download, Printer } from "lucide-react";
import { courtroomApi } from "@/api/courtroom";
import type { CourtroomReport } from "@/api/types";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { Button, ButtonLink } from "@/components/ui/Button";
import { EmptyState, InlineNotice, ResourceBoundary } from "@/components/ui/States";
import { Pill } from "@/components/legal/Badges";
import { useResource } from "@/hooks/useResource";
import { formatDate, titleCase } from "@/utils/format";

type JsonRecord = Record<string, unknown>;

function record(value: unknown): JsonRecord {
  return value && typeof value === "object" && !Array.isArray(value) ? value as JsonRecord : {};
}

function label(key: string) {
  return titleCase(key.replace(/([A-Z])/g, " $1").replace(/_/g, " "));
}

function valueText(value: unknown, fallback = "Not available"): string {
  if (typeof value === "string" && value.trim()) return value;
  if (typeof value === "number" || typeof value === "boolean") return String(value);
  return fallback;
}

function StructuredValue({ value, depth = 0 }: { value: unknown; depth?: number }): ReactNode {
  if (value === null || value === undefined || value === "") return <span className="text-muted">Not provided</span>;
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") {
    return <span className="whitespace-pre-wrap break-words">{String(value)}</span>;
  }
  if (Array.isArray(value)) {
    return value.length ? <ul className="list-disc space-y-1 pl-5">{value.map((item, index) => <li key={index}><StructuredValue value={item} depth={depth + 1} /></li>)}</ul> : <span className="text-muted">No items recorded</span>;
  }
  const entries = Object.entries(record(value));
  if (!entries.length) return <span className="text-muted">No structured output recorded</span>;
  return <dl className={depth ? "space-y-2" : "grid gap-3 sm:grid-cols-2"}>{entries.map(([key, item]) => <div key={key} className="min-w-0">
    <dt className="text-[10px] font-semibold uppercase tracking-wide text-muted">{label(key)}</dt>
    <dd className="mt-1 text-[12.5px] leading-relaxed text-ink/85"><StructuredValue value={item} depth={depth + 1} /></dd>
  </div>)}</dl>;
}

function ReportSection({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return <section id={id} className="scroll-mt-6 border-t border-line py-6 sm:py-8">
    <h3 className="font-serif text-[1.35rem] text-ink">{title}</h3>
    <div className="mt-4">{children}</div>
  </section>;
}

function Metadata({ data, keys }: { data: JsonRecord; keys: Array<[string, string]> }) {
  return <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">{keys.map(([key, name]) => <div key={key} className="min-w-0">
    <dt className="text-[10px] font-semibold uppercase tracking-wide text-muted">{name}</dt>
    <dd className="mt-1 break-words text-[12.5px] text-ink">{valueText(data[key])}</dd>
  </div>)}</dl>;
}

function AgentPanel({ name, agent }: { name: string; agent: JsonRecord }) {
  const outputs = Array.isArray(agent.outputs) ? agent.outputs : [];
  const available = name === "Tula" ? agent.available === true : outputs.some((item) => record(item).available === true);
  return <article className="rounded-[4px] border border-line bg-paper p-4 sm:p-5">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div><h4 className="font-serif text-[18px] text-ink">{name}</h4><p className="text-[11px] text-muted">{valueText(agent.role)}</p></div>
      <Pill tone={available ? "success" : "neutral"}>{available ? "Persisted output" : "Unavailable"}</Pill>
    </div>
    {Boolean(name === "Tula" && agent.structuredData) && <div className="mt-4"><StructuredValue value={agent.structuredData} /></div>}
    {outputs.length > 0 && <div className="mt-4 space-y-3">{outputs.map((output, index) => {
      const item = record(output);
      return <section key={String(item.roundId ?? index)} className="border-t border-line-soft pt-3">
        <p className="text-[10px] font-semibold uppercase tracking-wide text-muted">Hearing turn {valueText(item.round, String(index + 1))} · {valueText(item.status, "Agent status unavailable")}</p>
        {typeof item.summary === "string" && <p className="mt-2 whitespace-pre-wrap text-[13px] leading-relaxed text-ink/90">{item.summary}</p>}
        {Boolean(item.structuredData) && <details className="mt-3"><summary className="cursor-pointer text-[11px] font-semibold text-walnut">View stored structured output</summary><div className="mt-3"><StructuredValue value={item.structuredData} /></div></details>}
      </section>;
    })}</div>}
    {!available && <p className="mt-3 text-[12px] text-muted">No output from this agent was persisted with the session.</p>}
  </article>;
}

function EvidenceRegister({ entries }: { entries: Array<JsonRecord> }) {
  if (!entries.length) return <EmptyState compact title="No evidence references were persisted" description="The report does not add substitute sources or citations." />;
  return <ol className="space-y-3">{entries.map((item, index) => {
    const references = Array.isArray(item.references) ? item.references.map(record) : [];
    return <li key={String(item.registerId ?? index)} className="rounded-[4px] border border-line bg-paper p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="font-serif text-[16px] text-ink">{valueText(item.sourceTitle, valueText(item.citation, `Reference ${index + 1}`))}</h4>
        <Pill tone="warning">Not independently verified</Pill>
      </div>
      <dl className="mt-3 grid gap-3 text-[11px] sm:grid-cols-2">
        <div><dt className="text-muted">Source ID</dt><dd className="mt-0.5 break-all font-mono text-ink">{valueText(item.sourceId)}</dd></div>
        <div><dt className="text-muted">Document ID</dt><dd className="mt-0.5 break-all font-mono text-ink">{valueText(item.documentId)}</dd></div>
        <div><dt className="text-muted">Page / paragraph</dt><dd className="mt-0.5 text-ink">{[item.page, item.paragraphId].filter((value) => value !== null && value !== undefined).join(" · ") || "Not available"}</dd></div>
        <div><dt className="text-muted">Agent-reported verification</dt><dd className="mt-0.5 text-ink">{valueText(item.agentReportedVerificationStatus)}</dd></div>
      </dl>
      {typeof item.excerpt === "string" && <details className="mt-3"><summary className="cursor-pointer text-[11px] font-semibold text-walnut">Show stored excerpt</summary><blockquote className="mt-2 border-l-2 border-brass/50 pl-3 text-[12px] leading-relaxed text-muted">{item.excerpt}</blockquote></details>}
      {references.length > 0 && <p className="mt-3 text-[10px] text-muted">Referenced by: {references.map((ref) => `${valueText(ref.speaker)}${ref.argumentTitle ? ` · ${String(ref.argumentTitle)}` : ""}`).join("; ")}</p>}
    </li>;
  })}</ol>;
}

function ReportPreview({ report, onJson, onPrint, exportError }: { report: CourtroomReport; onJson: () => void; onPrint: () => void; exportError: string | null }) {
  const caseData = record(report.case);
  const session = record(report.session);
  const agents = record(report.agents);
  const findings = record(report.findings);
  const tula = record(agents.tula);
  const turns = Array.isArray(report.hearingTurns) ? report.hearingTurns : [];
  const evidence = Array.isArray(report.evidenceRegister) ? report.evidenceRegister.map(record) : [];
  const recommendations = Array.isArray(report.recommendations) ? report.recommendations.map(record) : [];
  const limitations = Array.isArray(report.limitations) ? report.limitations.map(record) : [];
  const findingGroups = Object.entries(findings);
  const sessionId = String(session.id ?? "");
  const caseId = String(caseData.id ?? session.caseId ?? "");
  const scorecard = `/cases/${encodeURIComponent(caseId)}/courtroom/${encodeURIComponent(sessionId)}`;
  const hearing = `/cases/${encodeURIComponent(caseId)}/courtroom?sessionId=${encodeURIComponent(sessionId)}`;

  return <article className="courtroom-report-print mx-auto max-w-5xl rounded-[4px] border border-line bg-paper px-5 py-6 shadow-paper sm:px-9 sm:py-10">
    <header className="border-b-2 border-navy pb-6">
      <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-brass">{report.applicationName}</p>
      <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
        <div><h2 className="font-serif text-[1.8rem] leading-tight text-ink sm:text-[2.3rem]">{report.title}</h2><p className="mt-2 text-[12px] text-muted">Simulated courtroom evaluation report · not an official court document</p></div>
        <Pill tone={report.reportStatus === "complete" ? "success" : "warning"}>{report.reportStatus === "complete" ? "Complete record" : "Incomplete record"}</Pill>
      </div>
      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        <Metadata data={caseData} keys={[["title", "Case"], ["id", "Case identifier"], ["caseNumber", "Case number"], ["caseType", "Category"], ["courtName", "Court"]]} />
        <Metadata data={session} keys={[["id", "Session identifier"], ["status", "Session status"], ["position", "User role"], ["createdAt", "Session created"], ["completedAt", "Session completed"], ["evaluationStatus", "Evaluation status"]]} />
      </div>
      <p className="mt-4 text-[10.5px] text-muted">Report generated {formatDate(report.generatedAt, { time: true })} · Evaluation recorded {report.evaluationAt ? formatDate(report.evaluationAt, { time: true }) : "Not available"}</p>
    </header>

    {report.reportStatus === "incomplete" && <InlineNotice tone="warning" className="mt-5">This record is incomplete. The report includes only the session, transcript, and evaluation data that were actually persisted.</InlineNotice>}

    <nav aria-label="Report sections" className="report-navigation mt-5 flex flex-wrap gap-x-4 gap-y-2 border-b border-line pb-4 text-[11px]">
      {[["summary", "Summary"], ["case", "Case and session"], ["hearing", "Hearing"], ["agents", "Agent analysis"], ["evidence", "Evidence register"], ["findings", "Findings"], ["recommendations", "Recommendations"], ["limitations", "Limitations"]].map(([id, title]) => <a key={id} href={`#${id}`} className="link-brass">{title}</a>)}
    </nav>

    <ReportSection id="summary" title="Executive summary">
      {report.executiveSummary?.length ? <ul className="list-disc space-y-2 pl-5 text-[13px] leading-relaxed text-ink/90">{report.executiveSummary.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p className="text-[12px] text-muted">No summary fields were recorded.</p>}
      <p className="mt-4 text-[10.5px] text-muted">These bullets are assembled directly from stored metadata and evaluator fields; no new model summary was generated.</p>
    </ReportSection>

    <ReportSection id="case" title="Case and session information">
      <Metadata data={caseData} keys={[["title", "Case title"], ["id", "Case identifier"], ["caseNumber", "Case number"], ["caseType", "Legal category"], ["courtName", "Court"], ["recordedLanguage", "Language recorded on case"], ["parties", "Parties recorded"]]} />
      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        {[["description", "Case description"], ["facts", "Facts recorded on case"], ["legalIssues", "Legal issues recorded on case"]].map(([key, title]) => <section key={key} className="rounded-[4px] border border-line-soft p-4">
          <h4 className="text-[10px] font-semibold uppercase tracking-wide text-muted">{title}</h4>
          <p className="mt-2 whitespace-pre-wrap break-words text-[12px] leading-relaxed text-ink/85">{valueText(caseData[key])}</p>
        </section>)}
      </div>
      <div className="mt-5"><Metadata data={session} keys={[["id", "Session identifier"], ["status", "Session status"], ["position", "User role"], ["createdAt", "Created"], ["lastActivityAt", "Last activity"], ["completedAt", "Completed"], ["transcriptTurnCount", "Recorded transcript turns"], ["evaluationStatus", "Evaluation status"]]} /></div>
      <p className="mt-3 text-[10.5px] text-muted">Recorded speakers: {Array.isArray(report.hearingSummary.recordedSpeakers) && report.hearingSummary.recordedSpeakers.length ? report.hearingSummary.recordedSpeakers.map(String).map(titleCase).join(" · ") : "Not available"}. No independent hearing-language detection was recorded.</p>
    </ReportSection>

    <ReportSection id="hearing" title="Recorded hearing transcript">
      {turns.length ? <ol className="space-y-4">{turns.map((turn, index) => <li key={turn.id ?? index} className="grid gap-2 border-b border-line-soft pb-4 sm:grid-cols-[165px_minmax(0,1fr)]">
        <div><p className="text-[10px] font-bold uppercase tracking-wide text-brass">{titleCase(turn.speaker ?? "Speaker unavailable")}</p><p className="text-[10px] text-muted">{turn.stage ? titleCase(turn.stage) : "Stage unavailable"}{turn.createdAt ? ` · ${formatDate(turn.createdAt, { time: true })}` : ""}</p></div>
        <div className="min-w-0"><p className="whitespace-pre-wrap break-words font-serif text-[14px] leading-relaxed text-ink/90">{turn.content || "No turn text was recorded."}</p>
          {turn.agentResult?.structuredData && <details className="mt-3"><summary className="cursor-pointer text-[10.5px] font-semibold text-walnut">Show persisted agent output</summary><div className="mt-3 rounded bg-ivory p-3"><StructuredValue value={turn.agentResult.structuredData} /></div></details>}
        </div>
      </li>)}</ol> : <p className="text-[12px] text-muted">No hearing turns were recorded.</p>}
      <p className="mt-4 text-[10.5px] text-muted">Transcript text is reproduced from the stored session. Agent responses are simulated, model-generated analysis.</p>
    </ReportSection>

    <ReportSection id="agents" title="Persisted multi-agent analysis">
      <div className="space-y-4">
        <AgentPanel name="Nyaya" agent={record(agents.nyaya)} />
        <AgentPanel name="Vakil" agent={record(agents.vakil)} />
        <AgentPanel name="Sakshi · hypothetical witness" agent={record(agents.sakshi)} />
        <AgentPanel name="Tula" agent={tula} />
      </div>
    </ReportSection>

    <ReportSection id="evidence" title="Evidence and citation register">
      <p className="mb-3 text-[11px] leading-relaxed text-muted">These are references attached to persisted turns or Vakil output. They have not been resolved against source documents or independently verified.</p>
      <EvidenceRegister entries={evidence} />
    </ReportSection>

    <ReportSection id="findings" title="Evaluation findings">
      <div className="grid gap-4 sm:grid-cols-2">{findingGroups.map(([key, raw]) => {
        const items = Array.isArray(raw) ? raw.filter((item): item is string => typeof item === "string") : [];
        return <section key={key} className="border-l-2 border-brass/40 pl-3"><h4 className="font-serif text-[16px] text-ink">{label(key)}</h4>
          {items.length ? <ul className="mt-2 list-disc space-y-1 pl-4 text-[12px] leading-relaxed text-ink/85">{items.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p className="mt-2 text-[11px] text-muted">Not reported; absence does not establish that the issue is resolved.</p>}
        </section>;
      })}</div>
      {Boolean(tula.structuredData) && <details className="mt-4 border-t border-line pt-3"><summary className="cursor-pointer text-[11px] font-semibold text-walnut">Review complete persisted Tula evaluation</summary><div className="mt-3"><StructuredValue value={tula.structuredData} /></div></details>}
    </ReportSection>

    <ReportSection id="recommendations" title="Evaluator recommendations">
      {recommendations.length ? <ol className="list-decimal space-y-3 pl-5">{recommendations.map((item, index) => <li key={index} className="text-[12.5px] leading-relaxed text-ink/90">{valueText(item.description)}<p className="mt-1 text-[10px] text-muted">Source: persisted Tula recommended improvement · related finding or verification action not separately recorded.</p></li>)}</ol> : <p className="text-[12px] text-muted">No recommendations were recorded by Tula.</p>}
    </ReportSection>

    <ReportSection id="limitations" title="Explainability and limitations">
      <ul className="space-y-2">{limitations.map((item, index) => <li key={index} className="border-l-2 border-warning/60 pl-3"><p className="text-[10px] font-bold uppercase tracking-wide text-muted">{valueText(item.source)}</p><p className="mt-1 text-[12px] leading-relaxed text-ink/85">{valueText(item.text)}</p></li>)}</ul>
      <div className="mt-4 rounded-[4px] bg-ivory p-4"><h4 className="text-[10px] font-bold uppercase tracking-wide text-muted">Report provenance</h4><StructuredValue value={report.provenance} /></div>
    </ReportSection>

    <footer className="border-t-2 border-navy pt-5">
      <h3 className="font-serif text-[16px] text-ink">Disclaimer</h3>
      <p className="mt-2 text-[11px] leading-relaxed text-muted">{report.disclaimer}</p>
      <p className="mt-3 text-[9px] text-muted">Report data is linked to session {sessionId} and case {caseId}. Report preview generated on request; it is not separately persisted.</p>
    </footer>
    {exportError && <p role="alert" className="report-actions mt-4 text-[12px] text-danger">{exportError}</p>}
    <div className="report-actions mt-5 flex flex-wrap justify-end gap-2 border-t border-line pt-4">
      <Button variant="secondary" size="sm" leadingIcon={<Printer className="h-3.5 w-3.5" aria-hidden />} onClick={onPrint}>Print / Save as PDF</Button>
      <Button size="sm" leadingIcon={<Download className="h-3.5 w-3.5" aria-hidden />} onClick={onJson}>Download JSON</Button>
      <ButtonLink to={scorecard} size="sm" variant="secondary">Return to scorecard</ButtonLink>
      <ButtonLink to={hearing} size="sm" variant="ghost">Return to hearing</ButtonLink>
    </div>
  </article>;
}

export default function CourtroomReportPage() {
  const detail = useCase();
  const { sessionId = "" } = useParams();
  const resource = useResource((signal) => courtroomApi.getSessionReport(detail.id, sessionId, signal), [detail.id, sessionId], { subject: "this courtroom report" });
  const [exportError, setExportError] = useState<string | null>(null);

  const downloadJson = (report: CourtroomReport) => {
    setExportError(null);
    try {
      const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      const safeSessionId = String(record(report.session).id ?? "session").replace(/[^a-zA-Z0-9-]/g, "").slice(0, 64) || "session";
      anchor.download = `LegalCase AI-courtroom-report-${safeSessionId}.json`;
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setExportError("The JSON report could not be downloaded. Try again or use Print / Save as PDF.");
    }
  };

  const printReport = () => {
    setExportError(null);
    try {
      window.print();
    } catch {
      setExportError("The print dialog could not be opened. Check your browser settings and try again.");
    }
  };

  const scorecardRoute = `/cases/${encodeURIComponent(detail.id)}/courtroom/${encodeURIComponent(sessionId)}`;
  const hearingRoute = `/cases/${encodeURIComponent(detail.id)}/courtroom?sessionId=${encodeURIComponent(sessionId)}`;

  return <div>
    <div className="report-actions flex flex-wrap items-center justify-between gap-3">
      <Link to={scorecardRoute} className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-muted hover:text-ink"><ArrowLeft className="h-3.5 w-3.5" aria-hidden />Back to scorecard</Link>
      <ButtonLink to={hearingRoute} size="sm" variant="secondary">Open associated hearing</ButtonLink>
    </div>
    <div className="mt-5">
      <ResourceBoundary resource={resource} loadingLabel="Preparing the persisted hearing report">
        {(report) => <ReportPreview report={report} onJson={() => downloadJson(report)} onPrint={printReport} exportError={exportError} />}
      </ResourceBoundary>
    </div>
  </div>;
}

