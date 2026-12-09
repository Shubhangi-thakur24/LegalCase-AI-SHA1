import { useEffect, useState } from "react";
import { legalSourcesApi, type LegalSource, type LegalSourceImport, type LegalSourceResult } from "@/api/legalSources";
import { describeError, type UserFacingError } from "@/api/client";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { LegalDocumentReaderDrawer, type ReadableLegalAuthority } from "@/components/research/LegalDocumentReaderDrawer";
import { cn } from "@/utils/cn";
import { WorkingIndicator } from "@/components/ui/States";
import { ReasoningStepsAccordion, useReasoningSteps } from "@/components/chat/ReasoningStepsAccordion";
import { SafeMarkdown } from "@/components/chat/safeMarkdown";

function healthTone(status: string): string {
  switch (status) {
    case "HEALTHY":
      return "text-emerald-700";
    case "DEGRADED":
      return "text-amber-700";
    case "UNAVAILABLE":
    case "NOT_CONFIGURED":
      return "text-red-700";
    case "DISABLED":
      return "text-gray-500";
    default:
      return "text-gray-600";
  }
}

function importStateTone(state: string): string {
  if (state === "ADDED_TO_KNOWLEDGE_GRAPH" || state === "INDEXED_IN_VECTOR_SEARCH") return "text-emerald-700";
  if (state === "IMPORT_FAILED" || state === "IMPORT_RESTRICTED") return "text-red-700";
  return "text-amber-700";
}

export default function LegalContentExplorerPage() {
  const { activeCaseId, cases, setActiveMatter } = useActiveMatter();
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<UserFacingError | null>(null);
  const [results, setResults] = useState<LegalSourceResult[]>([]);
  const [pageSize] = useState(10);

  const [sources, setSources] = useState<LegalSource[]>([]);
  const [sourcesLoading, setSourcesLoading] = useState(true);
  const [sourcesError, setSourcesError] = useState<UserFacingError | null>(null);
  const [selectedSources, setSelectedSources] = useState<string[]>([]);

  const [selectedCaseId, setSelectedCaseId] = useState(activeCaseId || "");
  const [imports, setImports] = useState<LegalSourceImport[]>([]);
  const [importsLoading, setImportsLoading] = useState(false);
  const [importingKey, setImportingKey] = useState<string | null>(null);
  const [importError, setImportError] = useState<UserFacingError | null>(null);
  const [activeReaderDoc, setActiveReaderDoc] = useState<ReadableLegalAuthority | null>(null);
  const [agentLoading, setAgentLoading] = useState(false);
  const [agentAnswer, setAgentAnswer] = useState("");
  const [agentSources, setAgentSources] = useState<Array<{ doc_id: string; code: string; title: string }>>([]);
  const [agentError, setAgentError] = useState("");
  const { steps, handleEvent, reset: resetSteps } = useReasoningSteps();

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setSourcesLoading(true);
      setSourcesError(null);
      try {
        const data = await legalSourcesApi.list();
        if (cancelled) return;
        setSources(data.sources || []);
        setSelectedSources(data.enabledSourceIds || []);
      } catch (e) {
        if (!cancelled) setSourcesError(describeError(e, "legal sources"));
      } finally {
        if (!cancelled) setSourcesLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => setSelectedCaseId(activeCaseId || ""), [activeCaseId]);

  useEffect(() => {
    if (!selectedCaseId) { setImports([]); return; }
    let cancelled = false;
    (async () => {
      setImportsLoading(true);
      try {
        const data = await legalSourcesApi.listImports(selectedCaseId);
        if (!cancelled) setImports(data.imports || []);
      } catch {
        // non-fatal
      } finally {
        if (!cancelled) setImportsLoading(false);
      }
    })();
    return () => { cancelled = true; };
  }, [selectedCaseId]);

  async function doSearch(p = 1) {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const data = await legalSourcesApi.search(query, selectedSources, p, pageSize);
      setResults(Array.isArray(data.results) ? data.results : []);
      setPage(p);
    } catch (e) {
      setError(describeError(e, "legal sources"));
    } finally {
      setLoading(false);
    }
  }

  async function researchWithAgent() {
    if (!query.trim() || agentLoading) return;
    resetSteps();
    setAgentAnswer("");
    setAgentSources([]);
    setAgentError("");
    setAgentLoading(true);
    try {
      await legalSourcesApi.streamAgentResearch(query.trim(), {
        onStep: (step) => handleEvent({
          type: step.status === "running" ? "step_start" : step.status === "done" ? "step_complete" : "step_error",
          stepId: step.id,
          label: step.label,
          timestamp: Date.now(),
          ...(step.elapsed_ms ? { details: `${(step.elapsed_ms / 1000).toFixed(1)}s` } : {}),
        }),
        onDelta: (text) => setAgentAnswer((answer) => answer + text),
        onSource: (source) => setAgentSources((items) => items.some((item) => item.doc_id === source.doc_id) ? items : [...items, source]),
        onError: setAgentError,
      });
    } catch (e) {
      setAgentError(e instanceof Error ? e.message : "Legal research could not be completed.");
    } finally {
      setAgentLoading(false);
    }
  }

  async function doImport(result: LegalSourceResult) {
    if (!selectedCaseId) {
      setImportError({ kind: "validation", title: "Case required", detail: "Select a case before importing.", retryable: false, fieldErrors: {} });
      return;
    }
    const key = `${result.sourceId}:${result.sourceDocumentId}`;
    setImportingKey(key);
    setImportError(null);
    try {
      const imp = await legalSourcesApi.importDocument(
        selectedCaseId,
        result.sourceId,
        result.sourceDocumentId,
        result.title,
        result.sourceType
      );
      setImports((prev) => [imp, ...prev.filter((i) => i.importId !== imp.importId)]);
    } catch (e) {
      setImportError(describeError(e, "import"));
    } finally {
      setImportingKey(null);
    }
  }

  function toggleSource(id: string) {
    setSelectedSources((prev) =>
      prev.includes(id) ? prev.filter((s) => s !== id) : [...prev, id]
    );
  }

  const healthBySource = new Map(sources.map((s) => [s.sourceId, s]));

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Legal research"
        title="Discover and import legal material."
        description="Search registered sources, inspect availability, and import authorized documents into a case."
      />

      {/* Source selection */}
      <section className="mt-6 paper-sheet p-4 sm:p-5">
        <p className="text-[10px] font-semibold tracking-[0.16em] text-muted">SOURCES</p>
        {sourcesLoading && <div className="mt-3"><WorkingIndicator label="Loading sources" /></div>}
        {sourcesError && <p className="mt-3 text-sm text-red-700">{sourcesError.detail}</p>}
        {!sourcesLoading && !sourcesError && (
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {sources.map((s) => (
              <label
                key={s.sourceId}
                className={cn(
                  "flex items-start gap-3 border border-line bg-paper p-3 cursor-pointer",
                  selectedSources.includes(s.sourceId) ? "border-navy" : ""
                )}
              >
                <input
                  type="checkbox"
                  checked={selectedSources.includes(s.sourceId)}
                  onChange={() => toggleSource(s.sourceId)}
                  disabled={!s.enabled}
                  className="mt-1"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-[13px]">{s.displayName}</span>
                    <span className={cn("text-[11px] font-semibold", healthTone(s.health?.status ?? "UNKNOWN"))}>
                      {s.health?.status ?? "UNKNOWN"}
                    </span>
                    {!s.enabled && <span className="text-[11px] text-gray-500">(disabled)</span>}
                  </div>
                  <p className="text-[11.5px] text-muted mt-0.5">
                    {s.permitsImport ? "Import allowed" : "Link only"} · {s.contentAccess.replace(/_/g, " ").toLowerCase()}
                  </p>
                  {s.health?.error && (
                    <p className="text-[11px] text-red-700 mt-1">{s.health.error}</p>
                  )}
                  {s.health?.detail && !s.health?.error && (
                    <p className="text-[11px] text-muted mt-1">{s.health.detail}</p>
                  )}
                </div>
              </label>
            ))}
          </div>
        )}
      </section>

      {/* Search */}
      <form
        role="search"
        onSubmit={(e) => { e.preventDefault(); doSearch(1); }}
        className="paper-sheet mt-6 p-4 sm:p-5"
      >
        <p className="text-[10px] font-semibold tracking-[0.16em] text-muted">SEARCH</p>
        <div className="mt-3 flex items-center gap-3 border border-line bg-paper px-4 py-1 transition-colors focus-within:border-navy">
          <input
            type="search"
            aria-label="Search legal sources"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search case names, topics, provisions..."
            className="h-12 w-full bg-transparent font-serif text-[17px] text-ink outline-none placeholder:italic placeholder:text-muted/70"
          />
        </div>
        <div className="mt-3 flex items-center gap-3 flex-wrap">
          <span className="text-[11.5px] text-muted">
            {selectedSources.length} source{selectedSources.length === 1 ? "" : "s"} selected
          </span>
          <div className="sm:ml-auto">
            <Button type="button" size="sm" variant="secondary" disabled={!query.trim() || agentLoading} loading={agentLoading} onClick={researchWithAgent}>
              {agentLoading ? "Researching…" : "Research with AI"}
            </Button>
            <Button type="submit" size="sm" disabled={!query.trim() || loading} loading={loading} className="ml-2">
              {loading ? "Searching…" : "Search sources"}
            </Button>
          </div>
        </div>
      </form>

      {(steps.length > 0 || agentAnswer || agentError) && (
        <section className="mt-4 space-y-3" aria-label="AI legal research">
          <ReasoningStepsAccordion steps={steps} isStreaming={agentLoading} />
          {agentError && <p role="alert" className="rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700">{agentError}</p>}
          {agentAnswer && <div className="paper-sheet p-4 text-sm leading-relaxed"><SafeMarkdown markdown={agentAnswer} citations={agentSources.map((source) => ({ id: source.doc_id, label: source.code, documentName: source.title }))} /></div>}
          {agentSources.length > 0 && (
            <div className="text-xs text-muted" aria-label="Research sources">
              Sources: {agentSources.map((source) => source.code || source.title).join(" · ")}
            </div>
          )}
        </section>
      )}

      {error && (
        <div className="mt-4 p-3 border border-red-300 rounded text-red-700 text-sm">
          {error.detail}
          <button className="ml-3 underline" onClick={() => doSearch(page)}>Retry</button>
        </div>
      )}

      {loading && <div className="mt-4"><WorkingIndicator label="Loading results" /></div>}
      {!loading && results.length === 0 && query && !error && (
        <p className="mt-4 text-sm text-muted">No results.</p>
      )}

      <ul className="mt-6 space-y-3">
        {results.map((r, i) => {
          const key = `${r.sourceId}:${r.sourceDocumentId}`;
          const isImporting = importingKey === key;
          const source = healthBySource.get(r.sourceId);
          return (
            <li key={i} className="border rounded p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <h3 className="font-semibold text-[14px]">{r.title || "Untitled"}</h3>
                  <p className="text-sm text-gray-600 mt-0.5">
                    {r.sourceId} · {r.courtOrAuthority || "—"} · {r.sourceType}
                  </p>
                  <p className="text-xs mt-1 text-muted">
                    Access: {r.contentAccess.replace(/_/g, " ").toLowerCase()}
                    {r.legalStatus ? ` · Status: ${r.legalStatus}` : ""}
                  </p>
                  {r.excerpt && <p className="text-sm mt-2">{r.excerpt}</p>}
                  {r.warnings?.length ? (
                    <ul className="mt-2 text-xs text-amber-700 list-disc pl-4">
                      {r.warnings.map((w, wi) => <li key={wi}>{w}</li>)}
                    </ul>
                  ) : null}
                  <div className="mt-2 flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      onClick={() => setActiveReaderDoc({
                        id: r.sourceDocumentId,
                        title: r.title || "Official Legal Document",
                        sourceId: r.sourceId,
                        sourceDocumentId: r.sourceDocumentId,
                        excerpt: r.excerpt,
                        official_reference_url: r.sourceUrl || undefined,
                        court: r.courtOrAuthority || r.sourceId,
                        authority_type: r.sourceType?.toLowerCase().includes("statute") ? "statute" : "supreme_court",
                      })}
                      className="text-xs font-semibold text-indigo-700 hover:underline"
                    >
                      Read In-App
                    </button>
                    {r.sourceUrl && (
                      <a
                        href={r.sourceUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-slate-500 hover:underline"
                      >
                        Official Reference ↗
                      </a>
                    )}
                  </div>
                </div>
                {r.permitsImport && source?.permitsImport && (
                  <Button
                    size="sm"
                    disabled={!selectedCaseId || isImporting}
                    loading={isImporting}
                    onClick={() => doImport(r)}
                  >
                    {isImporting ? "Importing…" : "Import into case"}
                  </Button>
                )}
              </div>
            </li>
          );
        })}
      </ul>

      {results.length > 0 && (
        <div className="flex gap-2 mt-6">
          <button onClick={() => doSearch(page - 1)} disabled={page <= 1} className="px-3 py-1 border rounded">Prev</button>
          <span className="px-2 py-1">Page {page}</span>
          <button onClick={() => doSearch(page + 1)} className="px-3 py-1 border rounded">Next</button>
        </div>
      )}

      {/* Case selector + ingestion history */}
      <section className="mt-8 paper-sheet p-4 sm:p-5">
        <p className="text-[10px] font-semibold tracking-[0.16em] text-muted">INGESTION</p>
        <div className="mt-3 flex items-center gap-3 flex-wrap">
          <label className="text-sm text-muted">Case:</label>
          <select
            value={selectedCaseId}
            onChange={(e) => {
              setSelectedCaseId(e.target.value);
              setActiveMatter(e.target.value || null);
            }}
            className="border border-line bg-paper px-3 py-1.5 text-sm"
          >
            <option value="">— select a case —</option>
            {cases.map((c) => (
              <option key={c.id} value={c.id}>{c.title}</option>
            ))}
          </select>
          {!selectedCaseId && (
            <span className="text-[11.5px] text-muted">Select a case to enable import and view history.</span>
          )}
        </div>

        {importError && (
          <div className="mt-3 p-3 border border-red-300 rounded text-red-700 text-sm">
            {importError.detail}
          </div>
        )}

        {importsLoading && <div className="mt-3"><WorkingIndicator label="Loading imports" /></div>}
        {!importsLoading && selectedCaseId && imports.length === 0 && (
          <p className="mt-3 text-sm text-muted">No imports yet for this case.</p>
        )}
        {!importsLoading && imports.length > 0 && (
          <ul className="mt-3 space-y-3">
            {imports.map((imp) => (
              <li key={imp.importId} className="border rounded p-3">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-semibold text-[13px]">{imp.sourceDocumentTitle || imp.sourceDocumentId}</span>
                  <span className={cn("text-[11px] font-semibold", importStateTone(imp.state))}>
                    {imp.state.replace(/_/g, " ")}
                  </span>
                  <span className="text-[11px] text-muted">{imp.sourceId}</span>
                </div>
                {imp.error && <p className="text-xs text-red-700 mt-1">{imp.error}</p>}
                {imp.warnings?.length ? (
                  <ul className="mt-1 text-xs text-amber-700 list-disc pl-4">
                    {imp.warnings.map((w, wi) => <li key={wi}>{w}</li>)}
                  </ul>
                ) : null}
                {imp.steps?.length ? (
                  <details className="mt-2">
                    <summary className="text-[11px] text-muted cursor-pointer">Steps</summary>
                    <ul className="mt-1 space-y-0.5 text-[11px] text-muted">
                      {imp.steps.map((st, si) => (
                        <li key={si} className={cn(st.reached ? "text-ink" : "text-muted")}>
                          {st.reached ? "✓" : "·"} {st.state.replace(/_/g, " ")}
                          {st.note ? ` — ${st.note}` : ""}
                        </li>
                      ))}
                    </ul>
                  </details>
                ) : null}
                {imp.documentId && (
                  <p className="text-[11px] text-muted mt-1">Document: {imp.documentId}</p>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <LegalDocumentReaderDrawer
        caseId={selectedCaseId || undefined}
        authority={activeReaderDoc}
        onClose={() => setActiveReaderDoc(null)}
      />
    </ContentContainer>
  );
}
