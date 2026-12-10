import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { LoadingState, WorkingIndicator } from "@/components/ui/States";
import { SafeMarkdown } from "@/components/chat/safeMarkdown";
import { apiUrl } from "@/utils/apiUrl";
import {
  AlertTriangle,
  BookmarkCheck,
  BookmarkPlus,
  Check,
  ChevronLeft,
  ChevronRight,
  Copy,
  Download,
  ExternalLink,
  FileText,
  FolderPlus,
  Maximize2,
  Minimize2,
  Scale,
  Search,
  Send,
  Sparkles,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import {
  addDocumentToCase,
  askLibraryDocumentQuestion,
  fetchIntegratedLibraryDocument,
  fetchLibraryDocumentFileBlob,
  saveDocumentToLegalLibrary,
  summarizeLibraryDocument,
  type DocumentAskResponse,
  type IntegratedLibraryDocument,
} from "@/api/library";
import { tokenStorage } from "@/services/tokenStorage";
import { cn } from "@/utils/cn";

export type ReaderInitialTab = "document" | "summary" | "qa";

export interface IntegratedLegalReaderModalProps {
  docId: string | null;
  initialTab?: ReaderInitialTab;
  activeCaseId?: string | null;
  onClose: () => void;
  onSavedToLibrary?: (docId: string) => void;
  onAddedToCase?: (docId: string, caseId: string) => void;
}

const CLASS_BADGE: Record<string, { label: string; cls: string }> = {
  OFFICIAL_PRIMARY: { label: "Official Primary", cls: "border-emerald-300 bg-emerald-50 text-emerald-900" },
  AUTHORIZED_REPOSITORY: { label: "Authorized Repository", cls: "border-blue-300 bg-blue-50 text-blue-900" },
  SECONDARY_SOURCE: { label: "Secondary Source", cls: "border-amber-300 bg-amber-50 text-amber-900" },
  USER_UPLOADED: { label: "Personal Upload", cls: "border-indigo-300 bg-indigo-50 text-indigo-900" },
  UNVERIFIED: { label: "Unverified Source", cls: "border-slate-300 bg-slate-100 text-slate-700" },
};

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  VERIFIED: { label: "Verified & Extracted", cls: "bg-emerald-100 text-emerald-900" },
  PARTIALLY_EXTRACTED: { label: "Partial Extraction", cls: "bg-amber-100 text-amber-900" },
  UNAVAILABLE: { label: "Original Unavailable", cls: "bg-rose-100 text-rose-900" },
  FAILED: { label: "Extraction Failed", cls: "bg-rose-100 text-rose-900" },
  DISCOVERED: { label: "Discovered", cls: "bg-slate-100 text-slate-800" },
};

export const IntegratedLegalReaderModal: React.FC<IntegratedLegalReaderModalProps> = ({
  docId,
  initialTab = "document",
  activeCaseId = null,
  onClose,
  onSavedToLibrary,
  onAddedToCase,
}) => {
  const [doc, setDoc] = useState<IntegratedLibraryDocument | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [activeTab, setActiveTab] = useState<ReaderInitialTab>(initialTab);
  const [viewMode, setViewMode] = useState<"pdf" | "text">("text");
  const [fullscreen, setFullscreen] = useState(false);

  // Original file state
  const [fileBlobUrl, setFileBlobUrl] = useState<string | null>(null);
  const [pdfDataBytes, setPdfDataBytes] = useState<Uint8Array | null>(null);
  const [pdfPage, setPdfPage] = useState(1);
  const [pdfTotalPages, setPdfTotalPages] = useState(0);
  const [zoom, setZoom] = useState(1.25);
  const [pdfError, setPdfError] = useState<string | null>(null);
  const [pdfRendering, setPdfRendering] = useState(false);
  const [fallbackPageImgUrl, setFallbackPageImgUrl] = useState<string | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const pdfDocRef = useRef<any>(null);

  // Search & text navigation
  const [searchQuery, setSearchQuery] = useState("");
  const [textPageIndex, setTextPageIndex] = useState(0);

  // Actions
  const [copiedCitation, setCopiedCitation] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [addingToCase, setAddingToCase] = useState(false);
  const [addedToCase, setAddedToCase] = useState(false);

  // AI Summary & Q&A
  const [summary, setSummary] = useState<string | null>(null);
  const [summarizing, setSummarizing] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [qaHistory, setQaHistory] = useState<Array<{ q: string; res: DocumentAskResponse }>>([]);
  const [qaError, setQaError] = useState<string | null>(null);

  useEffect(() => {
    setActiveTab(initialTab);
  }, [initialTab, docId]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && docId) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [docId, onClose]);

  useEffect(() => {
    if (!docId) return;
    let cancelled = false;
    let createdUrl: string | null = null;

    setLoading(true);
    setError(null);
    setDoc(null);
    setSummary(null);
    setSummaryError(null);
    setQaHistory([]);
    setQaError(null);
    setPdfError(null);
    setAddedToCase(false);
    setFileBlobUrl(null);
    setPdfDataBytes(null);
    setPdfPage(1);
    setTextPageIndex(0);
    pdfDocRef.current = null;

    fetchIntegratedLibraryDocument(docId)
      .then(async (loaded) => {
        if (cancelled) return;
        setDoc(loaded);
        setSaved(Boolean(loaded.saved_to_library));

        const mime = (loaded.mime_type || "").toLowerCase();
        const isPdf = mime.includes("pdf");

        if (loaded.has_original_file && loaded.file_url && isPdf) {
          try {
            const { blob, contentType } = await fetchLibraryDocumentFileBlob(loaded.file_url);
            if (cancelled) return;
            const ct = contentType.toLowerCase();
            if (isPdf || ct.includes("pdf")) {
              createdUrl = URL.createObjectURL(blob);
              const bytes = new Uint8Array(await blob.arrayBuffer());
              if (cancelled) return;
              setFileBlobUrl(createdUrl);
              setPdfDataBytes(bytes);
              setViewMode("pdf");
            } else {
              setViewMode("text");
            }
          } catch {
            if (!cancelled) setViewMode("text");
          }
        } else {
          setViewMode("text");
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Could not load document.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [docId]);

  const renderPdfPage = useCallback(async (pageNum: number, scale: number) => {
    if (!pdfDocRef.current || !canvasRef.current) return;
    setPdfRendering(true);
    try {
      const page = await pdfDocRef.current.getPage(pageNum);
      const viewport = page.getViewport({ scale });
      const canvas = canvasRef.current;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      canvas.height = viewport.height;
      canvas.width = viewport.width;
      await page.render({ canvasContext: ctx, viewport }).promise;
    } catch (err) {
      setPdfError(err instanceof Error ? err.message : "Failed to render PDF page.");
    } finally {
      setPdfRendering(false);
    }
  }, []);

  useEffect(() => {
    if (viewMode !== "pdf" || !pdfDataBytes || loading || activeTab !== "document") return;
    let cancelled = false;
    let worker: Worker | null = null;
    setPdfRendering(true);
    setPdfError(null);
    (async () => {
      try {
        const pdfjsLib = await import("pdfjs-dist");
        worker = new Worker(new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url), { type: "module" });
        pdfjsLib.GlobalWorkerOptions.workerPort = worker;
        const pdfDoc = await pdfjsLib.getDocument({ data: pdfDataBytes.slice() }).promise;
        if (cancelled) return;
        pdfDocRef.current = pdfDoc;
        setPdfTotalPages(pdfDoc.numPages);
        await renderPdfPage(pdfPage, zoom);
      } catch (err) {
        console.error("IntegratedLegalReader PDF render error:", err);
        if (!cancelled) {
          setPdfError("Using server-rendered PDF page viewer.");
        }
      } finally {
        if (!cancelled) setPdfRendering(false);
      }
    })();
    return () => {
      cancelled = true;
      worker?.terminate();
    };
  }, [pdfDataBytes, viewMode, activeTab, loading]);

  useEffect(() => {
    if (viewMode !== "pdf" || !pdfError || !doc?.doc_id) return;
    let cancelled = false;
    let created: string | null = null;
    const token = tokenStorage.get();
    fetch(apiUrl(`/api/v1/library/documents/${encodeURIComponent(doc.doc_id)}/pages/${pdfPage}/image`), {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "include",
    })
      .then((r) => (r.ok ? r.blob() : Promise.reject(new Error("Page image failed"))))
      .then((blob) => {
        if (cancelled) return;
        created = URL.createObjectURL(blob);
        setFallbackPageImgUrl(created);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
      if (created) URL.revokeObjectURL(created);
    };
  }, [viewMode, pdfError, doc?.doc_id, pdfPage]);

  useEffect(() => {
    if (viewMode === "pdf" && pdfDocRef.current) {
      void renderPdfPage(pdfPage, zoom);
    }
  }, [pdfPage, zoom, viewMode, renderPdfPage]);

  const runSummary = useCallback(async () => {
    if (!doc || summarizing || summary) return;
    setSummarizing(true);
    setSummaryError(null);
    try {
      const res = await summarizeLibraryDocument(doc.doc_id, doc.language === "hi" ? "hi" : "en");
      setSummary(res.summary);
    } catch (err) {
      setSummaryError(err instanceof Error ? err.message : "Could not generate summary.");
    } finally {
      setSummarizing(false);
    }
  }, [doc, summarizing, summary]);

  useEffect(() => {
    if (activeTab === "summary" && doc && !summary && !summarizing && !summaryError) {
      void runSummary();
    }
  }, [activeTab, doc, summary, summarizing, summaryError, runSummary]);

  const pages = useMemo(() => {
    if (!doc) return [];
    if (doc.pages_text && doc.pages_text.length > 0) return doc.pages_text;
    return doc.full_text ? [{ page_number: 1, text: doc.full_text }] : [];
  }, [doc]);

  const matchingPageIndices = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return [];
    return pages
      .map((p, idx) => ((p.text || "").toLowerCase().includes(q) ? idx : -1))
      .filter((idx) => idx >= 0);
  }, [pages, searchQuery]);

  if (!docId) return null;

  const handleCopyCitation = async () => {
    if (!doc) return;
    const text = [doc.title, doc.court, doc.citation || doc.case_number, doc.judgment_date, doc.original_url]
      .filter(Boolean)
      .join(" | ");
    await navigator.clipboard?.writeText(text);
    setCopiedCitation(true);
    window.setTimeout(() => setCopiedCitation(false), 1800);
  };

  const handleSaveToLibrary = async () => {
    if (!doc || saving) return;
    setSaving(true);
    try {
      await saveDocumentToLegalLibrary(doc.doc_id, { category: doc.category });
      setSaved(true);
      onSavedToLibrary?.(doc.doc_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save to Legal Library.");
    } finally {
      setSaving(false);
    }
  };

  const handleAddToCase = async () => {
    if (!doc || !activeCaseId || addingToCase || addedToCase) return;
    setAddingToCase(true);
    try {
      await addDocumentToCase(doc.doc_id, activeCaseId);
      setAddedToCase(true);
      onAddedToCase?.(doc.doc_id, activeCaseId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add document to case.");
    } finally {
      setAddingToCase(false);
    }
  };

  const handleDownloadOriginal = () => {
    if (!fileBlobUrl || !doc) return;
    const a = globalThis.document.createElement("a");
    a.href = fileBlobUrl;
    a.download = `${doc.doc_id}${doc.mime_type?.includes("pdf") ? ".pdf" : ".html"}`;
    a.click();
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!doc || !question.trim() || asking) return;
    const q = question.trim();
    setAsking(true);
    setQaError(null);
    try {
      const res = await askLibraryDocumentQuestion(doc.doc_id, q, doc.language === "hi" ? "hi" : "en");
      setQaHistory((prev) => [...prev, { q, res }]);
      setQuestion("");
    } catch (err) {
      setQaError(err instanceof Error ? err.message : "Question failed.");
    } finally {
      setAsking(false);
    }
  };

  const classInfo = CLASS_BADGE[doc?.source_classification || "UNVERIFIED"] || CLASS_BADGE.UNVERIFIED;
  const statusInfo = STATUS_BADGE[doc?.retrieval_status || "DISCOVERED"] || STATUS_BADGE.DISCOVERED;
  const currentTextPage = pages[textPageIndex] || pages[0];

  return (
    <div className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-950/65 p-2 sm:p-4">
      <div
        className={cn(
          "lc-dialog flex flex-col overflow-hidden rounded-xl border border-line bg-paper shadow-2xl transition-[width,height] duration-200",
          fullscreen ? "h-full w-full rounded-none" : "h-[92dvh] w-full max-w-6xl"
        )}
      >
        {/* Header */}
        <header className="border-b border-line bg-ivory px-4 py-3 sm:px-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className={cn("rounded-full border px-2.5 py-0.5 text-[11px] font-semibold", classInfo.cls)}>
                  {classInfo.label}
                </span>
                <span className={cn("rounded-full px-2.5 py-0.5 text-[11px] font-semibold", statusInfo.cls)}>
                  {statusInfo.label}
                </span>
                {doc?.page_count ? (
                  <span className="text-[11px] font-medium text-muted">{doc.page_count} pages</span>
                ) : null}
                {doc?.ocr_used && (
                  <span className="rounded bg-purple-100 px-2 py-0.5 text-[10.5px] font-semibold text-purple-900">
                    OCR Applied
                  </span>
                )}
              </div>
              <h2 className="mt-1.5 font-serif text-lg font-bold text-ink sm:text-xl">
                {doc?.title || "Loading legal document…"}
              </h2>
              {doc && (
                <p className="mt-0.5 text-xs text-muted">
                  {[doc.court, doc.case_number || doc.citation, doc.judgment_date, doc.bench]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {doc && (
                <>
                  <button
                    type="button"
                    onClick={() => void handleCopyCitation()}
                    className="inline-flex items-center gap-1 rounded border border-line bg-paper px-2.5 py-1.5 text-xs font-medium text-ink hover:border-brass"
                  >
                    {copiedCitation ? <Check className="h-3.5 w-3.5 text-emerald-700" /> : <Copy className="h-3.5 w-3.5" />}
                    {copiedCitation ? "Copied" : "Copy citation"}
                  </button>
                  <button
                    type="button"
                    disabled={saving || saved}
                    aria-busy={saving || undefined}
                    data-loop-loader={saving ? "true" : undefined}
                    onClick={() => void handleSaveToLibrary()}
                    className={cn(
                      "inline-flex items-center gap-1 rounded border px-2.5 py-1.5 text-xs font-semibold",
                      saved
                        ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                        : "border-brass bg-brass/10 text-walnut hover:bg-brass/20"
                    )}
                  >
                    {saved ? <BookmarkCheck className="h-3.5 w-3.5" /> : <BookmarkPlus className="h-3.5 w-3.5" />}
                    {saved ? "Saved in Library" : saving ? "Saving…" : "Save to Legal Library"}
                  </button>
                  {activeCaseId && doc.has_readable_document && (
                    <button
                      type="button"
                      disabled={addingToCase || addedToCase}
                      aria-busy={addingToCase || undefined}
                      data-loop-loader={addingToCase ? "true" : undefined}
                      onClick={() => void handleAddToCase()}
                      className={cn(
                        "inline-flex items-center gap-1 rounded border px-2.5 py-1.5 text-xs font-semibold",
                        addedToCase
                          ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                          : "border-navy/30 bg-navy/10 text-navy hover:bg-navy/20"
                      )}
                    >
                      {addedToCase ? <Check className="h-3.5 w-3.5" /> : <FolderPlus className="h-3.5 w-3.5" />}
                      {addedToCase ? "Added to Case" : addingToCase ? "Adding…" : "Add to Case"}
                    </button>
                  )}
                  {fileBlobUrl && (
                    <button
                      type="button"
                      onClick={handleDownloadOriginal}
                      className="inline-flex items-center gap-1 rounded border border-line bg-paper px-2.5 py-1.5 text-xs font-medium text-ink hover:border-brass"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </button>
                  )}
                  {(doc.resolved_document_url || doc.original_url) && (
                    <a
                      href={doc.resolved_document_url || doc.original_url || "#"}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 rounded border border-line bg-paper px-2.5 py-1.5 text-xs font-medium text-navy hover:border-brass"
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                      Source URL
                    </a>
                  )}
                </>
              )}
              <button
                type="button"
                onClick={() => setFullscreen((f) => !f)}
                aria-label="Toggle fullscreen"
                className="rounded border border-line bg-paper p-1.5 text-ink hover:border-brass"
              >
                {fullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
              </button>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close reader"
                className="rounded border border-line bg-paper p-1.5 text-ink hover:border-brass"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Sub-toolbar: tabs & view mode */}
          {doc && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line/70 pt-2.5">
              <div className="flex items-center gap-1.5">
                {([
                  ["document", "Document Reader", FileText],
                  ["summary", "Legal Summary", Sparkles],
                  ["qa", "Ask About Judgment", Scale],
                ] as const).map(([id, label, Icon]) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setActiveTab(id)}
                    className={cn(
                      "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition",
                      activeTab === id ? "bg-navy text-ivory" : "border border-line bg-paper text-ink hover:border-brass"
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {label}
                  </button>
                ))}
              </div>

              {activeTab === "document" && (
                <div className="flex flex-wrap items-center gap-2">
                  <div className="flex items-center rounded border border-line bg-paper p-0.5 text-xs">
                    {fileBlobUrl && doc.mime_type?.includes("pdf") && (
                      <button
                        type="button"
                        onClick={() => setViewMode("pdf")}
                        className={cn("rounded px-2 py-1 font-medium", viewMode === "pdf" ? "bg-courtroom text-ivory" : "text-ink")}
                      >
                        Original PDF
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setViewMode("text")}
                      className={cn("rounded px-2 py-1 font-medium", viewMode === "text" ? "bg-courtroom text-ivory" : "text-ink")}
                    >
                      Original Text
                    </button>
                  </div>

                  <div className="flex items-center gap-1 rounded border border-line bg-paper px-2 py-1">
                    <Search className="h-3.5 w-3.5 text-muted" />
                    <input
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Find in document…"
                      className="w-36 bg-transparent text-xs text-ink outline-none"
                    />
                    {searchQuery && (
                      <span className="text-[10.5px] text-muted">{matchingPageIndices.length}p</span>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}
        </header>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6">
          {loading && <LoadingState label="Loading official document and metadata" compact />}
          {error && (
            <div role="alert" className="rounded border border-rose-300 bg-rose-50 p-4 text-sm text-rose-900">
              {error}
            </div>
          )}

          {doc && !loading && activeTab === "document" && (
            <>
              {doc.availability_message && doc.retrieval_status !== "VERIFIED" && (
                <div className="mb-4 flex items-start gap-2 rounded border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                  <div>
                    <p className="font-semibold">{doc.availability_message}</p>
                    {doc.processing_errors && doc.processing_errors.length > 0 && (
                      <p className="mt-0.5 text-amber-800">{doc.processing_errors.join(" ")}</p>
                    )}
                  </div>
                </div>
              )}

              {viewMode === "pdf" && fileBlobUrl ? (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded border border-line bg-ivory px-3 py-2 text-xs">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={pdfPage <= 1}
                        onClick={() => setPdfPage((p) => Math.max(1, p - 1))}
                        className="rounded border border-line bg-paper p-1 disabled:opacity-40"
                      >
                        <ChevronLeft className="h-4 w-4" />
                      </button>
                      <span>
                        Page <strong>{pdfPage}</strong> of <strong>{pdfTotalPages || doc.page_count || "?"}</strong>
                      </span>
                      <button
                        type="button"
                        disabled={pdfTotalPages > 0 && pdfPage >= pdfTotalPages}
                        onClick={() => setPdfPage((p) => Math.min(pdfTotalPages || p + 1, p + 1))}
                        className="rounded border border-line bg-paper p-1 disabled:opacity-40"
                      >
                        <ChevronRight className="h-4 w-4" />
                      </button>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => setZoom((z) => Math.max(0.6, +(z - 0.2).toFixed(2)))}
                        className="rounded border border-line bg-paper p-1"
                        title="Zoom out"
                      >
                        <ZoomOut className="h-4 w-4" />
                      </button>
                      <span className="w-12 text-center">{Math.round(zoom * 100)}%</span>
                      <button
                        type="button"
                        onClick={() => setZoom((z) => Math.min(2.5, +(z + 0.2).toFixed(2)))}
                        className="rounded border border-line bg-paper p-1"
                        title="Zoom in"
                      >
                        <ZoomIn className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                  {pdfError ? (
                    fallbackPageImgUrl ? (
                      <div className="flex justify-center overflow-auto rounded border border-line bg-slate-200/70 p-4">
                        <img
                          src={fallbackPageImgUrl}
                          alt={`${doc.title} page ${pdfPage}`}
                          style={{ transform: `scale(${zoom / 1.25})`, transformOrigin: "top center" }}
                          className="max-w-full bg-white shadow-lg"
                        />
                      </div>
                    ) : (
                      <iframe
                        src={fileBlobUrl}
                        title={doc.title}
                        className="h-[68vh] w-full rounded border border-line bg-white"
                      />
                    )
                  ) : (
                    <div className="relative flex min-h-[420px] justify-center overflow-auto rounded border border-line bg-slate-200/70 p-4">
                      {pdfRendering && (
                        <div className="absolute inset-0 flex items-center justify-center bg-white/60 text-xs font-medium text-muted">
                          Rendering PDF page {pdfPage}…
                        </div>
                      )}
                      <canvas ref={canvasRef} className="bg-white shadow-lg" />
                    </div>
                  )}
                </div>
              ) : pages.length > 0 ? (
                <div className="space-y-4">
                  <div className="mx-auto flex max-w-4xl items-center justify-between rounded border border-emerald-200 bg-emerald-50/70 px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-emerald-900">
                    <span>Original Extracted Source Text (Verbatim)</span>
                    {doc.extraction_method && <span>Method: {doc.extraction_method}</span>}
                  </div>
                  {pages.length > 1 && (
                    <div className="mx-auto flex max-w-4xl items-center justify-between rounded border border-line bg-ivory px-3 py-2 text-xs">
                      <button
                        type="button"
                        disabled={textPageIndex <= 0}
                        onClick={() => setTextPageIndex((i) => Math.max(0, i - 1))}
                        className="inline-flex items-center gap-1 rounded border border-line bg-paper px-2 py-1 disabled:opacity-40"
                      >
                        <ChevronLeft className="h-3.5 w-3.5" /> Prev page
                      </button>
                      <span>
                        Section / Page <strong>{currentTextPage?.page_number ?? 1}</strong> of <strong>{pages.length}</strong>
                      </span>
                      <button
                        type="button"
                        disabled={textPageIndex >= pages.length - 1}
                        onClick={() => setTextPageIndex((i) => Math.min(pages.length - 1, i + 1))}
                        className="inline-flex items-center gap-1 rounded border border-line bg-paper px-2 py-1 disabled:opacity-40"
                      >
                        Next page <ChevronRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  )}
                  <article className="mx-auto max-w-4xl whitespace-pre-wrap rounded border border-line bg-white p-6 font-serif text-[15.5px] leading-relaxed text-ink shadow-sm">
                    {currentTextPage?.text || doc.full_text}
                  </article>
                </div>
              ) : (
                <div className="mx-auto max-w-3xl space-y-3 rounded border border-line bg-ivory p-6 text-sm">
                  <p className="font-semibold text-ink">
                    Original document content is not available from the connected source.
                  </p>
                  <p className="text-xs text-muted">
                    Only structured metadata was returned for this record. Open <strong>Source URL</strong> above to inspect the original website directly.
                  </p>
                </div>
              )}
            </>
          )}

          {doc && !loading && activeTab === "summary" && (
            <div className="mx-auto max-w-3xl space-y-4">
              {summarizing && <p className="text-sm text-muted">Generating grounded legal summary from extracted text…</p>}
              {summaryError && (
                <div className="flex items-center justify-between gap-3 rounded border border-rose-300 bg-rose-50 p-4 text-sm text-rose-900">
                  <span>{summaryError}</span>
                  <button
                    type="button"
                    onClick={() => {
                      setSummaryError(null);
                      void runSummary();
                    }}
                    className="shrink-0 rounded border border-rose-300 bg-white px-3 py-1 text-xs font-semibold text-rose-900 hover:bg-rose-100"
                  >
                    Retry
                  </button>
                </div>
              )}
              {summary && (
                <div className="rounded border border-line bg-white p-6 font-serif text-[15px] leading-relaxed text-ink whitespace-pre-wrap shadow-sm">
                  {summary}
                </div>
              )}
            </div>
          )}

          {doc && !loading && activeTab === "qa" && (
            <div className="mx-auto max-w-3xl space-y-4">
              <form onSubmit={(e) => void handleAsk(e)} className="flex gap-2">
                <input
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask a question grounded in this judgment (e.g., What did the Court hold on Section 41A?)…"
                  className="flex-1 rounded border border-line bg-white px-3 py-2 text-sm text-ink outline-none focus:border-navy"
                />
                <button
                  type="submit"
                  disabled={asking || !question.trim()}
                  aria-busy={asking || undefined}
                  data-loop-loader={asking ? "true" : undefined}
                  className="inline-flex items-center gap-1.5 rounded bg-navy px-4 py-2 text-sm font-semibold text-ivory disabled:opacity-50"
                >
                  <Send className="h-3.5 w-3.5" />
                  {asking ? <WorkingIndicator label="Analyzing document" size="xs" /> : "Ask"}
                </button>
              </form>
              {qaError && <div className="rounded border border-rose-300 bg-rose-50 p-3 text-sm text-rose-900">{qaError}</div>}
              {qaHistory.length === 0 && (
                <p className="text-xs text-muted">
                  Answers use Qdrant semantic search, BM25 keyword retrieval, Neo4j graph context, and Gemini grounded strictly in this document with page citations.
                </p>
              )}
              {qaHistory.map((item, idx) => (
                <div key={idx} className="space-y-3 rounded border border-line bg-white p-4 shadow-sm">
                  <p className="text-xs font-semibold uppercase tracking-wider text-walnut">Q: {item.q}</p>
                  <div className="font-serif text-[15px] leading-relaxed text-ink">
                    <SafeMarkdown markdown={item.res.answer} citations={item.res.citations.map((citation, citationIndex) => ({ id: citation.doc_id, label: String(citationIndex + 1), documentName: citation.document, page: citation.page_number, excerpt: citation.passage, url: citation.citation_link }))} />
                  </div>
                  {item.res.citations.length > 0 && (
                    <div className="space-y-1.5 border-t border-line pt-2">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">Supporting Passages</p>
                      {item.res.citations.map((c, ci) => (
                        <div key={ci} className="rounded bg-ivory/70 p-2 text-xs text-ink/90">
                          <span className="font-semibold text-navy">Page {c.page_number}</span>
                          <span className="ml-2 text-[10.5px] text-muted">({c.method})</span>
                          <p className="mt-1 italic">“{c.passage}”</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
