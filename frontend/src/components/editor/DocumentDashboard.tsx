import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  BookTemplate,
  Calendar,
  Copy,
  Download,
  Edit3,
  FilePlus2,
  FileText,
  FolderOpen,
  MoreVertical,
  Search,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import {
  DOCUMENT_TYPE_LABELS,
  legalEditorApi,
  type LegalDocumentSummary,
} from "@/api/legalEditor";
import type { CaseSummary } from "@/api/types";
import { describeError } from "@/api/client";
import { LEGAL_DRAFT_TEMPLATES } from "@/utils/legalDraftTemplates";
import { formatDate } from "@/utils/format";
import { LoadingState } from "@/components/ui/States";
import { useLanguage } from "@/services/preferences";

interface DocumentDashboardProps {
  mode: "recent" | "all";
  caseId?: string;
  cases: CaseSummary[];
  initialDraftText?: string;
  onModeChange: (mode: "recent" | "all") => void;
  onOpenDocument: (documentId: string) => void;
}

export const DocumentDashboard: React.FC<DocumentDashboardProps> = ({
  mode,
  caseId,
  cases,
  initialDraftText,
  onModeChange,
  onOpenDocument,
}) => {
  const [appLang] = useLanguage();
  const hindi = appLang === "hi";
  const [templateLang, setTemplateLang] = useState<"en" | "hi">(hindi ? "hi" : "en");
  const [items, setItems] = useState<LegalDocumentSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<"recent_modified" | "recent_created" | "recent_opened" | "alphabetical">(
    mode === "recent" ? "recent_opened" : "recent_modified"
  );
  const [docTypeFilter, setDocTypeFilter] = useState("all");

  // Create modal state
  const [showCreateModal, setShowCreateModal] = useState(Boolean(initialDraftText));
  const [newTitle, setNewTitle] = useState("Untitled Document");
  const [newDocType, setNewDocType] = useState("blank");
  const [newCaseId, setNewCaseId] = useState(caseId || "");
  const [pendingTemplateText, setPendingTemplateText] = useState(initialDraftText || "");
  const [creating, setCreating] = useState(false);
  const [showTemplatesDrawer, setShowTemplatesDrawer] = useState(false);

  // Card action menus & dialogs
  const [menuDocId, setMenuDocId] = useState<string | null>(null);
  const [renameTarget, setRenameTarget] = useState<LegalDocumentSummary | null>(null);
  const [renameTitle, setRenameTitle] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<LegalDocumentSummary | null>(null);
  const [busyAction, setBusyAction] = useState(false);

  useEffect(() => {
    setPage(1);
    setSort(mode === "recent" ? "recent_opened" : "recent_modified");
  }, [mode, caseId]);

  useEffect(() => {
    if (caseId !== undefined) setNewCaseId(caseId);
  }, [caseId]);

  const loadDocuments = useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const fn = mode === "recent" ? legalEditorApi.listRecentDocuments : legalEditorApi.listDocuments;
      const res = await fn({
        q: search.trim() || undefined,
        documentType: docTypeFilter !== "all" ? docTypeFilter : undefined,
        caseId: caseId || undefined,
        sort,
        page,
        pageSize: mode === "recent" ? 12 : 20,
        signal,
      });
      if (!signal?.aborted) {
        setItems(res.items);
        setTotal(res.total);
        setTotalPages(res.totalPages);
      }
    } catch (err: any) {
      if (err?.name !== "AbortError") {
        setError(describeError(err, "documents").detail);
      }
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, [mode, search, docTypeFilter, caseId, sort, page]);

  useEffect(() => {
    const controller = new AbortController();
    const t = window.setTimeout(() => void loadDocuments(controller.signal), 180);
    return () => {
      window.clearTimeout(t);
      controller.abort();
    };
  }, [loadDocuments]);

  useEffect(() => {
    if (!menuDocId) return;
    const close = () => setMenuDocId(null);
    window.addEventListener("click", close);
    return () => window.removeEventListener("click", close);
  }, [menuDocId]);

  const handleCreateDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    if (creating) return;
    setCreating(true);
    setError(null);
    try {
      const text = pendingTemplateText.trim();
      const editorJson = text
        ? {
            type: "doc",
            content: text.split(/\n{2,}/).map((para) => ({
              type: "paragraph",
              content: [{ type: "text", text: para.replace(/\n/g, " ") }],
            })),
          }
        : { type: "doc", content: [{ type: "paragraph" }] };

      const created = await legalEditorApi.createDocument({
        title: newTitle.trim() || "Untitled Document",
        documentType: newDocType,
        caseId: newCaseId || null,
        content: text,
        editorJson,
      });
      setShowCreateModal(false);
      setPendingTemplateText("");
      onOpenDocument(created.id);
    } catch (err) {
      setError(describeError(err, "new document").detail);
    } finally {
      setCreating(false);
    }
  };

  const handleRenameSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!renameTarget || busyAction) return;
    setBusyAction(true);
    try {
      await legalEditorApi.updateDocument(renameTarget.id, {
        title: renameTitle.trim() || "Untitled Document",
      });
      setRenameTarget(null);
      await loadDocuments();
    } catch (err) {
      setError(describeError(err, "rename document").detail);
    } finally {
      setBusyAction(false);
    }
  };

  const handleDuplicate = async (doc: LegalDocumentSummary) => {
    setMenuDocId(null);
    try {
      await legalEditorApi.duplicateDocument(doc.id);
      await loadDocuments();
    } catch (err) {
      setError(describeError(err, "duplicate document").detail);
    }
  };

  const handleExport = async (doc: LegalDocumentSummary, format: "docx" | "pdf") => {
    setMenuDocId(null);
    try {
      const { blob, filename } = await legalEditorApi.exportDocument(doc.id, format);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(describeError(err, "export document").detail);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget || busyAction) return;
    setBusyAction(true);
    try {
      await legalEditorApi.deleteDocument(deleteTarget.id);
      setDeleteTarget(null);
      await loadDocuments();
    } catch (err) {
      setError(describeError(err, "delete document").detail);
    } finally {
      setBusyAction(false);
    }
  };

  const availableTypes = useMemo(() => Object.entries(DOCUMENT_TYPE_LABELS), []);

  return (
    <div className="mx-auto max-w-6xl px-5 py-8 sm:px-8">
      {/* Header & View Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-5">
        <div>
          <p className="eyebrow">Legal Drafting Workspace</p>
          <h1 className="font-serif text-2xl font-semibold text-ink sm:text-3xl">
            {mode === "recent" ? "Legal Editor" : "All Documents"}
          </h1>
          <p className="mt-1 text-xs text-muted">
            Create, format, paginate, and export court-ready legal documents with optional case grounding.
          </p>
        </div>

        <div className="flex items-center gap-2 rounded-lg border border-line bg-ivory p-1">
          <button
            type="button"
            onClick={() => onModeChange("recent")}
            className={`rounded-md px-3.5 py-1.5 text-xs font-semibold transition ${
              mode === "recent" ? "bg-paper text-ink shadow-xs" : "text-muted hover:text-ink"
            }`}
          >
            Recent Documents
          </button>
          <button
            type="button"
            onClick={() => onModeChange("all")}
            className={`rounded-md px-3.5 py-1.5 text-xs font-semibold transition ${
              mode === "all" ? "bg-paper text-ink shadow-xs" : "text-muted hover:text-ink"
            }`}
          >
            All Documents ({total})
          </button>
        </div>
      </div>

      {/* Create New Document Section */}
      {mode === "recent" && (
        <section aria-label="Create new document" className="mt-6">
          <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted">Start a New Document</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <button
              type="button"
              onClick={() => {
                setNewTitle("Untitled Document");
                setNewDocType("blank");
                setPendingTemplateText("");
                setShowCreateModal(true);
              }}
              className="group flex flex-col items-start justify-between rounded-xl border-2 border-dashed border-brass/50 bg-paper p-5 text-left shadow-paper transition hover:border-courtroom hover:bg-ivory/40"
            >
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-copper-soft text-courtroom transition group-hover:bg-courtroom group-hover:text-white">
                <FilePlus2 className="h-6 w-6" />
              </div>
              <div className="mt-4">
                <h3 className="font-serif text-lg font-semibold text-ink">Blank Document</h3>
                <p className="mt-1 text-xs text-muted">Start with a new legal document.</p>
              </div>
            </button>

            <button
              type="button"
              onClick={() => setShowTemplatesDrawer((prev) => !prev)}
              className="group flex flex-col items-start justify-between rounded-xl border border-line bg-paper p-5 text-left shadow-paper transition hover:border-brass hover:bg-ivory/40"
            >
              <div className="flex h-12 w-12 items-center justify-center rounded-lg bg-ivory text-brass">
                <BookTemplate className="h-6 w-6" />
              </div>
              <div className="mt-4">
                <h3 className="font-serif text-lg font-semibold text-ink">
                  {hindi ? "भारतीय विधिक टेम्पलेट्स" : "Indian Legal Templates"}
                </h3>
                <p className="mt-1 text-xs text-muted">
                  {hindi
                    ? `${LEGAL_DRAFT_TEMPLATES.length} BNSS/BNS/CPC प्रारूपों से शुरुआत करें।`
                    : `Start from ${LEGAL_DRAFT_TEMPLATES.length} BNSS/BNS/CPC prescribed drafts.`}
                </p>
              </div>
            </button>
          </div>

          {showTemplatesDrawer && (
            <div className="mt-4 rounded-xl border border-line bg-paper p-4 shadow-paper">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-ink">
                  {hindi ? "विधिक ड्राफ्ट टेम्पलेट चुनें" : "Select a Legal Draft Template"}
                </span>
                <div className="flex items-center gap-2">
                  <div className="inline-flex rounded border border-line bg-white p-0.5 text-[11px]">
                    <button
                      type="button"
                      onClick={() => setTemplateLang("en")}
                      className={`rounded px-2 py-0.5 font-semibold ${templateLang === "en" ? "bg-walnut text-white" : "text-muted"}`}
                    >
                      English
                    </button>
                    <button
                      type="button"
                      onClick={() => setTemplateLang("hi")}
                      className={`rounded px-2 py-0.5 font-semibold ${templateLang === "hi" ? "bg-walnut text-white" : "text-muted"}`}
                    >
                      हिन्दी
                    </button>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowTemplatesDrawer(false)}
                    className="rounded p-1 text-muted hover:bg-ivory"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              </div>
              <div className="grid max-h-64 grid-cols-1 gap-2 overflow-y-auto sm:grid-cols-2 lg:grid-cols-3">
                {LEGAL_DRAFT_TEMPLATES.slice(0, 12).map((tpl) => (
                  <button
                    key={tpl.id}
                    type="button"
                    onClick={() => {
                      const generated = tpl.generateDraft({}, templateLang);
                      const chosenTitle = templateLang === "hi" ? tpl.titleHi : tpl.titleEn;
                      setNewTitle(chosenTitle.split("(")[0].trim());
                      setNewDocType(tpl.id);
                      setPendingTemplateText(generated);
                      setShowTemplatesDrawer(false);
                      setShowCreateModal(true);
                    }}
                    className="rounded-lg border border-line bg-ivory/40 p-3 text-left transition hover:border-brass hover:bg-white"
                  >
                    <p className="text-xs font-semibold text-ink line-clamp-1">
                      {templateLang === "hi" ? tpl.titleHi : tpl.titleEn}
                    </p>
                    <p className="mt-0.5 text-[11px] text-muted">{tpl.actReference}</p>
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {/* Search, Sort & Filter Toolbar */}
      <section className="mt-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-serif text-xl font-semibold text-ink">
            {mode === "recent" ? "Recent Documents" : "Complete Document History"}
          </h2>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted" />
              <input
                type="search"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search documents by name..."
                aria-label="Search documents by name"
                className="w-56 rounded-lg border border-line bg-paper py-1.5 pl-8 pr-3 text-xs text-ink outline-none focus:border-brass"
              />
            </div>
            <select
              aria-label="Filter by document type"
              value={docTypeFilter}
              onChange={(e) => {
                setDocTypeFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-line bg-paper px-2.5 py-1.5 text-xs text-ink"
            >
              <option value="all">All Types</option>
              {availableTypes.map(([k, label]) => (
                <option key={k} value={k}>
                  {label}
                </option>
              ))}
            </select>
            <select
              aria-label="Sort documents"
              value={sort}
              onChange={(e) => setSort(e.target.value as any)}
              className="rounded-lg border border-line bg-paper px-2.5 py-1.5 text-xs text-ink"
            >
              <option value="recent_opened">Recently Opened</option>
              <option value="recent_modified">Recently Modified</option>
              <option value="recent_created">Recently Created</option>
              <option value="alphabetical">Alphabetical (A–Z)</option>
            </select>
          </div>
        </div>

        {error && (
          <div role="alert" className="mt-4 rounded-lg border border-danger/30 bg-danger-soft px-4 py-3 text-xs text-danger">
            {error}
          </div>
        )}

        {loading ? (
          <LoadingState label="Loading legal documents" compact className="mt-6" />
        ) : items.length === 0 ? (
          <div className="mt-6 rounded-xl border border-dashed border-line bg-paper px-6 py-12 text-center">
            <FileText className="mx-auto h-10 w-10 text-brass/60" />
            <h3 className="mt-3 font-serif text-lg font-semibold text-ink">No documents found</h3>
            <p className="mx-auto mt-1 max-w-md text-xs text-muted">
              {search || docTypeFilter !== "all"
                ? "Try clearing your search or document type filter."
                : "Click Blank Document above to create and persist your first legal document."}
            </p>
          </div>
        ) : (
          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((doc) => (
              <div
                key={doc.id}
                className="group relative flex flex-col justify-between rounded-xl border border-line bg-paper p-4 shadow-paper transition hover:border-brass"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => onOpenDocument(doc.id)}
                      className="flex-1 text-left"
                    >
                      <h3 className="font-serif text-base font-semibold text-ink group-hover:text-courtroom line-clamp-1">
                        {doc.title}
                      </h3>
                    </button>
                    <div className="relative">
                      <button
                        type="button"
                        aria-label={`Actions for ${doc.title}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          setMenuDocId(menuDocId === doc.id ? null : doc.id);
                        }}
                        className="rounded p-1 text-muted hover:bg-ivory hover:text-ink"
                      >
                        <MoreVertical className="h-4 w-4" />
                      </button>

                      {menuDocId === doc.id && (
                        <div
                          onClick={(e) => e.stopPropagation()}
                          className="absolute right-0 top-full z-30 mt-1 w-44 rounded-lg border border-line bg-paper p-1 shadow-paper-lg text-xs"
                        >
                          <button
                            type="button"
                            onClick={() => {
                              setMenuDocId(null);
                              onOpenDocument(doc.id);
                            }}
                            className="flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-ink hover:bg-ivory"
                          >
                            <FileText className="h-3.5 w-3.5" /> Open
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setMenuDocId(null);
                              setRenameTarget(doc);
                              setRenameTitle(doc.title);
                            }}
                            className="flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-ink hover:bg-ivory"
                          >
                            <Edit3 className="h-3.5 w-3.5" /> Rename
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleDuplicate(doc)}
                            className="flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-ink hover:bg-ivory"
                          >
                            <Copy className="h-3.5 w-3.5" /> Duplicate
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleExport(doc, "docx")}
                            className="flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-ink hover:bg-ivory"
                          >
                            <Download className="h-3.5 w-3.5" /> Export DOCX
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleExport(doc, "pdf")}
                            className="flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-ink hover:bg-ivory"
                          >
                            <Download className="h-3.5 w-3.5" /> Export PDF
                          </button>
                          {doc.accessRole === "OWNER" && (
                            <button
                              type="button"
                              onClick={() => {
                                setMenuDocId(null);
                                setDeleteTarget(doc);
                              }}
                              className="flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-danger hover:bg-danger-soft"
                            >
                              <Trash2 className="h-3.5 w-3.5" /> Delete
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px]">
                    <span className="rounded bg-ivory px-2 py-0.5 font-medium text-ink">
                      {DOCUMENT_TYPE_LABELS[doc.documentType] || doc.documentType}
                    </span>
                    <span className="rounded bg-success-soft px-2 py-0.5 font-medium text-success">
                      {doc.lastSavedStatus}
                    </span>
                    <span className="text-muted">
                      {doc.pageCount} {doc.pageCount === 1 ? "page" : "pages"}
                    </span>
                  </div>

                  <button
                    type="button"
                    onClick={() => onOpenDocument(doc.id)}
                    className="mt-2.5 block w-full text-left"
                  >
                    <p className="line-clamp-3 min-h-[3.2rem] text-xs leading-relaxed text-muted">
                      {doc.preview || "Blank legal document — click to start drafting."}
                    </p>
                  </button>
                </div>

                <div className="mt-3 border-t border-line-soft pt-2.5 text-[11px] text-muted">
                  {doc.caseTitle && (
                    <p className="mb-1 flex items-center gap-1 font-medium text-courtroom truncate">
                      <FolderOpen className="h-3 w-3 shrink-0" />
                      {doc.caseTitle}
                    </p>
                  )}
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1" title={`Created ${formatDate(doc.createdAt, { time: true })}`}>
                      <Calendar className="h-3 w-3" />
                      Modified {formatDate(doc.updatedAt, { time: true })}
                    </span>
                  </div>
                  <p className="mt-0.5 text-[10px] text-muted/80">Created {formatDate(doc.createdAt, { time: true })}</p>
                </div>
              </div>
            ))}
          </div>
        )}

        {totalPages > 1 && (
          <div className="mt-6 flex items-center justify-between text-xs text-muted">
            <span>
              Page {page} of {totalPages} ({total} documents)
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded border border-line bg-paper px-3 py-1.5 font-medium text-ink disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                className="rounded border border-line bg-paper px-3 py-1.5 font-medium text-ink disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Create Document Name Modal */}
      {showCreateModal && (
        <div role="dialog" aria-modal="true" aria-labelledby="create-doc-title" className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
          <form onSubmit={handleCreateDocument} className="lc-dialog w-full max-w-md rounded-xl border border-line bg-paper p-6 shadow-paper-lg">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h3 id="create-doc-title" className="flex items-center gap-2 font-serif text-lg font-semibold text-ink">
                <Sparkles className="h-4 w-4 text-brass" />
                Name Your Document
              </h3>
              <button type="button" onClick={() => setShowCreateModal(false)} aria-label="Close" className="rounded p-1 text-muted hover:bg-ivory">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-3 text-xs">
              <div>
                <label htmlFor="new-doc-name" className="mb-1 block font-semibold text-ink">
                  Document Name
                </label>
                <input
                  id="new-doc-name"
                  type="text"
                  autoFocus
                  required
                  maxLength={255}
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  className="w-full rounded-lg border border-line bg-white px-3 py-2 text-sm text-ink outline-none focus:border-courtroom"
                />
              </div>

              <div>
                <label htmlFor="new-doc-type" className="mb-1 block font-semibold text-ink">
                  Document Type
                </label>
                <select
                  id="new-doc-type"
                  value={newDocType}
                  onChange={(e) => setNewDocType(e.target.value)}
                  className="w-full rounded-lg border border-line bg-white px-3 py-2 text-ink"
                >
                  {availableTypes.map(([k, label]) => (
                    <option key={k} value={k}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="new-doc-case" className="mb-1 block font-semibold text-ink">
                  Associate with Case (Optional)
                </label>
                <select
                  id="new-doc-case"
                  value={newCaseId}
                  onChange={(e) => setNewCaseId(e.target.value)}
                  className="w-full rounded-lg border border-line bg-white px-3 py-2 text-ink"
                >
                  <option value="">No associated case (Standalone document)</option>
                  {cases.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.title}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="mt-6 flex justify-end gap-2 border-t border-line pt-4">
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="rounded-lg border border-line bg-white px-4 py-2 text-xs font-semibold text-ink hover:bg-ivory"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={creating}
                aria-busy={creating || undefined}
                data-loop-loader={creating ? "true" : undefined}
                className="rounded-lg bg-courtroom px-4 py-2 text-xs font-semibold text-white hover:bg-courtroom-deep disabled:opacity-50"
              >
                {creating ? "Creating..." : "Create & Open"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Rename Modal */}
      {renameTarget && (
        <div role="dialog" aria-modal="true" aria-labelledby="rename-doc-title" className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
          <form onSubmit={handleRenameSubmit} className="lc-dialog w-full max-w-sm rounded-xl border border-line bg-paper p-5 shadow-paper-lg">
            <h3 id="rename-doc-title" className="font-serif text-lg font-semibold text-ink">Rename Document</h3>
            <input
              type="text"
              autoFocus
              required
              maxLength={255}
              value={renameTitle}
              onChange={(e) => setRenameTitle(e.target.value)}
              className="mt-3 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm text-ink outline-none focus:border-courtroom"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button type="button" onClick={() => setRenameTarget(null)} className="rounded border border-line px-3 py-1.5 text-xs font-semibold">
                Cancel
              </button>
              <button type="submit" disabled={busyAction} aria-busy={busyAction || undefined} data-loop-loader={busyAction ? "true" : undefined} className="rounded bg-courtroom px-3.5 py-1.5 text-xs font-semibold text-white">
                {busyAction ? "Saving..." : "Rename"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div role="dialog" aria-modal="true" aria-labelledby="delete-doc-title" className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
          <div className="lc-dialog w-full max-w-sm rounded-xl border border-line bg-paper p-5 shadow-paper-lg">
            <h3 id="delete-doc-title" className="font-serif text-lg font-semibold text-ink">Delete Document?</h3>
            <p className="mt-2 text-xs text-muted">
              Are you sure you want to delete <strong>{deleteTarget.title}</strong>? It will be removed from your active workspace.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button type="button" onClick={() => setDeleteTarget(null)} className="rounded border border-line px-3 py-1.5 text-xs font-semibold">
                Cancel
              </button>
              <button type="button" disabled={busyAction} aria-busy={busyAction || undefined} data-loop-loader={busyAction ? "true" : undefined} onClick={() => void handleConfirmDelete()} className="rounded bg-danger px-3.5 py-1.5 text-xs font-semibold text-white">
                {busyAction ? "Deleting..." : "Delete Document"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
