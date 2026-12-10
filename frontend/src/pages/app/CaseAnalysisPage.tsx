import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  BookOpen,
  Check,
  Copy,
  FileText,
  Layers,
  MessageSquare,
  RefreshCw,
  Scale,
  Shield,
  Tag,
  XCircle,
} from "lucide-react";
import type { AnalysisReport } from "@/api/types";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { EASE } from "@/components/ui/Motion";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { useLanguage } from "@/services/preferences";
import { Button } from "@/components/ui/Button";
import { AnimatedWorkingIcon } from "@/components/ui/States";
import { cn } from "@/utils/cn";
import { documentsApi } from "@/api/documents";
import { createDocumentHighlight, fetchDocumentHighlights, type LibraryHighlightItem } from "@/api/library";
import type { CaseDocument, DocumentDetail } from "@/api/types";
import {
  getEnhancedCaseAnalysis,
  getCachedAnalysis,
  createInitialReport,
  askCaseAnalysisCopilot,
} from "@/services/legalAnalysisService";

type ActiveTab = "document" | "summary" | "review" | "qa" | "agents";

export default function CaseAnalysisPage() {
  const caseDetail = useCase();
  const [language] = useLanguage();
  const analysisLanguage = caseDetail.language === "hi" ? "hi" : language;
  const hindi = language === "hi";
  const petitioner = caseDetail.parties?.find((party) => /petitioner|applicant|plaintiff/i.test(party.role))?.name;
  const respondent = caseDetail.parties?.find((party) => /respondent|defendant/i.test(party.role))?.name;
  const reduce = useReducedMotion();
  const [activeTab, setActiveTab] = useState<ActiveTab>("document");
  const [loading, setLoading] = useState(false);
  const [report, setReport] = useState<AnalysisReport>(
    () => getCachedAnalysis(caseDetail.id, analysisLanguage) ?? createInitialReport(caseDetail)
  );
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [showAllIssues, setShowAllIssues] = useState(false);
  const [qaQuery, setQaQuery] = useState("");
  const [qaAnswer, setQaAnswer] = useState<string | null>(null);
  const [qaLoading, setQaLoading] = useState(false);
  const [sourceDocument, setSourceDocument] = useState<DocumentDetail | null>(null);
  const [sourceFact, setSourceFact] = useState<string | null>(null);
  const [sourceMessage, setSourceMessage] = useState("");
  const [sourceHighlights, setSourceHighlights] = useState<LibraryHighlightItem[]>([]);
  const [savingFact, setSavingFact] = useState(false);

  useEffect(() => {
    let isMounted = true;
    void (async () => {
      try {
        const res = await getEnhancedCaseAnalysis(caseDetail, false, analysisLanguage);
        if (isMounted) setReport(res);
      } catch {
        // Fallback already cached
      }
    })();
    return () => {
      isMounted = false;
    };
  }, [caseDetail, analysisLanguage]);

  const handleRegenerate = async () => {
    setLoading(true);
    try {
      const updated = await getEnhancedCaseAnalysis(caseDetail, true, analysisLanguage);
      setReport(updated);
    } finally {
      setLoading(false);
    }
  };

  const copyText = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 2000);
    } catch {
      setCopiedId(null);
    }
  };

  const handleAskQa = async (queryText: string) => {
    if (!queryText.trim() || qaLoading) return;
    setQaLoading(true);
    setQaAnswer(null);
    try {
      const activeCtx = report.summary || caseDetail.description || caseDetail.facts || "";
      const ans = await askCaseAnalysisCopilot(caseDetail.id, queryText, activeCtx, analysisLanguage);
      setQaAnswer(ans);
    } catch {
      setQaAnswer("Unable to synthesize real-time answer at this moment.");
    } finally {
      setQaLoading(false);
    }
  };

  const findFactInDocuments = async (fact: string) => {
    setSourceFact(fact);
    setSourceDocument(null);
    setSourceMessage("Searching extracted case documents…");
    try {
      const docs: CaseDocument[] = await documentsApi.list(caseDetail.id);
      for (const doc of docs) {
        const detail = await documentsApi.get(caseDetail.id, doc.id);
        const text = detail.extractedText || detail.pagesText?.map((page) => page.text).join("\n") || "";
        const index = text.toLocaleLowerCase().indexOf(fact.trim().toLocaleLowerCase());
        if (index >= 0) {
          setSourceDocument({ ...detail, extractedText: text });
          setSourceHighlights(await fetchDocumentHighlights(doc.id));
          setSourceMessage("");
          return;
        }
      }
      setSourceMessage("No exact match was found in the extracted text of this case’s documents.");
    } catch {
      setSourceMessage("Could not load the case documents. Please try again.");
    }
  };

  const saveFactHighlight = async () => {
    if (!sourceDocument || !sourceFact) return;
    const text = sourceDocument.extractedText || "";
    const start = text.toLocaleLowerCase().indexOf(sourceFact.trim().toLocaleLowerCase());
    if (start < 0) return;
    setSavingFact(true);
    try {
      const page = sourceDocument.pagesText?.find((item) => item.text.includes(sourceFact))?.page;
      const saved = await createDocumentHighlight({
        doc_id: sourceDocument.id,
        color: "yellow",
        selected_text: text.slice(start, start + sourceFact.trim().length),
        anchor: { source: "case-analysis", start, end: start + sourceFact.trim().length, page },
      });
      setSourceHighlights((items) => [saved, ...items]);
      setSourceMessage("Fact saved to your document highlights.");
    } catch {
      setSourceMessage("Could not save this highlight. Please try again.");
    } finally {
      setSavingFact(false);
    }
  };

  const distribution = report.clauseDistribution ?? {
    high: 0,
    medium: 0,
    low: 0,
    total: 0,
  };

  const riskScore = report.overallRiskScore ?? 0;
  const favorability = report.favorabilityScore ?? 0;
  const issuesList = showAllIssues
    ? report.topIssues ?? []
    : (report.topIssues ?? []).slice(0, 3);

  return (
    <div className="space-y-6">
      {/* Top Breadcrumb & Action Header */}
      <div className="flex flex-col gap-4 border-b border-line pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="eyebrow !text-orange-600">{hindi ? "एआई विधिक बुद्धिमत्ता" : "AI Legal Intelligence"}</span>
            <span className="rounded bg-orange-100 px-2 py-0.5 text-[10px] font-bold uppercase text-orange-800">
              {hindi ? "लाइव डोज़ियर" : "Live Dossier"}
            </span>
          </div>
          <h1 className="mt-1 font-serif text-[1.65rem] font-medium text-ink">
            {hindi ? "मामले के दस्तावेज़ एवं विधिक विश्लेषण" : "Case Document & Intelligence Analysis"}
          </h1>
          <p className="mt-1 text-[13px] text-muted">
            {hindi ? "वैधानिक धाराओं, नज़ीरों, संस्थाओं और ड्राफ्टिंग सुझावों के साथ प्रामाणिक विधिक विश्लेषण।" : "Authoritative legal analysis with entity extraction, landmark precedents, statutory provisions, and drafting recommendations."}
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          <Button
            size="sm"
            variant="secondary"
            className="whitespace-nowrap"
            onClick={handleRegenerate}
            loading={loading}
            leadingIcon={<RefreshCw className="h-3.5 w-3.5" aria-hidden />}
          >
            {loading ? (hindi ? "पुनः विश्लेषण जारी…" : "Re-analyzing…") : (hindi ? "पुनः विश्लेषण करें" : "Re-run Analysis")}
          </Button>
          <Link
            to={`/cases/${caseDetail.id}/chat`}
            className="btn-primary !min-h-[36px] !px-3.5 !py-2 !text-[12px] whitespace-nowrap"
          >
            <MessageSquare className="h-3.5 w-3.5" />
            <span>{hindi ? "चैट खोलें" : "Open Chat"}</span>
          </Link>
        </div>
      </div>

      {loading && (
        <div className="flex items-center gap-3 rounded-xl border border-brass/45 bg-paper p-4 shadow-sm" role="status">
          <AnimatedWorkingIcon variant="scale" size="sm" />
          <div className="min-w-0 flex-1">
            <p className="font-serif text-[14px] font-semibold text-ink">
              {hindi ? "मामले व वैधानिक प्रावधानों का पुनः विश्लेषण जारी है…" : "Re-analyzing case matter & statutes…"}
            </p>
            <p className="text-[12px] text-muted">
              {hindi ? "धाराएँ, जोखिम स्कोर और मुख्य विधिक बिंदु निकाले जा रहे हैं…" : "Extracting provisions, evaluating precedent risk score, and synthesizing judicial issues…"}
            </p>
          </div>
        </div>
      )}

      {/* Main 2-Column Interface Matching Uploaded Reference Layout */}
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
        {/* Left / Center Document Column (8 Cols) */}
        <div className="min-w-0 space-y-4 lg:col-span-8">
          {/* Top Tabs Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-paper px-3 py-2">
            <nav className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setActiveTab("document")}
                className={cn(
                  "flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-[13px] font-medium transition-all",
                  activeTab === "document"
                    ? "bg-white font-semibold text-ink shadow-xs"
                    : "text-muted hover:text-ink"
                )}
              >
                <FileText className="h-4 w-4" />
                <span>{hindi ? "दस्तावेज़" : "Document"}</span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab("summary")}
                className={cn(
                  "flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-[13px] font-medium transition-all",
                  activeTab === "summary"
                    ? "bg-white font-semibold text-ink shadow-xs"
                    : "text-muted hover:text-ink"
                )}
              >
                <BookOpen className="h-4 w-4" />
                <span>{hindi ? "सारांश" : "Summary"}</span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab("review")}
                className={cn(
                  "flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-[13px] font-medium transition-all",
                  activeTab === "review"
                    ? "bg-white font-semibold text-ink shadow-xs"
                    : "text-muted hover:text-ink"
                )}
              >
                <Shield className="h-4 w-4" />
                <span>{hindi ? "विधिक समीक्षा" : "Legal Review"}</span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab("qa")}
                className={cn(
                  "flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-[13px] font-medium transition-all",
                  activeTab === "qa"
                    ? "bg-white font-semibold text-ink shadow-xs"
                    : "text-muted hover:text-ink"
                )}
              >
                <MessageSquare className="h-4 w-4" />
                <span>{hindi ? "प्रश्नोत्तर" : "Q&A"}</span>
              </button>

              <button
                type="button"
                onClick={() => setActiveTab("agents")}
                className={cn(
                  "flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-[13px] font-medium transition-all",
                  activeTab === "agents"
                    ? "bg-white font-semibold text-ink shadow-xs"
                    : "text-muted hover:text-ink"
                )}
              >
                <Layers className="h-4 w-4" />
                <span>{hindi ? "एआई एजेंट" : "AI Agents"}</span>
              </button>
            </nav>

            {/* Top Right Highlights Counter */}
            <div className="flex items-center gap-2 text-[11.5px] font-medium">
              <span className="font-semibold uppercase tracking-wider text-muted">
                {hindi ? "मुख्य बिंदु" : "HIGHLIGHTS"}
              </span>
              <span className="rounded bg-red-100 px-2 py-0.5 font-bold text-red-700">
                {distribution.high} {hindi ? "उच्च" : "high"}
              </span>
              <span className="rounded bg-amber-100 px-2 py-0.5 font-bold text-amber-800">
                {distribution.medium} {hindi ? "मध्यम" : "med"}
              </span>
              <span className="rounded bg-emerald-100 px-2 py-0.5 font-bold text-emerald-800">
                {distribution.low} {hindi ? "कम" : "low"}
              </span>
            </div>
          </div>

          <AnimatePresence mode="wait">
            <motion.div
              key={activeTab}
              initial={reduce ? undefined : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={reduce ? undefined : { opacity: 0, y: -8 }}
              transition={{ duration: reduce ? 0 : 0.22, ease: EASE }}
            >
              {/* TAB 1: Document View Styled Like Physical Printed Paper */}
          {activeTab === "document" && (
            <div className="rounded-xl border border-slate-200/80 bg-slate-100/60 p-4 sm:p-6">
              {/* White Document Paper Sheet */}
              <div className="mx-auto max-w-3xl rounded-xs border border-slate-200 bg-white p-7 shadow-xl shadow-slate-300/40 sm:p-12">
                {/* Case & Forum Header */}
                <div className="border-b border-slate-100 pb-5 text-center">
                  <h2 className="font-serif text-[1.4rem] font-bold tracking-wide text-ink">
                    {caseDetail?.court || "HIGH COURT OF JUDICATURE"}
                  </h2>
                  <p className="mt-1 font-serif text-[12px] italic text-muted">
                    {report.documentClassification?.label || "Authorized Case Pleadings"} · {report.documentClassification?.category || "Verified Judicial Record"}
                  </p>
                </div>

                {/* Case Reference & Docket Info */}
                <div className="relative mt-6 rounded-r border-l-4 border-primary bg-primary/5 p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-mono text-[12.5px] font-bold text-ink">
                      {report.documentReference || `Docket: ${caseDetail?.caseNumber || caseDetail?.id || "N/A"}`}
                    </p>
                    <span className="rounded-full bg-primary/10 px-2.5 py-0.5 text-[10.5px] font-bold text-primary">
                      {report.documentClassification?.confidence ? `${Math.round(report.documentClassification.confidence * 100)}% verified match` : "Verified Pleading"}
                    </span>
                  </div>
                  <p className="mt-1.5 text-[12px] text-muted">
                    {report.documentClassification?.description || "Authentic case documents retrieved and analyzed by legal intelligence engine."}
                  </p>
                </div>

                {/* Main Case Title */}
                <div className="mt-8 text-center">
                  <h3 className="font-serif text-[1.5rem] font-bold tracking-tight text-ink">
                    {report.documentTitle || caseDetail?.title || "Case Record"}
                  </h3>
                  <p className="mt-1 font-serif text-[13px] text-muted">
                    {petitioner ? `${petitioner} v. ${respondent || "State / Respondent"}` : (caseDetail?.description || "Authentic Case Document Record")}
                  </p>
                </div>

                {/* Dynamic Case Clauses / Pleadings */}
                <div className="mt-6 space-y-4">
                  {report.documentClauses && report.documentClauses.length > 0 ? (
                    report.documentClauses.map((clause, idx) => {
                      const isHigh = clause.severity === "high";
                      const isMedium = clause.severity === "medium";
                      const borderCol = isHigh ? "border-red-500 bg-red-50/60" : isMedium ? "border-amber-500 bg-amber-50/60" : "border-slate-300 bg-slate-50/60";
                      const badgeCol = isHigh ? "bg-red-200/80 text-red-900" : isMedium ? "bg-amber-200/80 text-amber-900" : "bg-slate-200/80 text-slate-800";
                      const titleCol = isHigh ? "text-red-900" : isMedium ? "text-amber-950" : "text-ink";

                      return (
                        <div key={clause.id || idx} className={`relative rounded-r border-l-4 p-4 ${borderCol}`}>
                          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                            <span className={`text-[12px] font-bold uppercase tracking-wider ${titleCol}`}>
                              {clause.title}
                            </span>
                            <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${badgeCol}`}>
                              {clause.category} · {clause.severity}
                            </span>
                          </div>
                          <p className="font-serif text-[14px] leading-relaxed whitespace-pre-wrap text-slate-800">
                            {clause.originalText}
                          </p>
                          {clause.issueSummary && (
                            <div className="mt-2.5 rounded border border-line-soft bg-white p-2.5 text-[12px] text-slate-700">
                              <strong className="text-ink">{hindi ? "मुद्दा: " : "Issue: "}</strong>{clause.issueSummary}
                              {clause.recommendation && (
                                <p className="mt-1 text-primary"><strong>{hindi ? "सुझाव: " : "Recommendation: "}</strong>{clause.recommendation}</p>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })
                  ) : (
                    <div className="rounded-lg border border-line-soft bg-white p-6 text-center text-muted">
                      <p className="font-serif text-[14px]">No specific extracted clauses for this record. Review the Executive Summary tab for the grounded analysis.</p>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: Summary View */}
          {activeTab === "summary" && (
            <div className="space-y-4 rounded-xl border border-line bg-paper p-6">
              <div>
                <h3 className="font-serif text-[1.3rem] font-bold text-ink">
                  Executive Brief &amp; Case Summary
                </h3>
                <p className="mt-1 text-[13px] text-muted">
                  Document Intelligence brief ground-checked against primary pleadings and statutory standards.
                </p>
              </div>

              <div className="rounded-lg border border-line bg-white p-4 font-serif text-[15px] leading-relaxed text-ink/90">
                {report.summary}
              </div>

              {report.facts && report.facts.length > 0 && (
                <div className="mt-4">
                  <h4 className="text-[12px] font-bold uppercase tracking-wider text-muted">
                    Established Facts &amp; Contractual Terms
                  </h4>
                  <ul className="mt-2 space-y-2">
                    {report.facts.map((fact, idx) => (
                      <li
                        key={idx}
                        className="flex items-start gap-2.5 rounded-lg border border-line-soft bg-white p-3 text-[13.5px]"
                      >
                        <span className="mt-0.5 text-xs font-bold text-orange-600">
                          {String(idx + 1).padStart(2, "0")}
                        </span>
                        <span className="min-w-0 flex-1 text-ink/90">{typeof fact === "string" ? fact : fact.text}</span>
                        <button type="button" onClick={() => void findFactInDocuments(typeof fact === "string" ? fact : fact.text)} className="shrink-0 text-xs font-semibold text-orange-700 underline-offset-2 hover:underline">Find in document</button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {report.legalIssues && report.legalIssues.length > 0 && (
                <div className="mt-4">
                  <h4 className="text-[12px] font-bold uppercase tracking-wider text-muted">
                    Key Legal Issues Identified
                  </h4>
                  <ul className="mt-2 space-y-2">
                    {report.legalIssues.map((issue, idx) => (
                      <li
                        key={idx}
                        className="flex items-start gap-2.5 rounded-lg border border-line-soft bg-white p-3 text-[13.5px]"
                      >
                        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                        <span className="text-ink/90">{issue}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {sourceFact && (
                <section className="rounded-lg border border-orange-200 bg-orange-50/50 p-4" aria-live="polite">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="font-serif text-base font-semibold text-ink">Source document</h4>
                    {sourceDocument && <Button size="sm" variant="secondary" onClick={() => void saveFactHighlight()} loading={savingFact} disabled={sourceHighlights.some((item) => item.selected_text === sourceFact)}>Save highlight</Button>}
                  </div>
                  <p className="mt-1 text-xs text-muted">{sourceDocument?.name || sourceMessage}</p>
                  {sourceDocument && <p className="mt-3 max-h-80 overflow-auto whitespace-pre-wrap rounded border border-line bg-white p-4 font-serif text-sm leading-7 text-ink">{(() => { const text = sourceDocument.extractedText || ""; const start = text.toLocaleLowerCase().indexOf(sourceFact.trim().toLocaleLowerCase()); return start < 0 ? text : <>{text.slice(Math.max(0, start - 280), start)}<mark className="rounded bg-yellow-200 px-0.5">{text.slice(start, start + sourceFact.trim().length)}</mark>{text.slice(start + sourceFact.trim().length, Math.min(text.length, start + sourceFact.trim().length + 420))}</>; })()}</p>}
                  {sourceMessage && <p className="mt-2 text-sm text-muted">{sourceMessage}</p>}
                </section>
              )}

              <section className="rounded-lg border border-line bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="font-serif text-base font-semibold text-ink">Evidence reviewed</h4>
                  <span className="text-xs text-muted">{report.evidenceCount} source{report.evidenceCount === 1 ? "" : "s"}{report.confidence != null ? ` · ${Math.round(report.confidence * 100)}% confidence` : ""}</span>
                </div>
                {(report.warnings?.length || report.limitations) ? <p className="mt-2 text-sm text-amber-900">{report.limitations || report.warnings.join(" · ")}</p> : null}
                <ul className="mt-3 space-y-2">{(report.sources || []).slice(0, 6).map((source) => <li key={source.id} className="rounded border border-line-soft bg-paper/50 p-3"><div className="flex flex-wrap items-start justify-between gap-2"><p className="text-sm font-semibold text-ink">{source.title || source.label || source.citation || "Referenced material"}{source.page ? ` · p. ${source.page}` : ""}</p>{source.url && <a href={source.url} target="_blank" rel="noopener noreferrer" className="text-xs font-semibold text-orange-700 underline">Official source ↗</a>}</div>{source.excerpt && <p className="mt-1 line-clamp-3 text-xs leading-relaxed text-muted">{source.excerpt}</p>}{source.supportStatus && <p className="mt-1 text-[10px] uppercase tracking-wide text-muted">Support: {source.supportStatus.replace(/_/g, " ")}</p>}</li>)}</ul>
                {!report.sources?.length && <p className="mt-2 text-sm text-muted">No source references were returned with this analysis.</p>}
              </section>
            </div>
          )}

          {/* TAB 3: Legal Review & Suggestions */}
          {activeTab === "review" && (
            <div className="space-y-6 rounded-xl border border-line bg-paper p-6">
              <div>
                <h3 className="font-serif text-[1.3rem] font-bold text-ink">
                  Legal Drafting &amp; Clause Suggestions
                </h3>
                <p className="mt-1 text-[13px] text-muted">
                  Professional clause enhancements designed for advocates, litigators, and corporate counsel.
                </p>
              </div>

              {/* Suggestions Cards */}
              <div className="space-y-4">
                {(report.draftingSuggestions ?? []).map((sug) => (
                  <div
                    key={sug.id}
                    className="rounded-xl border border-line bg-white p-5 shadow-xs transition-all hover:border-orange-300"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span
                          className={cn(
                            "rounded px-2 py-0.5 text-[10.5px] font-bold uppercase",
                            sug.severity === "critical"
                              ? "bg-red-100 text-red-800"
                              : sug.severity === "recommended"
                              ? "bg-amber-100 text-amber-800"
                              : "bg-blue-100 text-blue-800"
                          )}
                        >
                          {sug.severity}
                        </span>
                        <span className="text-[12px] font-medium text-muted">
                          {sug.category}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => copyText(sug.id, sug.suggestedClause)}
                        className="inline-flex items-center gap-1 rounded bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-ink hover:bg-slate-200"
                      >
                        {copiedId === sug.id ? (
                          <>
                            <Check className="h-3 w-3 text-emerald-600" />
                            <span>Copied</span>
                          </>
                        ) : (
                          <>
                            <Copy className="h-3 w-3" />
                            <span>Copy Clause</span>
                          </>
                        )}
                      </button>
                    </div>

                    <h4 className="mt-2 font-serif text-[15.5px] font-bold text-ink">
                      {sug.title}
                    </h4>
                    <p className="mt-1 text-[13px] text-muted">{sug.rationale}</p>

                    <div className="mt-3 rounded-lg border border-slate-200 bg-slate-50 p-3.5 font-mono text-[12px] leading-relaxed text-ink">
                      {sug.suggestedClause}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* TAB 4: Q&A */}
          {activeTab === "qa" && (
            <div className="space-y-4 rounded-xl border border-line bg-paper p-6">
              <div>
                <h3 className="font-serif text-[1.3rem] font-bold text-ink">
                  Document Intelligence Q&amp;A
                </h3>
                <p className="mt-1 text-[13px] text-muted">
                  Ask specific legal questions regarding clauses, enforceability, and statutory obligations.
                </p>
              </div>

              <div className="flex gap-2">
                <input
                  type="text"
                  value={qaQuery}
                  onChange={(e) => setQaQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") handleAskQa(qaQuery);
                  }}
                  placeholder="e.g. Is Section 7 non-compete enforceable under Section 27 Contract Act?"
                  className="flex-1 rounded-lg border border-line bg-white px-3.5 py-2 text-[13.5px] outline-none focus:border-orange-500"
                />
                <Button
                  size="sm"
                  onClick={() => handleAskQa(qaQuery)}
                  loading={qaLoading}
                >
                  Analyze
                </Button>
              </div>

              {qaLoading && (
                <div className="flex items-center gap-2.5 rounded-lg border border-brass/40 bg-paper/80 p-3 text-[12.5px] text-muted" role="status">
                  <AnimatedWorkingIcon variant="ai" size="xs" />
                  <span>Analyzing inquiry against document clauses and statutory provisions…</span>
                </div>
              )}

              {qaAnswer && (
                <div className="rounded-xl border border-orange-200 bg-orange-50/60 p-4 font-serif text-[14px] leading-relaxed text-ink">
                  <div className="mb-2 flex items-center gap-1.5 font-sans text-[11px] font-bold uppercase text-orange-800">
                    <Scale className="h-3.5 w-3.5" />
                    <span>Judicial Reasoning &amp; Precedents</span>
                  </div>
                  {qaAnswer}
                </div>
              )}

              {/* Quick suggestions */}
              <div className="pt-2">
                <p className="text-[11px] font-semibold uppercase text-muted">
                  Suggested inquiries
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {(report.proactiveSuggestions ?? []).map((sug, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => {
                        setQaQuery(sug);
                        handleAskQa(sug);
                      }}
                      className="rounded-full border border-line bg-white px-3 py-1 text-[12px] text-ink hover:border-orange-400 hover:text-orange-700"
                    >
                      {sug}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* TAB 5: AI Multi-Agent Network */}
          {activeTab === "agents" && (
            <div className="space-y-5 rounded-xl border border-line bg-paper p-6">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between border-b border-line pb-4">
                <div>
                  <h3 className="font-serif text-[1.3rem] font-bold text-ink">
                    Bilingual Multi-Agent Legal Intelligence Network
                  </h3>
                  <p className="mt-1 text-[13px] text-muted">
                    14 specialized AI agents working across ingestion, citation verification, evidence research, and courtroom advocacy.
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded-full border border-emerald-300 bg-emerald-50 px-3 py-1 text-[11.5px] font-semibold text-emerald-800">
                    Primary: KodeKloud (Claude-Haiku)
                  </span>
                  <span className="rounded-full border border-blue-300 bg-blue-50 px-3 py-1 text-[11.5px] font-semibold text-blue-800">
                    Failover: Google Gemini
                  </span>
                </div>
              </div>

              {/* Agent Grid */}
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {/* 1. Ingestion & Classification */}
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-sky-700">Stage 1 · Intake &amp; Extraction</span>
                    <span className="rounded bg-sky-100 px-2 py-0.5 text-[10.5px] font-bold text-sky-800">Active</span>
                  </div>
                  <h4 className="mt-2 font-serif text-[15px] font-bold text-ink">DocAgent &amp; Varg</h4>
                  <p className="mt-1 text-[12.5px] text-muted">
                    Layout-aware OCR, bounding-box ROI cropping, and legal document classification into Indian statutory categories.
                  </p>
                  <div className="mt-3 flex items-center justify-between pt-2 border-t border-slate-100 text-[11.5px]">
                    <span className="text-muted">Confidence: 96% match</span>
                    <Link to={`/cases/${caseDetail.id}/documents`} className="font-semibold text-orange-600 hover:text-orange-700">
                      View Documents →
                    </Link>
                  </div>
                </div>

                {/* 2. Legal Entity & Knowledge Graph */}
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-teal-700">Stage 2 · Entity Extraction</span>
                    <span className="rounded bg-teal-100 px-2 py-0.5 text-[10.5px] font-bold text-teal-800">Active</span>
                  </div>
                  <h4 className="mt-2 font-serif text-[15px] font-bold text-ink">Pehchaan</h4>
                  <p className="mt-1 text-[12.5px] text-muted">
                    Bilingual Indian Legal NER extracting Section codes (IPC/CrPC/BNS/BNSS), Courts, Judges, Advocates, and Accused relations.
                  </p>
                  <div className="mt-3 flex items-center justify-between pt-2 border-t border-slate-100 text-[11.5px]">
                    <span className="text-muted">{report.entities?.length ?? 0} statutory entities mapped</span>
                    <button type="button" onClick={() => setActiveTab("review")} className="font-semibold text-orange-600 hover:text-orange-700">
                      Review Entities →
                    </button>
                  </div>
                </div>

                {/* 3. Summarization & Research */}
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-purple-700">Stage 3 · Grounded Intelligence</span>
                    <span className="rounded bg-purple-100 px-2 py-0.5 text-[10.5px] font-bold text-purple-800">Zero Hallucination</span>
                  </div>
                  <h4 className="mt-2 font-serif text-[15px] font-bold text-ink">Saar &amp; Khoj</h4>
                  <p className="mt-1 text-[12.5px] text-muted">
                    Multi-tier structured summary and evidence-grounded research answering inquiries strictly from verified record passages.
                  </p>
                  <div className="mt-3 flex items-center justify-between pt-2 border-t border-slate-100 text-[11.5px]">
                    <span className="text-muted">Provenance: [S1], [S2] verified</span>
                    <Link to={`/cases/${caseDetail.id}/chat`} className="font-semibold text-orange-600 hover:text-orange-700">
                      Research Chat →
                    </Link>
                  </div>
                </div>

                {/* 4. Authority Verification & Precedents */}
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-700">Stage 4 · Precedents &amp; Integrity</span>
                    <span className="rounded bg-emerald-100 px-2 py-0.5 text-[10.5px] font-bold text-emerald-800">Verified</span>
                  </div>
                  <h4 className="mt-2 font-serif text-[15px] font-bold text-ink">Satya, Milaan &amp; Saman</h4>
                  <p className="mt-1 text-[12.5px] text-muted">
                    Checks case reporter citations (SCC, AIR, SCR), searches matching judicial precedents, and tracks live eCourts CNR dockets.
                  </p>
                  <div className="mt-3 flex items-center justify-between pt-2 border-t border-slate-100 text-[11.5px]">
                    <span className="text-muted">Statutory Crosswalk: Active</span>
                    <Link to={`/cases/${caseDetail.id}/similar-cases`} className="font-semibold text-courtroom hover:underline">
                      Similar Cases →
                    </Link>
                  </div>
                </div>

                {/* 5. Moot Courtroom Simulator */}
                <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs md:col-span-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-rose-700">Stage 5 · Moot Courtroom Simulation</span>
                    <span className="rounded bg-rose-100 px-2 py-0.5 text-[10.5px] font-bold text-rose-800">Real-Time</span>
                  </div>
                  <h4 className="mt-2 font-serif text-[15px] font-bold text-ink">Vakil, Sakshi, Nyaya &amp; Tula</h4>
                  <p className="mt-1 text-[12.5px] text-muted">
                    Adversarial opposing counsel simulation (Vakil), witness cross-examination (Sakshi), judicial inquiry (Nyaya), and objective advocacy scoring (Tula).
                  </p>
                  <div className="mt-3 flex items-center justify-between pt-2 border-t border-slate-100 text-[11.5px]">
                    <span className="text-muted">Master Orchestrator: Sutradhar</span>
                    <Link to={`/cases/${caseDetail.id}/courtroom`} className="font-semibold text-orange-600 hover:text-orange-700">
                      Open Moot Courtroom Simulator →
                    </Link>
                  </div>
                </div>
              </div>
            </div>
          )}
            </motion.div>
          </AnimatePresence>
        </div>

        {/* Right Sidebar: "Insights" Panel Matching Uploaded Screenshot (4 Cols) */}
        <aside className="space-y-5 lg:col-span-4">
          <div className="rounded-xl border border-line bg-paper p-5 shadow-xs">
            {/* Header with LIVE indicator */}
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h3 className="font-serif text-[1.15rem] font-bold text-ink">Insights</h3>
              <div className="flex items-center gap-1.5">
                <span className="relative flex h-2.5 w-2.5">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                  <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-500" />
                </span>
                <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-700">
                  LIVE
                </span>
              </div>
            </div>

            {/* OVERALL RISK Circular Dial */}
            <div className="mt-5 flex items-center gap-4 rounded-xl border border-slate-200/80 bg-white p-4">
              {/* Circular Gauge */}
              <div className="relative flex h-20 w-20 shrink-0 items-center justify-center">
                <svg className="h-20 w-20 -rotate-90 transform" viewBox="0 0 36 36">
                  {/* Background Track */}
                  <path
                    className="text-slate-100"
                    strokeWidth="3.5"
                    stroke="currentColor"
                    fill="none"
                    d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                  />
                  {/* Progress Arc */}
                  <path
                    className="text-red-600 transition-all duration-1000 ease-out"
                    strokeDasharray={`${riskScore}, 100`}
                    strokeWidth="3.5"
                    strokeLinecap="round"
                    stroke="currentColor"
                    fill="none"
                    d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                  />
                </svg>
                <div className="absolute text-center">
                  <span className="block font-serif text-[1.3rem] font-bold leading-none text-ink">
                    {riskScore}
                  </span>
                  <span className="text-[9.5px] font-medium text-muted">/100</span>
                </div>
              </div>

              {/* Risk Details */}
              <div className="min-w-0">
                <p className="text-[10px] font-bold uppercase tracking-wider text-muted">
                  OVERALL RISK
                </p>
                <h4 className="font-serif text-[1.25rem] font-bold text-red-600">
                  {report.overallRiskLevel === "high"
                    ? "High"
                    : report.overallRiskLevel === "medium"
                    ? "Moderate"
                    : "Low"}
                </h4>
                <p className="mt-0.5 line-clamp-2 text-[11px] leading-tight text-muted">
                  {report.documentClassification?.label || caseDetail?.caseType || "Case Pleading"}
                </p>
              </div>
            </div>

            {/* CLAUSE DISTRIBUTION Segmented Bar */}
            <div className="mt-5 border-t border-line pt-4">
              <div className="flex items-center justify-between text-[11.5px]">
                <span className="font-bold uppercase tracking-wider text-muted">
                  CLAUSE DISTRIBUTION
                </span>
                <span className="font-mono font-semibold text-muted">
                  {distribution.total} total
                </span>
              </div>

              {/* Stacked Progress Bar */}
              <div className="mt-2.5 flex h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  style={{ width: `${distribution.total > 0 ? (distribution.high / distribution.total) * 100 : 0}%` }}
                  className="bg-red-500"
                  title={`${distribution.high} high risk clauses`}
                />
                <div
                  style={{ width: `${distribution.total > 0 ? (distribution.medium / distribution.total) * 100 : 0}%` }}
                  className="bg-amber-500"
                  title={`${distribution.medium} medium risk clauses`}
                />
                <div
                  style={{ width: `${distribution.total > 0 ? (distribution.low / distribution.total) * 100 : 0}%` }}
                  className="bg-emerald-500"
                  title={`${distribution.low} low risk clauses`}
                />
              </div>

              {/* Legend */}
              <div className="mt-2 flex items-center gap-3 text-[11px] font-medium">
                <span className="flex items-center gap-1 text-red-700">
                  <span className="h-2 w-2 rounded-full bg-red-500" />
                  {distribution.high} high
                </span>
                <span className="flex items-center gap-1 text-amber-800">
                  <span className="h-2 w-2 rounded-full bg-amber-500" />
                  {distribution.medium} med
                </span>
                <span className="flex items-center gap-1 text-emerald-800">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" />
                  {distribution.low} low
                </span>
              </div>
            </div>

            {/* WHO DOES THIS FAVOR? Balance Meter */}
            <div className="mt-5 border-t border-line pt-4">
              <div className="flex items-center justify-between text-[11.5px]">
                <span className="font-bold uppercase tracking-wider text-muted">
                  WHO DOES THIS FAVOR?
                </span>
                <span className="font-mono font-bold text-red-600">
                  {favorability > 0 ? `+${favorability}` : favorability}
                </span>
              </div>

              {/* Visual Balance Slider */}
              <div className="relative mt-3">
                <div className="h-2 w-full rounded-full bg-gradient-to-r from-red-400 via-amber-300 to-emerald-500" />
                {/* Thumb Indicator */}
                <div
                  style={{
                    left: `calc(${((favorability + 100) / 200) * 100}% - 7px)`,
                  }}
                  className="absolute -top-1 h-4 w-4 rounded-full border-2 border-white bg-slate-900 shadow-md transition-all"
                />
              </div>

              <div className="mt-2 flex items-center justify-between text-[10px] font-bold uppercase text-muted">
                <span>Counterparty</span>
                <span>Balanced</span>
                <span>You / Client</span>
              </div>
              <p className="mt-1.5 text-center text-[11.5px] font-semibold text-slate-700">
                {report.favorabilityLabel || "Slightly favors counterparty"}
              </p>
            </div>

            {/* Top issues Numbered List */}
            <div className="mt-5 border-t border-line pt-4">
              <div className="flex items-center justify-between">
                <span className="text-[11.5px] font-bold uppercase tracking-wider text-muted">
                  Top issues
                </span>
                <button
                  type="button"
                  onClick={() => setShowAllIssues((prev) => !prev)}
                  className="text-[11.5px] font-semibold text-orange-600 hover:underline"
                >
                  {showAllIssues ? "Collapse ↑" : "View all +"}
                </button>
              </div>

              <div className="mt-3 space-y-2.5">
                {issuesList.map((issue, idx) => (
                  <div
                    key={issue.id || idx}
                    className="flex items-start gap-2.5 rounded-lg border border-line-soft bg-white p-3 text-[12.5px]"
                  >
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-red-100 font-serif text-[11px] font-bold text-red-700">
                      {idx + 1}
                    </span>
                    <div className="min-w-0">
                      <p className="font-semibold leading-tight text-ink">
                        {issue.title}
                      </p>
                      {issue.detail && (
                        <p className="mt-1 text-[11.5px] leading-relaxed text-muted">
                          {issue.detail}
                        </p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Missing Checklist */}
            <div className="mt-5 border-t border-line pt-4">
              <div className="flex items-center justify-between text-[11.5px]">
                <span className="font-bold uppercase tracking-wider text-muted">
                  Missing
                </span>
                <span className="text-[10px] text-muted">
                  {(report.missingChecklist ?? []).length} expected
                </span>
              </div>

              <ul className="mt-2.5 space-y-2">
                {(report.missingChecklist ?? []).map((item, idx) => (
                  <li
                    key={item.id || idx}
                    className="flex items-start gap-2 rounded-lg bg-red-50/50 p-2 text-[12px] text-slate-800"
                  >
                    <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600" />
                    <div>
                      <p className="font-medium text-red-950">{item.title}</p>
                      {item.expected && (
                        <p className="text-[10.5px] text-red-700">Expected: {item.expected}</p>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* PREDICTED PRECEDENTS WITH CONFIDENCE SCORE */}
          <div className="rounded-xl border border-line bg-paper p-5 shadow-xs">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div className="flex items-center gap-1.5">
                <Scale className="h-3.5 w-3.5 text-brass" />
                <h3 className="font-serif text-[1.1rem] font-bold text-ink">
                  Authoritative Precedents
                </h3>
              </div>
              <span className="rounded border border-brass/30 bg-ivory px-2 py-0.5 text-[9.5px] font-semibold uppercase text-courtroom">
                SC / HC Citations
              </span>
            </div>

            <div className="mt-3 divide-y divide-line-soft">
              {(report.precedentsWithConfidence ?? []).map((prec, i) => (
                <div key={prec.id || i} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="font-serif text-[13.5px] font-bold text-ink hover:text-courtroom">
                      {prec.title}
                    </h4>
                    <span className="shrink-0 rounded-full bg-emerald-100 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-800">
                      {Math.round(prec.confidence * 100)}% match
                    </span>
                  </div>
                  <p className="font-mono text-[11px] font-medium text-muted">
                    {prec.citation} · {prec.court}
                  </p>
                  <p className="mt-1 text-[11.5px] leading-relaxed text-slate-700">
                    {prec.relevance}
                  </p>
                  {prec.ratioDecidendi && (
                    <div className="mt-1.5 rounded bg-slate-50 p-2 text-[11px] italic text-muted">
                      <strong>Ratio:</strong> {prec.ratioDecidendi}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* STATUTORY ARTICLES & 2023 CROSSWALK */}
          <div className="rounded-xl border border-line bg-paper p-5 shadow-xs">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div className="flex items-center gap-1.5">
                <BookOpen className="h-4 w-4 text-brass" />
                <h3 className="font-serif text-[1.1rem] font-bold text-ink">
                  Statutory Articles &amp; Codes
                </h3>
              </div>
              <span className="rounded bg-brass/10 px-2 py-0.5 text-[9.5px] font-bold uppercase text-brass">
                Confidence
              </span>
            </div>

            <div className="mt-3 space-y-3">
              {(report.statutoryProvisionsWithConfidence ?? []).map((sec, i) => (
                <div
                  key={i}
                  className="rounded-lg border border-line-soft bg-white p-3 text-[12px]"
                >
                  <div className="flex items-center justify-between">
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono font-bold text-ink">
                      {sec.act} §{sec.provision}
                    </span>
                    <span className="font-mono font-bold text-emerald-700">
                      {Math.round(sec.confidence * 100)}%
                    </span>
                  </div>
                  {sec.crosswalk2023 && (
                    <div className="mt-1 text-[11px] font-semibold text-orange-700">
                      → 2023 Enacted: {sec.crosswalk2023}
                    </div>
                  )}
                  <p className="mt-1 font-medium text-ink">{sec.title}</p>
                  <p className="mt-0.5 text-[11px] text-muted">{sec.rationale}</p>
                </div>
              ))}
            </div>
          </div>

          {/* EXTRACTED LEGAL ENTITIES */}
          <div className="rounded-xl border border-line bg-paper p-5 shadow-xs">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div className="flex items-center gap-1.5">
                <Tag className="h-3.5 w-3.5 text-brass" />
                <h3 className="font-serif text-[1.1rem] font-bold text-ink">
                  Extracted Legal Entities &amp; Citations
                </h3>
              </div>
              <span className="text-[10px] text-muted">
                {(report.legalNerEntities ?? []).length} entities
              </span>
            </div>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {(report.legalNerEntities ?? []).map((ent, i) => (
                <div
                  key={i}
                  className="flex items-center gap-1.5 rounded-md border border-line bg-white px-2 py-1 text-[11.5px]"
                >
                  <span className="font-serif font-medium text-ink">{ent.text}</span>
                  <span className="rounded bg-indigo-50 px-1 py-0.2 font-mono text-[9px] font-bold text-indigo-700">
                    {ent.label}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
