import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { EditorContent, useEditor } from "@tiptap/react";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Check,
  CheckCircle2,
  CloudOff,
  Copy,
  Download,
  Flag,
  FolderOpen,
  Loader2,
  MoreVertical,
  PanelRightClose,
  PanelRightOpen,
  PenTool,
  Printer,
  Redo2,
  RefreshCw,
  Save,
  Scale,
  Search,
  Sparkles,
  Trash2,
  Undo2,
  WifiOff,
  X,
} from "lucide-react";
import {
  DOCUMENT_TYPE_LABELS,
  clearRecoverySnapshot,
  legalEditorApi,
  loadRecoverySnapshot,
  saveRecoverySnapshot,
  type FooterConfig,
  type HeaderConfig,
  type LegalDocumentRecord,
  type PageSettings,
  type RecoverySnapshot,
} from "@/api/legalEditor";
import { casesApi } from "@/api/cases";
import { describeError } from "@/api/client";
import type { CaseDetail, CaseSummary } from "@/api/types";
import { tokenStorage } from "@/services/tokenStorage";
import { LegalLibraryRecommender } from "../legal/LegalLibraryRecommender";
import { LegalDocumentReaderDrawer, type ReadableLegalAuthority } from "../research/LegalDocumentReaderDrawer";
import { analyzePleadingDraft, STATUS_BADGES, type CitationAuditItem } from "./LegalEditorWorkspace";
import { buildLegalEditorExtensions } from "./extensions/LegalEditorExtensions";
import { formatPageNumber, resolvePageDimensionsPx } from "./legalTablePresets";
import { EditorToolbar } from "./EditorToolbar";
import { PageSetupModal } from "./PageSetupModal";
import { HeaderFooterModal } from "./HeaderFooterModal";
import { AIPreviewModal } from "./AIPreviewModal";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/+$/, "");

type SaveStatus = "saved" | "saving" | "unsaved" | "failed" | "offline" | "conflict";

const AI_WRITING_ACTIONS = [
  { id: "improve_legal_language", label: "Improve Legal Language" },
  { id: "rewrite_selection", label: "Rewrite Selected Text" },
  { id: "summarize_selection", label: "Summarize Selected Text" },
  { id: "explain_legal_terminology", label: "Explain Legal Terminology" },
  { id: "draft_clauses", label: "Draft Clauses" },
  { id: "suggest_headings", label: "Suggest Headings" },
  { id: "check_consistency", label: "Check Consistency" },
  { id: "identify_missing_sections", label: "Identify Missing Sections" },
  { id: "translate_bilingual", label: "Translate EN ↔ Hindi" },
  { id: "strengthen_with_precedent", label: "Strengthen with Precedent" },
  { id: "convert_to_grounds", label: "Convert to THAT Grounds" },
  { id: "audit_factual_consistency", label: "Audit Fact Consistency" },
] as const;

interface LegalDocumentEditorProps {
  documentId: string;
  cases: CaseSummary[];
  onBackToDashboard: () => void;
  onOpenDocument: (docId: string) => void;
}

export const LegalDocumentEditor: React.FC<LegalDocumentEditorProps> = ({
  documentId,
  cases,
  onBackToDashboard,
  onOpenDocument,
}) => {
  const [docRecord, setDocRecord] = useState<LegalDocumentRecord | null>(null);
  const [loadingDoc, setLoadingDoc] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [title, setTitle] = useState("Untitled Document");
  const [editingTitle, setEditingTitle] = useState(false);
  const [documentType, setDocumentType] = useState("blank");
  const [language, setLanguage] = useState<"en" | "hi" | "bilingual">("en");
  const [caseId, setCaseId] = useState<string | null>(null);
  const [linkedCaseDetail, setLinkedCaseDetail] = useState<CaseDetail | null>(null);

  const [pageSettings, setPageSettings] = useState<PageSettings | null>(null);
  const [headerConfig, setHeaderConfig] = useState<HeaderConfig | null>(null);
  const [footerConfig, setFooterConfig] = useState<FooterConfig | null>(null);
  const [pageCount, setPageCount] = useState(1);

  const [autosaveEnabled, setAutosaveEnabled] = useState(true);
  const [saveStatus, setSaveStatus] = useState<SaveStatus>("saved");
  const [saveErrorDetail, setSaveErrorDetail] = useState<string | null>(null);
  const [isDirty, setIsDirty] = useState(false);
  const [isOnline, setIsOnline] = useState(() => (typeof navigator !== "undefined" ? navigator.onLine : true));
  const [recoveryBanner, setRecoveryBanner] = useState<RecoverySnapshot | null>(null);

  const [actionMessage, setActionMessage] = useState<{ type: "info" | "warn" | "error"; text: string } | null>(null);
  const [zoom, setZoom] = useState(1);
  const [showRightSidebar, setShowRightSidebar] = useState(true);

  // Modals & Popovers
  const [showExportMenu, setShowExportMenu] = useState(false);
  const [showMoreMenu, setShowMoreMenu] = useState(false);
  const [showPageSetup, setShowPageSetup] = useState(false);
  const [headerFooterModal, setHeaderFooterModal] = useState<{ open: boolean; tab: "header" | "footer" | "pageNumbers" }>({
    open: false,
    tab: "header",
  });
  const [showDrawSignature, setShowDrawSignature] = useState(false);
  const [sigColor, setSigColor] = useState<"#0f172a" | "#1d4ed8">("#0f172a");
  const sigCanvasRef = useRef<HTMLCanvasElement>(null);
  const isDrawingSigRef = useRef(false);

  const [linkDialog, setLinkDialog] = useState<{ open: boolean; url: string }>({ open: false, url: "https://" });
  const [noteDialog, setNoteDialog] = useState<{ open: boolean; kind: "footnote" | "endnote"; content: string }>({
    open: false,
    kind: "footnote",
    content: "",
  });
  const [showFindReplace, setShowFindReplace] = useState(false);
  const [findTerm, setFindTerm] = useState("");
  const [replaceTerm, setReplaceTerm] = useState("");
  const [findMatchCount, setFindMatchCount] = useState<number | null>(null);

  // AI & Audit state
  const [aiBusy, setAiBusy] = useState(false);
  const [aiPrompt, setAiPrompt] = useState("");
  const [aiPreview, setAiPreview] = useState<{
    open: boolean;
    actionLabel: string;
    originalText: string;
    suggestedText: string;
    range: { from: number; to: number } | null;
  }>({ open: false, actionLabel: "", originalText: "", suggestedText: "", range: null });
  const [auditResults, setAuditResults] = useState<CitationAuditItem[]>([]);
  const [showAuditModal, setShowAuditModal] = useState(false);
  const [activeAuthority, setActiveAuthority] = useState<ReadableLegalAuthority | null>(null);
  const [dismissedSuggestions, setDismissedSuggestions] = useState<string[]>([]);
  const [plainText, setPlainText] = useState("");

  // Concurrency & save tracking refs
  const localRevisionRef = useRef(0);
  const serverVersionRef = useRef(1);
  const saveInFlightRef = useRef(false);
  const metricsRef = useRef<ReturnType<typeof resolvePageDimensionsPx> & { headerHeightPx: number; footerHeightPx: number; pageGapPx: number }>({
    pageWidthPx: 794,
    pageHeightPx: 1123,
    marginTopPx: 96,
    marginBottomPx: 96,
    marginLeftPx: 96,
    marginRightPx: 96,
    headerHeightPx: 0,
    footerHeightPx: 44,
    pageGapPx: 28,
  });

  const resolvedDims = useMemo(() => {
    const ps = pageSettings;
    if (!ps) return metricsRef.current;
    const dims = resolvePageDimensionsPx(ps);
    const showTopNum = Boolean(footerConfig?.showPageNumber && footerConfig?.pageNumberPosition === "top");
    const showBottomNum = Boolean(footerConfig?.showPageNumber && footerConfig?.pageNumberPosition !== "top");
    const hdrH = headerConfig?.enabled || showTopNum ? headerConfig?.heightPx || 48 : 0;
    const ftrH = footerConfig?.enabled || showBottomNum ? footerConfig?.heightPx || 44 : 0;
    const next = {
      ...dims,
      headerHeightPx: hdrH,
      footerHeightPx: ftrH,
      pageGapPx: ps.pageGapPx || 28,
    };
    metricsRef.current = next;
    return next;
  }, [pageSettings, headerConfig, footerConfig]);

  const editor = useEditor({
    extensions: buildLegalEditorExtensions({
      getMetrics: () => metricsRef.current,
      onPageCountChange: (nextCount) => setPageCount(nextCount),
    }),
    editorProps: {
      attributes: {
        class: "legal-prosemirror outline-none",
        role: "textbox",
        "aria-multiline": "true",
        "aria-label": "Legal document canvas",
      },
    },
    onUpdate: ({ editor: ed }) => {
      localRevisionRef.current += 1;
      setPlainText(ed.getText());
      setIsDirty(true);
      setSaveStatus((prev) => (prev === "offline" || prev === "conflict" ? prev : isOnline ? "unsaved" : "offline"));
    },
  });

  // Trigger pagination recompute when page settings / header / footer change
  useEffect(() => {
    if (!editor || editor.isDestroyed) return;
    const tr = editor.state.tr.setMeta("recomputePagination", true).setMeta("addToHistory", false);
    editor.view.dispatch(tr);
  }, [editor, resolvedDims]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === "f" || e.key.toLowerCase() === "h")) {
        e.preventDefault();
        setShowFindReplace(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const collectTextMatches = (needle: string): Array<{ from: number; to: number }> => {
    if (!editor || !needle) return [];
    const target = needle.toLowerCase();
    const ranges: Array<{ from: number; to: number }> = [];
    editor.state.doc.descendants((node, pos) => {
      if (!node.isText || !node.text) return;
      const lower = node.text.toLowerCase();
      let idx = lower.indexOf(target);
      while (idx !== -1) {
        ranges.push({ from: pos + idx, to: pos + idx + needle.length });
        idx = lower.indexOf(target, idx + Math.max(1, needle.length));
      }
    });
    return ranges;
  };

  const handleFindNext = () => {
    if (!editor || !findTerm.trim()) return;
    const matches = collectTextMatches(findTerm.trim());
    setFindMatchCount(matches.length);
    if (!matches.length) return;
    const cursorTo = editor.state.selection.to;
    const next = matches.find((m) => m.from >= cursorTo) || matches[0];
    editor.chain().focus().setTextSelection(next).scrollIntoView().run();
  };

  const handleReplaceCurrent = () => {
    if (!editor || !findTerm.trim()) return;
    const { from, to } = editor.state.selection;
    const selected = editor.state.doc.textBetween(from, to);
    if (selected.toLowerCase() === findTerm.trim().toLowerCase()) {
      editor.chain().focus().insertContentAt({ from, to }, replaceTerm).run();
    }
    handleFindNext();
  };

  const handleReplaceAll = () => {
    if (!editor || !findTerm.trim()) return;
    const matches = collectTextMatches(findTerm.trim());
    setFindMatchCount(matches.length);
    if (!matches.length) return;
    const tr = editor.state.tr;
    for (let i = matches.length - 1; i >= 0; i -= 1) {
      tr.insertText(replaceTerm, matches[i].from, matches[i].to);
    }
    editor.view.dispatch(tr);
    setFindMatchCount(0);
  };

  // Load document from backend once per documentId
  const hydratedDocIdRef = useRef<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    hydratedDocIdRef.current = null;
    setLoadingDoc(true);
    setLoadError(null);
    legalEditorApi
      .getDocument(documentId, { touch: true, signal: controller.signal })
      .then((doc) => {
        if (controller.signal.aborted) return;
        setDocRecord(doc);
        setTitle(doc.title);
        setDocumentType(doc.documentType);
        setLanguage(doc.language);
        setCaseId(doc.caseId);
        setPageSettings(doc.pageSettings);
        setHeaderConfig(doc.headerConfig);
        setFooterConfig(doc.footerConfig);
        setPageCount(doc.pageCount || 1);
        setAutosaveEnabled(doc.autosaveEnabled);
        serverVersionRef.current = doc.version;
        localRevisionRef.current = 0;
        setIsDirty(false);
        setSaveStatus("saved");
        setPlainText(doc.content || "");

        const snap = loadRecoverySnapshot(doc.id);
        if (snap && snap.baseVersion <= doc.version) {
          setRecoveryBanner(snap);
        } else {
          setRecoveryBanner(null);
        }
      })
      .catch((err: any) => {
        if (err?.name !== "AbortError") {
          setLoadError(describeError(err, "document").detail);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingDoc(false);
      });
    return () => controller.abort();
  }, [documentId]);

  // Hydrate Tiptap editor once both editor instance and document payload are ready
  useEffect(() => {
    if (!editor || editor.isDestroyed || !docRecord) return;
    if (hydratedDocIdRef.current === docRecord.id) return;
    hydratedDocIdRef.current = docRecord.id;

    if (docRecord.editorJson && typeof docRecord.editorJson === "object") {
      editor.commands.setContent(docRecord.editorJson, { emitUpdate: false });
    } else if (docRecord.contentHtml) {
      editor.commands.setContent(docRecord.contentHtml, { emitUpdate: false });
    } else if (docRecord.content) {
      const paras = docRecord.content.split(/\n{2,}/).map((p) => ({
        type: "paragraph",
        content: p ? [{ type: "text", text: p }] : [],
      }));
      editor.commands.setContent({ type: "doc", content: paras }, { emitUpdate: false });
    } else {
      editor.commands.setContent({ type: "doc", content: [{ type: "paragraph" }] }, { emitUpdate: false });
    }
    setPlainText(editor.getText());
  }, [editor, docRecord]);

  // Fetch linked case details when caseId changes
  useEffect(() => {
    if (!caseId) {
      setLinkedCaseDetail(null);
      return;
    }
    const controller = new AbortController();
    casesApi
      .get(caseId, controller.signal)
      .then((detail) => {
        if (!controller.signal.aborted) setLinkedCaseDetail(detail);
      })
      .catch(() => {
        if (!controller.signal.aborted) setLinkedCaseDetail(null);
      });
    return () => controller.abort();
  }, [caseId]);

  const performSave = useCallback(
    async (opts: { forceOverwrite?: boolean; retryAttempt?: number } = {}) => {
      if (!editor || !pageSettings || !headerConfig || !footerConfig) return;
      if (saveInFlightRef.current) return;

      const snapshotContent = editor.getText();
      const snapshotHtml = editor.getHTML();
      const snapshotJson = editor.getJSON() as Record<string, unknown>;
      const revAtStart = localRevisionRef.current;

      if (!navigator.onLine) {
        setIsOnline(false);
        setSaveStatus("offline");
        saveRecoverySnapshot({
          documentId,
          title,
          content: snapshotContent,
          contentHtml: snapshotHtml,
          editorJson: snapshotJson,
          pageSettings,
          headerConfig,
          footerConfig,
          baseVersion: serverVersionRef.current,
          savedAt: new Date().toISOString(),
        });
        return;
      }

      saveInFlightRef.current = true;
      setSaveStatus("saving");
      setSaveErrorDetail(null);

      try {
        const saved = await legalEditorApi.saveDocument(documentId, {
          title: title.trim() || "Untitled Document",
          documentType,
          language,
          content: snapshotContent,
          contentHtml: snapshotHtml,
          editorJson: snapshotJson,
          pageSettings,
          headerConfig,
          footerConfig,
          pageCount,
          autosaveEnabled,
          expectedVersion: serverVersionRef.current,
          forceOverwrite: opts.forceOverwrite,
        });

        serverVersionRef.current = saved.version;
        setDocRecord(saved);

        if (localRevisionRef.current === revAtStart) {
          setIsDirty(false);
          setSaveStatus("saved");
          clearRecoverySnapshot(documentId);
        } else {
          // User typed while save was in flight: do not mark Saved yet!
          setIsDirty(true);
          setSaveStatus("unsaved");
        }
      } catch (err: any) {
        saveRecoverySnapshot({
          documentId,
          title,
          content: snapshotContent,
          contentHtml: snapshotHtml,
          editorJson: snapshotJson,
          pageSettings,
          headerConfig,
          footerConfig,
          baseVersion: serverVersionRef.current,
          savedAt: new Date().toISOString(),
        });

        if (err?.status === 409) {
          setSaveStatus("conflict");
          setSaveErrorDetail("This document was modified elsewhere. Choose how to resolve the conflict.");
        } else if (!navigator.onLine || err?.code === "network_error") {
          setSaveStatus("offline");
          setSaveErrorDetail("Network unavailable. Changes are preserved locally and will retry when online.");
        } else if ((opts.retryAttempt ?? 0) < 1 && (err?.status ?? 0) >= 500) {
          saveInFlightRef.current = false;
          window.setTimeout(() => void performSave({ retryAttempt: (opts.retryAttempt ?? 0) + 1 }), 1200);
          return;
        } else {
          setSaveStatus("failed");
          setSaveErrorDetail(err?.message || "Could not persist changes to backend.");
        }
      } finally {
        saveInFlightRef.current = false;
      }
    },
    [editor, pageSettings, headerConfig, footerConfig, documentId, title, documentType, language, pageCount, autosaveEnabled]
  );

  // Debounced autosave when autosaveEnabled is ON
  useEffect(() => {
    if (!autosaveEnabled || !isDirty || loadingDoc) return;
    if (saveStatus === "conflict") return;
    const timer = window.setTimeout(() => {
      void performSave();
    }, 1100);
    return () => window.clearTimeout(timer);
  }, [autosaveEnabled, isDirty, loadingDoc, saveStatus, performSave, title, documentType, language, pageSettings, headerConfig, footerConfig]);

  // Online/Offline detection + auto-flush pending offline edits
  useEffect(() => {
    const onOnline = () => {
      setIsOnline(true);
      if (isDirty && autosaveEnabled) void performSave();
    };
    const onOffline = () => {
      setIsOnline(false);
      if (isDirty) setSaveStatus("offline");
    };
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [isDirty, autosaveEnabled, performSave]);

  // Warn before tab close / refresh if unsaved changes exist
  useEffect(() => {
    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      if (isDirty) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [isDirty]);

  // Keyboard shortcuts
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const mod = e.ctrlKey || e.metaKey;
      if (!mod) return;
      const key = e.key.toLowerCase();
      if (key === "s") {
        e.preventDefault();
        void performSave();
      } else if (key === "p") {
        e.preventDefault();
        window.print();
      } else if (key === "k") {
        e.preventDefault();
        setLinkDialog({ open: true, url: editor?.getAttributes("link").href || "https://" });
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [performSave, editor]);

  const handleBack = () => {
    if (isDirty && !window.confirm("You have unsaved changes. Leave the editor anyway?")) {
      return;
    }
    onBackToDashboard();
  };

  const handleToggleAutosave = async () => {
    const next = !autosaveEnabled;
    setAutosaveEnabled(next);
    try {
      const updated = await legalEditorApi.updateDocument(documentId, { autosaveEnabled: next });
      serverVersionRef.current = updated.version;
    } catch {
      // will persist on next save
    }
  };

  const handleRenameCommit = async () => {
    setEditingTitle(false);
    const trimmed = title.trim() || "Untitled Document";
    setTitle(trimmed);
    setIsDirty(true);
    if (!autosaveEnabled) return;
    localRevisionRef.current += 1;
  };

  const handleCaseAssociationChange = async (nextCaseId: string) => {
    try {
      const updated = await legalEditorApi.updateDocument(documentId, {
        caseId: nextCaseId || null,
        clearCase: !nextCaseId,
      });
      serverVersionRef.current = updated.version;
      setCaseId(updated.caseId);
      setDocRecord(updated);
      setActionMessage({
        type: "info",
        text: nextCaseId ? "Associated document with selected case." : "Removed case association.",
      });
    } catch (err) {
      setActionMessage({ type: "error", text: describeError(err, "case association").detail });
    }
  };

  const handleInsertCaseMetadata = () => {
    if (!editor || !linkedCaseDetail) return;
    const partiesText =
      linkedCaseDetail.parties && linkedCaseDetail.parties.length > 0
        ? linkedCaseDetail.parties.map((p) => `${p.role}: ${p.name}`).join(" | ")
        : linkedCaseDetail.partiesText || "—";
    editor
      .chain()
      .focus()
      .insertContent(
        `<p><strong>Case Title:</strong> ${linkedCaseDetail.title}<br/>` +
          `<strong>Court:</strong> ${linkedCaseDetail.court || "—"}<br/>` +
          `<strong>Case Number:</strong> ${linkedCaseDetail.caseNumber || "—"}<br/>` +
          `<strong>Parties:</strong> ${partiesText}</p>`
      )
      .run();
  };

  const handleUploadImage = async (file: File, asSignature = false) => {
    if (!editor) return;
    try {
      const asset = await legalEditorApi.uploadImageAsset(file);
      if (asSignature) {
        editor.chain().focus().insertSignatureBlock({ imageSrc: asset.dataUrl }).run();
      } else {
        editor.chain().focus().setImage({ src: asset.dataUrl, alt: file.name }).run();
      }
    } catch (err) {
      setActionMessage({ type: "error", text: describeError(err, "image upload").detail });
    }
  };

  const handleInsertDrawnSignature = () => {
    const canvas = sigCanvasRef.current;
    if (!canvas || !editor) return;
    const dataUrl = canvas.toDataURL("image/png");
    editor.chain().focus().insertSignatureBlock({ imageSrc: dataUrl }).run();
    setShowDrawSignature(false);
  };

  const handleExport = async (format: "docx" | "pdf" | "html" | "txt") => {
    setShowExportMenu(false);
    if (isDirty) {
      await performSave();
    }
    try {
      const { blob, filename, warnings } = await legalEditorApi.exportDocument(documentId, format);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      if (warnings.length > 0) {
        setActionMessage({ type: "warn", text: warnings.join(" ") });
      }
    } catch (err) {
      setActionMessage({ type: "error", text: describeError(err, "export").detail });
    }
  };

  const handleDuplicate = async () => {
    setShowMoreMenu(false);
    try {
      const copy = await legalEditorApi.duplicateDocument(documentId);
      onOpenDocument(copy.id);
    } catch (err) {
      setActionMessage({ type: "error", text: describeError(err, "duplicate").detail });
    }
  };

  const handleDelete = async () => {
    setShowMoreMenu(false);
    if (!window.confirm(`Delete "${title}"? This cannot be undone from the workspace.`)) return;
    try {
      await legalEditorApi.deleteDocument(documentId);
      onBackToDashboard();
    } catch (err) {
      setActionMessage({ type: "error", text: describeError(err, "delete").detail });
    }
  };

  const handleRunAIAction = async (actionId: string, actionLabel: string) => {
    if (!editor || aiBusy) return;
    const { from, to } = editor.state.selection;
    const selected = from !== to ? editor.state.doc.textBetween(from, to, "\n").trim() : "";
    const targetText = selected || editor.getText().trim();
    if (!targetText) {
      setActionMessage({ type: "warn", text: "Select text or add document content before running an AI action." });
      return;
    }

    setAiBusy(true);
    try {
      const lang: "en" | "hi" =
        language === "bilingual" ? (/[\u0900-\u097F]/.test(targetText) ? "hi" : "en") : language;
      const suggested = await legalEditorApi.aiTransform({
        selectedText: targetText.slice(0, 12000),
        transformType: actionId,
        language: lang,
        draftType: documentType,
        caseId,
        fullDocumentText: editor.getText().slice(0, 50000),
      });
      setAiPreview({
        open: true,
        actionLabel,
        originalText: targetText,
        suggestedText: suggested,
        range: from !== to ? { from, to } : null,
      });
    } catch (err) {
      setActionMessage({ type: "error", text: describeError(err, "AI assistant").detail });
    } finally {
      setAiBusy(false);
    }
  };

  const handleStreamDraft = async () => {
    if (!editor || aiBusy) return;
    const query = aiPrompt.trim() || editor.getText().trim() || `Draft a ${DOCUMENT_TYPE_LABELS[documentType] || "legal document"}`;
    setAiBusy(true);
    try {
      const token = tokenStorage.get();
      const response = await fetch(`${BASE_URL}/editor/ai/draft/stream`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          Accept: "text/event-stream",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          user_query: query,
          draft_type: documentType,
          language,
          existing_draft: editor.getText().slice(0, 50000),
          case_id: caseId,
        }),
      });
      if (!response.ok || !response.body) throw new Error("Draft stream request failed.");
      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buf = "";
      let generated = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const events = buf.split("\n\n");
        buf = events.pop() || "";
        for (const blk of events) {
          const lines = blk.split("\n");
          let evName = "message";
          const dataLines: string[] = [];
          for (const line of lines) {
            if (line.startsWith("event:")) evName = line.slice(6).trim();
            else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
          }
          if (!dataLines.length) continue;
          const payload = JSON.parse(dataLines.join("\n"));
          if (evName === "token") generated += String(payload.delta || "");
        }
      }
      if (generated.trim()) {
        setAiPreview({
          open: true,
          actionLabel: "AI Draft Generation",
          originalText: editor.getText().trim() || "(Empty document)",
          suggestedText: generated.trim(),
          range: null,
        });
      }
    } catch (err: any) {
      setActionMessage({ type: "error", text: err?.message || "Draft generation failed." });
    } finally {
      setAiBusy(false);
    }
  };

  const handleVerifyCitations = async () => {
    if (!editor || aiBusy) return;
    const text = editor.getText().trim();
    if (!text) return;
    setAiBusy(true);
    try {
      const lang: "en" | "hi" = language === "bilingual" ? (/[\u0900-\u097F]/.test(text) ? "hi" : "en") : language;
      const report = await legalEditorApi.verifyCitations({
        draftText: text,
        language: lang,
        caseId,
      });
      setAuditResults(Array.isArray(report.citations) ? report.citations : []);
      setShowAuditModal(true);
    } catch (err) {
      setActionMessage({ type: "error", text: describeError(err, "citation verification").detail });
    } finally {
      setAiBusy(false);
    }
  };

  // Extract live Footnotes & Endnotes from editor content
  const { footnotes, endnotes } = useMemo(() => {
    const fns: Array<{ id: string; content: string }> = [];
    const ens: Array<{ id: string; content: string }> = [];
    if (!editor) return { footnotes: fns, endnotes: ens };
    editor.state.doc.descendants((node) => {
      if (node.type.name === "footnote") {
        const item = { id: String(node.attrs.noteId), content: String(node.attrs.content || "") };
        if (node.attrs.noteKind === "endnote") ens.push(item);
        else fns.push(item);
      }
    });
    return { footnotes: fns, endnotes: ens };
  }, [editor, plainText]);

  const liveSuggestions = useMemo(() => {
    if (!editor) return [];
    return analyzePleadingDraft(
      plainText,
      (target, replacement) => {
        const html = editor.getHTML().replace(target, replacement);
        editor.commands.setContent(html);
      },
      (appendText) => {
        editor.chain().focus().insertContent(`<p>${appendText.replace(/\n/g, "<br/>")}</p>`).run();
      }
    ).filter((s) => !dismissedSuggestions.includes(s.id));
  }, [plainText, editor, dismissedSuggestions]);

  const wordCount = useMemo(() => plainText.trim().split(/\s+/).filter(Boolean).length, [plainText]);

  if (loadingDoc || !pageSettings || !headerConfig || !footerConfig) {
    return (
      <div className="flex min-h-[70vh] items-center justify-center bg-ivory">
        <div className="flex items-center gap-2 text-sm text-muted">
          <Loader2 className="h-4 w-4 animate-spin text-courtroom" />
          Loading document workspace...
        </div>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-lg px-6 py-16 text-center">
        <AlertTriangle className="mx-auto h-10 w-10 text-danger" />
        <h2 className="mt-3 font-serif text-xl font-semibold text-ink">Could not open document</h2>
        <p className="mt-2 text-xs text-muted">{loadError}</p>
        <button
          type="button"
          onClick={onBackToDashboard}
          className="mt-5 rounded-lg bg-courtroom px-4 py-2 text-xs font-semibold text-white"
        >
          Back to Documents
        </button>
      </div>
    );
  }

  const totalCanvasHeight = pageCount * resolvedDims.pageHeightPx + (pageCount - 1) * resolvedDims.pageGapPx;

  return (
    <div className="flex h-[calc(100dvh-4rem)] flex-col bg-surface">
      {/* Top Navigation Bar */}
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-paper px-4 py-2.5 print:hidden">
        <div className="flex min-w-0 items-center gap-2.5">
          <button
            type="button"
            onClick={handleBack}
            className="inline-flex items-center gap-1 rounded-lg border border-line bg-ivory px-2.5 py-1.5 text-xs font-semibold text-ink hover:bg-parchment"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Documents
          </button>

          {editingTitle ? (
            <input
              type="text"
              autoFocus
              value={title}
              maxLength={255}
              onChange={(e) => setTitle(e.target.value)}
              onBlur={() => void handleRenameCommit()}
              onKeyDown={(e) => {
                if (e.key === "Enter") void handleRenameCommit();
              }}
              aria-label="Document filename"
              className="w-56 rounded border border-courtroom bg-white px-2.5 py-1 font-serif text-base font-semibold text-ink outline-none"
            />
          ) : (
            <button
              type="button"
              onClick={() => setEditingTitle(true)}
              title="Click to rename document"
              className="max-w-[260px] truncate rounded px-2 py-1 font-serif text-base font-semibold text-ink hover:bg-ivory"
            >
              {title}
            </button>
          )}

          {/* Save status indicator */}
          <span
            aria-live="polite"
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
              saveStatus === "saved"
                ? "bg-success-soft text-success"
                : saveStatus === "saving"
                  ? "bg-ivory text-muted"
                  : saveStatus === "offline"
                    ? "bg-warning-soft text-warning"
                    : saveStatus === "failed" || saveStatus === "conflict"
                      ? "bg-danger-soft text-danger"
                      : "bg-amber-100 text-amber-800"
            }`}
          >
            {saveStatus === "saving" && <Loader2 className="h-3 w-3 animate-spin" />}
            {saveStatus === "saved" && <Check className="h-3 w-3" />}
            {saveStatus === "offline" && <WifiOff className="h-3 w-3" />}
            {saveStatus === "failed" && <CloudOff className="h-3 w-3" />}
            {saveStatus === "saving"
              ? "Saving..."
              : saveStatus === "saved"
                ? "Saved"
                : saveStatus === "unsaved"
                  ? "Unsaved changes"
                  : saveStatus === "offline"
                    ? "Offline — changes pending"
                    : saveStatus === "conflict"
                      ? "Version conflict"
                      : "Save failed"}
          </span>

          {(saveStatus === "failed" || saveStatus === "offline") && (
            <button
              type="button"
              onClick={() => void performSave()}
              className="inline-flex items-center gap-1 rounded border border-danger/40 bg-white px-2 py-0.5 text-[11px] font-semibold text-danger hover:bg-danger-soft"
            >
              <RefreshCw className="h-3 w-3" /> Retry
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Autosave Toggle */}
          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-line bg-ivory px-2.5 py-1 text-xs font-medium text-ink">
            <span>Autosave</span>
            <input
              type="checkbox"
              checked={autosaveEnabled}
              onChange={() => void handleToggleAutosave()}
              aria-label="Autosave toggle"
              className="accent-courtroom"
            />
            <span className="text-[10px] font-bold uppercase text-courtroom">{autosaveEnabled ? "ON" : "OFF"}</span>
          </label>

          {/* Prominent Manual Save button (always available, highlighted when Autosave OFF or dirty) */}
          <button
            type="button"
            onClick={() => void performSave()}
            disabled={saveStatus === "saving"}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              !autosaveEnabled || isDirty
                ? "bg-courtroom text-white hover:bg-courtroom-deep"
                : "border border-line bg-white text-ink hover:bg-ivory"
            }`}
          >
            <Save className="h-3.5 w-3.5" />
            Save
          </button>

          <div className="flex items-center rounded-lg border border-line bg-white">
            <button
              type="button"
              title="Undo (Ctrl+Z)"
              aria-label="Undo"
              onClick={() => editor?.chain().focus().undo().run()}
              disabled={!editor?.can().undo()}
              className="p-1.5 text-ink hover:bg-ivory disabled:opacity-40"
            >
              <Undo2 className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              title="Redo (Ctrl+Y)"
              aria-label="Redo"
              onClick={() => editor?.chain().focus().redo().run()}
              disabled={!editor?.can().redo()}
              className="border-l border-line p-1.5 text-ink hover:bg-ivory disabled:opacity-40"
            >
              <Redo2 className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Export Dropdown */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setShowExportMenu((p) => !p)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-white px-3 py-1.5 text-xs font-semibold text-ink hover:bg-ivory"
            >
              <Download className="h-3.5 w-3.5" />
              Export
            </button>
            {showExportMenu && (
              <div className="absolute right-0 top-full z-30 mt-1 w-48 rounded-lg border border-line bg-paper p-1 shadow-paper-lg text-xs">
                <button type="button" onClick={() => void handleExport("docx")} className="block w-full rounded px-3 py-1.5 text-left hover:bg-ivory">
                  Download Word (.docx)
                </button>
                <button type="button" onClick={() => void handleExport("pdf")} className="block w-full rounded px-3 py-1.5 text-left hover:bg-ivory">
                  Download PDF (.pdf)
                </button>
                <button type="button" onClick={() => void handleExport("html")} className="block w-full rounded px-3 py-1.5 text-left hover:bg-ivory">
                  Download HTML (.html)
                </button>
                <button type="button" onClick={() => void handleExport("txt")} className="block w-full rounded px-3 py-1.5 text-left hover:bg-ivory">
                  Download Plain Text (.txt)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowExportMenu(false);
                    window.print();
                  }}
                  className="flex w-full items-center gap-1.5 border-t border-line-soft px-3 py-1.5 text-left hover:bg-ivory"
                >
                  <Printer className="h-3.5 w-3.5" /> Print Preview (Ctrl+P)
                </button>
              </div>
            )}
          </div>

          {/* More Document Actions */}
          <div className="relative">
            <button
              type="button"
              aria-label="More document actions"
              onClick={() => setShowMoreMenu((p) => !p)}
              className="rounded-lg border border-line bg-white p-1.5 text-ink hover:bg-ivory"
            >
              <MoreVertical className="h-4 w-4" />
            </button>
            {showMoreMenu && (
              <div className="absolute right-0 top-full z-30 mt-1 w-52 rounded-lg border border-line bg-paper p-1 shadow-paper-lg text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setShowMoreMenu(false);
                    setEditingTitle(true);
                  }}
                  className="block w-full rounded px-3 py-1.5 text-left hover:bg-ivory"
                >
                  Rename Document
                </button>
                <button
                  type="button"
                  onClick={() => void handleDuplicate()}
                  className="flex w-full items-center gap-2 rounded px-3 py-1.5 text-left hover:bg-ivory"
                >
                  <Copy className="h-3.5 w-3.5" /> Duplicate Document
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowMoreMenu(false);
                    setShowPageSetup(true);
                  }}
                  className="block w-full rounded px-3 py-1.5 text-left hover:bg-ivory"
                >
                  Page Setup
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowMoreMenu(false);
                    setHeaderFooterModal({ open: true, tab: "header" });
                  }}
                  className="block w-full rounded px-3 py-1.5 text-left hover:bg-ivory"
                >
                  Headers & Footers
                </button>
                {docRecord?.accessRole === "OWNER" && (
                  <button
                    type="button"
                    onClick={() => void handleDelete()}
                    className="flex w-full items-center gap-2 rounded px-3 py-1.5 text-left text-danger hover:bg-danger-soft"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Delete Document
                  </button>
                )}
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => setShowRightSidebar((s) => !s)}
            title={showRightSidebar ? "Hide Legal AI Panel" : "Show Legal AI Panel"}
            className="rounded-lg border border-line bg-white p-1.5 text-ink hover:bg-ivory"
          >
            {showRightSidebar ? <PanelRightClose className="h-4 w-4" /> : <PanelRightOpen className="h-4 w-4" />}
          </button>
        </div>
      </header>

      {/* Banners: Recovery, Conflict, Action notices */}
      {recoveryBanner && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-300 bg-amber-50 px-4 py-2 text-xs text-amber-900 print:hidden">
          <span>
            Unsaved local edits from {new Date(recoveryBanner.savedAt).toLocaleString()} were found after a previous interruption.
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => {
                if (editor && recoveryBanner.editorJson) {
                  editor.commands.setContent(recoveryBanner.editorJson);
                  setTitle(recoveryBanner.title);
                  setPageSettings(recoveryBanner.pageSettings);
                  setHeaderConfig(recoveryBanner.headerConfig);
                  setFooterConfig(recoveryBanner.footerConfig);
                  setIsDirty(true);
                  setSaveStatus("unsaved");
                }
                setRecoveryBanner(null);
              }}
              className="rounded bg-courtroom px-2.5 py-1 font-semibold text-white"
            >
              Restore Local Changes
            </button>
            <button
              type="button"
              onClick={() => {
                clearRecoverySnapshot(documentId);
                setRecoveryBanner(null);
              }}
              className="rounded border border-amber-400 px-2.5 py-1 font-semibold"
            >
              Discard
            </button>
          </div>
        </div>
      )}

      {saveStatus === "conflict" && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-2 border-b border-danger/30 bg-danger-soft px-4 py-2 text-xs text-danger print:hidden">
          <span>{saveErrorDetail || "Concurrent edit conflict detected."}</span>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="rounded border border-danger/40 bg-white px-2.5 py-1 font-semibold text-danger"
            >
              Reload Server Version
            </button>
            <button
              type="button"
              onClick={() => void performSave({ forceOverwrite: true })}
              className="rounded bg-danger px-2.5 py-1 font-semibold text-white"
            >
              Overwrite with My Edits
            </button>
          </div>
        </div>
      )}

      {actionMessage && (
        <div
          className={`flex items-center justify-between gap-2 border-b px-4 py-2 text-xs print:hidden ${
            actionMessage.type === "error"
              ? "border-danger/30 bg-danger-soft text-danger"
              : actionMessage.type === "warn"
                ? "border-amber-300 bg-amber-50 text-amber-900"
                : "border-line bg-ivory text-ink"
          }`}
        >
          <span>{actionMessage.text}</span>
          <button type="button" onClick={() => setActionMessage(null)} className="rounded p-0.5 hover:bg-black/5">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Formatting Toolbar */}
      <div className="print:hidden">
        <EditorToolbar
          editor={editor}
          onAddPage={() => editor?.chain().focus().insertPageBreak().run()}
          onOpenPageSetup={() => setShowPageSetup(true)}
          onOpenHeaderFooter={(tab = "header") => setHeaderFooterModal({ open: true, tab })}
          onOpenDrawSignature={() => setShowDrawSignature(true)}
          onUploadImage={handleUploadImage}
          onInsertLink={() => setLinkDialog({ open: true, url: editor?.getAttributes("link").href || "https://" })}
          onInsertFootnote={(kind) => setNoteDialog({ open: true, kind, content: "" })}
          onOpenFindReplace={() => setShowFindReplace((v) => !v)}
          uiLanguage={language}
          onError={(msg) => setActionMessage({ type: "error", text: msg })}
        />
        {showFindReplace && (
          <div className="flex flex-wrap items-center gap-2 border-b border-line bg-paper px-3 py-2 text-xs">
            <input
              type="text"
              value={findTerm}
              onChange={(e) => { setFindTerm(e.target.value); setFindMatchCount(null); }}
              onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); handleFindNext(); } }}
              placeholder={language === "hi" ? "दस्तावेज़ में खोजें…" : "Find in document…"}
              className="rounded border border-line bg-white px-2.5 py-1 text-ink"
            />
            <input
              type="text"
              value={replaceTerm}
              onChange={(e) => setReplaceTerm(e.target.value)}
              placeholder={language === "hi" ? "इससे बदलें…" : "Replace with…"}
              className="rounded border border-line bg-white px-2.5 py-1 text-ink"
            />
            <button type="button" onClick={handleFindNext} className="rounded border border-line bg-white px-2.5 py-1 font-medium text-ink hover:bg-ivory">
              {language === "hi" ? "अगला खोजें" : "Find Next"}
            </button>
            <button type="button" onClick={handleReplaceCurrent} className="rounded border border-line bg-white px-2.5 py-1 font-medium text-ink hover:bg-ivory">
              {language === "hi" ? "बदलें" : "Replace"}
            </button>
            <button type="button" onClick={handleReplaceAll} className="rounded border border-brass/50 bg-copper-soft/50 px-2.5 py-1 font-semibold text-courtroom hover:bg-copper-soft">
              {language === "hi" ? "सभी बदलें" : "Replace All"}
            </button>
            {findMatchCount !== null && (
              <span className="text-muted">
                {findMatchCount} {language === "hi" ? "परिणाम" : "matches"}
              </span>
            )}
            <button type="button" onClick={() => setShowFindReplace(false)} aria-label="Close find and replace" className="ml-auto rounded p-1 text-muted hover:bg-ivory">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </div>

      {/* Main Workspace: Paginated Canvas + Legal AI Sidebar */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        <div className="flex flex-1 flex-col overflow-y-auto bg-slate-200/70 p-4 sm:p-6 print:overflow-visible print:bg-white print:p-0">
          {/* Paginated Document Stack */}
          <div
            className="legal-editor-print-area relative mx-auto origin-top"
            style={{
              width: `${resolvedDims.pageWidthPx}px`,
              minHeight: `${totalCanvasHeight}px`,
              transform: zoom !== 1 ? `scale(${zoom})` : undefined,
              marginBottom: zoom > 1 ? `${(zoom - 1) * totalCanvasHeight}px` : undefined,
            }}
          >
            {/* Visual Page Cards (Headers, Footers, Page Numbers, Page Borders) */}
            <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0 flex flex-col">
              {Array.from({ length: pageCount }).map((_, idx) => {
                const pageNum = idx + (footerConfig.startNumber || 1);
                const isFirst = idx === 0;
                const isEven = (idx + 1) % 2 === 0;
                const hideNum = isFirst && footerConfig.hideFirstPageNumber;
                const pageNumLabel = `Page ${formatPageNumber(pageNum, footerConfig.pageNumberFormat || "decimal")}`;

                const headerText =
                  isFirst && headerConfig.differentFirstPage
                    ? headerConfig.firstPageHtml.replace(/<[^>]+>/g, "")
                    : isEven && headerConfig.differentOddEven
                      ? headerConfig.evenPageHtml.replace(/<[^>]+>/g, "")
                      : [headerConfig.courtOrOrgName, headerConfig.documentTitleText, headerConfig.contentHtml.replace(/<[^>]+>/g, "")]
                          .filter(Boolean)
                          .join(" · ");

                const footerText =
                  isFirst && footerConfig.differentFirstPage
                    ? footerConfig.firstPageHtml.replace(/<[^>]+>/g, "")
                    : isEven && footerConfig.differentOddEven
                      ? footerConfig.evenPageHtml.replace(/<[^>]+>/g, "")
                      : [footerConfig.documentReference, footerConfig.dateText, footerConfig.contentHtml.replace(/<[^>]+>/g, "")]
                          .filter(Boolean)
                          .join(" · ");

                const showTopBand = headerConfig.enabled || (footerConfig.showPageNumber && footerConfig.pageNumberPosition === "top");
                const showBottomBand = footerConfig.enabled || (footerConfig.showPageNumber && footerConfig.pageNumberPosition !== "top");

                return (
                  <div
                    key={idx}
                    className="relative flex flex-col justify-between shadow-md print:shadow-none"
                    style={{
                      width: `${resolvedDims.pageWidthPx}px`,
                      height: `${resolvedDims.pageHeightPx}px`,
                      marginBottom: idx < pageCount - 1 ? `${resolvedDims.pageGapPx}px` : "0px",
                      backgroundColor: pageSettings.background || "#ffffff",
                      border: pageSettings.border?.enabled
                        ? `${pageSettings.border.widthPx}px ${pageSettings.border.style} ${pageSettings.border.color}`
                        : "1px solid #cbd5e1",
                      paddingTop: `${resolvedDims.marginTopPx}px`,
                      paddingBottom: `${resolvedDims.marginBottomPx}px`,
                      paddingLeft: `${resolvedDims.marginLeftPx}px`,
                      paddingRight: `${resolvedDims.marginRightPx}px`,
                    }}
                  >
                    {/* Header Band */}
                    {showTopBand ? (
                      <div
                        onClick={() => setHeaderFooterModal({ open: true, tab: "header" })}
                        className="pointer-events-auto flex cursor-pointer items-center justify-between border-b border-dashed border-slate-200/80 pb-1 text-[11px] text-slate-500 hover:bg-amber-50/40"
                        style={{ height: `${resolvedDims.headerHeightPx}px` }}
                      >
                        <div className="flex items-center gap-2 truncate" style={{ textAlign: headerConfig.align, width: "100%" }}>
                          {headerConfig.logoDataUrl && !(isFirst && headerConfig.differentFirstPage) && (
                            <img src={headerConfig.logoDataUrl} alt="" className="h-7 w-auto object-contain" />
                          )}
                          <span className="flex-1 truncate">{headerText}</span>
                        </div>
                        {footerConfig.showPageNumber && footerConfig.pageNumberPosition === "top" && !hideNum && (
                          <span className="ml-3 shrink-0 font-medium">{pageNumLabel}</span>
                        )}
                      </div>
                    ) : (
                      <div />
                    )}

                    {/* Footer Band */}
                    {showBottomBand && (
                      <div
                        onClick={() => setHeaderFooterModal({ open: true, tab: "footer" })}
                        className="pointer-events-auto flex cursor-pointer items-center justify-between border-t border-dashed border-slate-200/80 pt-1 text-[11px] text-slate-500 hover:bg-amber-50/40"
                        style={{ height: `${resolvedDims.footerHeightPx}px` }}
                      >
                        <span className="flex-1 truncate" style={{ textAlign: footerConfig.align }}>
                          {footerText}
                        </span>
                        {footerConfig.showPageNumber && footerConfig.pageNumberPosition !== "top" && !hideNum && (
                          <span
                            className="ml-3 shrink-0 font-medium"
                            style={{ textAlign: footerConfig.pageNumberAlign }}
                          >
                            {pageNumLabel}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Single Continuous Tiptap Document Surface */}
            <div
              lang={language === "hi" ? "hi" : "en"}
              className={`relative z-10 ${language === "hi" ? "font-notosans leading-relaxed" : ""}`}
              style={{
                width: `${resolvedDims.pageWidthPx}px`,
                minHeight: `${totalCanvasHeight}px`,
                paddingTop: `${resolvedDims.marginTopPx + resolvedDims.headerHeightPx}px`,
                paddingBottom: `${resolvedDims.marginBottomPx + resolvedDims.footerHeightPx}px`,
                paddingLeft: `${resolvedDims.marginLeftPx}px`,
                paddingRight: `${resolvedDims.marginRightPx}px`,
              }}
            >
              <EditorContent editor={editor} />
            </div>
          </div>

          {/* Synchronized Footnotes & Endnotes Panel */}
          {(footnotes.length > 0 || endnotes.length > 0) && (
            <div className="mx-auto mt-6 w-full max-w-[794px] rounded-xl border border-line bg-paper p-4 text-xs shadow-paper print:hidden">
              {footnotes.length > 0 && (
                <div>
                  <h4 className="font-semibold uppercase tracking-wider text-muted">Footnotes ({footnotes.length})</h4>
                  <ol className="mt-1.5 space-y-1 pl-4 list-decimal">
                    {footnotes.map((fn) => (
                      <li key={fn.id} className="text-ink">{fn.content}</li>
                    ))}
                  </ol>
                </div>
              )}
              {endnotes.length > 0 && (
                <div className={footnotes.length > 0 ? "mt-4 border-t border-line pt-3" : ""}>
                  <h4 className="font-semibold uppercase tracking-wider text-muted">Endnotes ({endnotes.length})</h4>
                  <ol className="mt-1.5 space-y-1 pl-4 list-decimal">
                    {endnotes.map((en) => (
                      <li key={en.id} className="text-ink">{en.content}</li>
                    ))}
                  </ol>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right Legal Intelligence & AI Sidebar */}
        {showRightSidebar && (
          <aside className="flex w-80 shrink-0 flex-col border-l border-line bg-paper lg:w-96 print:hidden">
            <div className="flex-1 space-y-4 overflow-y-auto p-4 text-xs">
              {/* Document Metadata & Optional Case Link */}
              <div className="rounded-lg border border-line bg-ivory/40 p-3 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold uppercase tracking-wider text-muted">Document & Case Link</span>
                  <span className="font-mono text-[10px] text-muted">v{docRecord?.version ?? 1}</span>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <select
                    aria-label="Document type"
                    value={documentType}
                    onChange={(e) => {
                      setDocumentType(e.target.value);
                      setIsDirty(true);
                    }}
                    className="rounded border border-line bg-white px-2 py-1.5 text-ink"
                  >
                    {Object.entries(DOCUMENT_TYPE_LABELS).map(([k, lbl]) => (
                      <option key={k} value={k}>
                        {lbl}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Document language"
                    value={language}
                    onChange={(e) => {
                      setLanguage(e.target.value as any);
                      setIsDirty(true);
                    }}
                    className="rounded border border-line bg-white px-2 py-1.5 text-ink"
                  >
                    <option value="en">English</option>
                    <option value="hi">हिन्दी</option>
                    <option value="bilingual">Bilingual</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 flex items-center gap-1 text-[11px] font-medium text-muted">
                    <FolderOpen className="h-3 w-3" /> Associated Case (Optional)
                  </label>
                  <select
                    aria-label="Associated case"
                    value={caseId || ""}
                    onChange={(e) => void handleCaseAssociationChange(e.target.value)}
                    className="w-full rounded border border-line bg-white px-2 py-1.5 text-ink"
                  >
                    <option value="">Standalone (No Case)</option>
                    {cases.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.title}
                      </option>
                    ))}
                  </select>
                </div>
                {linkedCaseDetail && (
                  <button
                    type="button"
                    onClick={handleInsertCaseMetadata}
                    className="w-full rounded border border-courtroom/40 bg-white px-2.5 py-1.5 font-semibold text-courtroom hover:bg-copper-soft/40"
                  >
                    Insert Case Metadata into Document
                  </button>
                )}
              </div>

              {/* AI Drafting & Writing Assistance */}
              <div className="rounded-lg border border-line bg-white p-3 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-1.5 font-semibold text-courtroom">
                    <Sparkles className="h-3.5 w-3.5 text-brass" />
                    LegalCase AI Assistant
                  </span>
                  {aiBusy && <Loader2 className="h-3.5 w-3.5 animate-spin text-courtroom" />}
                </div>
                <textarea
                  rows={2}
                  value={aiPrompt}
                  onChange={(e) => setAiPrompt(e.target.value)}
                  placeholder="Describe a pleading or section to draft with AI..."
                  className="w-full rounded border border-line bg-ivory/30 p-2 text-xs text-ink outline-none focus:border-courtroom"
                />
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={aiBusy}
                    onClick={() => void handleStreamDraft()}
                    className="flex-1 rounded bg-courtroom px-3 py-1.5 font-semibold text-white hover:bg-courtroom-deep disabled:opacity-50"
                  >
                    Generate Draft
                  </button>
                  <button
                    type="button"
                    disabled={aiBusy || !plainText.trim()}
                    onClick={() => void handleVerifyCitations()}
                    className="inline-flex items-center gap-1 rounded border border-line bg-ivory px-2.5 py-1.5 font-semibold text-ink hover:bg-parchment disabled:opacity-50"
                  >
                    <Flag className="h-3.5 w-3.5" /> Verify Citations
                  </button>
                </div>

                <p className="pt-1 text-[10px] font-semibold uppercase tracking-wider text-muted">
                  AI Actions (Preview Before Replacing)
                </p>
                <div className="grid grid-cols-2 gap-1.5">
                  {AI_WRITING_ACTIONS.map((act) => (
                    <button
                      key={act.id}
                      type="button"
                      disabled={aiBusy}
                      onClick={() => void handleRunAIAction(act.id, act.label)}
                      className="rounded border border-line bg-ivory/40 px-2 py-1.5 text-left text-[11px] font-medium text-ink transition hover:border-brass hover:bg-white disabled:opacity-50"
                    >
                      {act.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Live Pleading Statutory Suggestions */}
              {liveSuggestions.length > 0 && (
                <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 space-y-2">
                  <div className="flex items-center gap-1.5 font-semibold text-amber-900">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Statutory & Procedural Suggestions
                  </div>
                  {liveSuggestions.map((sug) => (
                    <div key={sug.id} className="rounded border border-amber-200 bg-white p-2">
                      <p className="font-semibold text-ink">{sug.title}</p>
                      <p className="mt-0.5 text-[11px] text-muted">{sug.description}</p>
                      <div className="mt-2 flex gap-2">
                        <button type="button" onClick={sug.apply} className="rounded bg-courtroom px-2 py-1 text-[11px] font-semibold text-white">
                          {sug.actionLabel}
                        </button>
                        <button
                          type="button"
                          onClick={() => setDismissedSuggestions((p) => [...p, sug.id])}
                          className="text-[11px] text-muted hover:text-ink"
                        >
                          Dismiss
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Legal Library Recommender */}
              <LegalLibraryRecommender
                queryText={plainText}
                onSelectRecommendation={(rec) => {
                  editor
                    ?.chain()
                    .focus()
                    .insertContent(
                      `<blockquote><p><strong>${rec.title} (${rec.citation})</strong><br/>${rec.suggestedText}</p></blockquote>`
                    )
                    .run();
                }}
                mode="compact"
                placeholderNote="Click to insert verified provision/precedent"
              />
            </div>
          </aside>
        )}
      </div>

      {/* Bottom Status Bar */}
      <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-line bg-paper px-4 py-1.5 text-[11px] text-muted print:hidden">
        <div className="flex items-center gap-3">
          <span>
            Page {pageCount} ({pageSettings.size} · {pageSettings.orientation})
          </span>
          <span>·</span>
          <span>{wordCount} words</span>
          <span>·</span>
          <span>{plainText.length} characters</span>
        </div>
        <div className="flex items-center gap-2">
          <span>Zoom:</span>
          {[0.75, 1, 1.25].map((z) => (
            <button
              key={z}
              type="button"
              onClick={() => setZoom(z)}
              className={`rounded px-1.5 py-0.5 font-medium ${zoom === z ? "bg-courtroom text-white" : "hover:bg-ivory"}`}
            >
              {Math.round(z * 100)}%
            </button>
          ))}
        </div>
      </footer>

      {/* Modals */}
      <PageSetupModal
        open={showPageSetup}
        value={pageSettings}
        onClose={() => setShowPageSetup(false)}
        onApply={(next) => {
          setPageSettings(next);
          setIsDirty(true);
        }}
      />

      <HeaderFooterModal
        open={headerFooterModal.open}
        initialTab={headerFooterModal.tab}
        headerConfig={headerConfig}
        footerConfig={footerConfig}
        documentTitle={title}
        onClose={() => setHeaderFooterModal((p) => ({ ...p, open: false }))}
        onApply={(hdr, ftr) => {
          setHeaderConfig(hdr);
          setFooterConfig(ftr);
          setIsDirty(true);
        }}
      />

      <AIPreviewModal
        open={aiPreview.open}
        actionLabel={aiPreview.actionLabel}
        originalText={aiPreview.originalText}
        suggestedText={aiPreview.suggestedText}
        onDiscard={() => setAiPreview((p) => ({ ...p, open: false }))}
        onReplace={() => {
          if (!editor) return;
          const html = aiPreview.suggestedText
            .split(/\n{2,}/)
            .map((p) => `<p>${p.replace(/\n/g, "<br/>")}</p>`)
            .join("");
          if (aiPreview.range) {
            editor.chain().focus().insertContentAt(aiPreview.range, html).run();
          } else {
            editor.commands.setContent(html);
          }
          setAiPreview((p) => ({ ...p, open: false }));
        }}
        onInsertBelow={() => {
          if (!editor) return;
          const html = aiPreview.suggestedText
            .split(/\n{2,}/)
            .map((p) => `<p>${p.replace(/\n/g, "<br/>")}</p>`)
            .join("");
          editor.chain().focus().insertContent(html).run();
          setAiPreview((p) => ({ ...p, open: false }));
        }}
      />

      {/* Hyperlink Modal */}
      {linkDialog.open && (
        <div role="dialog" aria-modal="true" className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const url = linkDialog.url.trim();
              if (!url) {
                editor?.chain().focus().unsetLink().run();
              } else if (/^(https?:\/\/|mailto:|#)/i.test(url)) {
                editor?.chain().focus().extendMarkRange("link").setLink({ href: url }).run();
              } else {
                setActionMessage({ type: "error", text: "Only http://, https://, or mailto: links are allowed." });
              }
              setLinkDialog({ open: false, url: "https://" });
            }}
            className="lc-dialog w-full max-w-sm rounded-xl border border-line bg-paper p-5 shadow-paper-lg"
          >
            <h3 className="font-serif text-lg font-semibold text-ink">Insert Hyperlink</h3>
            <input
              type="url"
              autoFocus
              value={linkDialog.url}
              onChange={(e) => setLinkDialog({ ...linkDialog, url: e.target.value })}
              placeholder="https://indiankanoon.org/..."
              className="mt-3 w-full rounded border border-line bg-white px-3 py-2 text-xs text-ink"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button type="button" onClick={() => setLinkDialog({ open: false, url: "https://" })} className="rounded border border-line px-3 py-1.5 text-xs">
                Cancel
              </button>
              <button type="submit" className="rounded bg-courtroom px-3 py-1.5 text-xs font-semibold text-white">
                Apply Link
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Footnote / Endnote Modal */}
      {noteDialog.open && (
        <div role="dialog" aria-modal="true" className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (noteDialog.content.trim()) {
                editor?.chain().focus().insertFootnote({ noteKind: noteDialog.kind, content: noteDialog.content.trim() }).run();
              }
              setNoteDialog({ open: false, kind: "footnote", content: "" });
            }}
            className="lc-dialog w-full max-w-md rounded-xl border border-line bg-paper p-5 shadow-paper-lg"
          >
            <h3 className="font-serif text-lg font-semibold text-ink capitalize">Insert {noteDialog.kind}</h3>
            <textarea
              autoFocus
              required
              rows={3}
              value={noteDialog.content}
              onChange={(e) => setNoteDialog({ ...noteDialog, content: e.target.value })}
              placeholder={`Enter ${noteDialog.kind} citation or note text...`}
              className="mt-3 w-full rounded border border-line bg-white p-2.5 text-xs text-ink"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button type="button" onClick={() => setNoteDialog({ open: false, kind: "footnote", content: "" })} className="rounded border border-line px-3 py-1.5 text-xs">
                Cancel
              </button>
              <button type="submit" className="rounded bg-courtroom px-3.5 py-1.5 text-xs font-semibold text-white">
                Insert
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Draw Signature Modal */}
      {showDrawSignature && (
        <div role="dialog" aria-modal="true" className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
          <div className="lc-dialog w-full max-w-md rounded-xl border border-line bg-paper p-5 shadow-paper-lg">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h3 className="flex items-center gap-2 font-serif text-lg font-semibold text-ink">
                <PenTool className="h-4 w-4 text-courtroom" /> Draw Signature
              </h3>
              <button type="button" onClick={() => setShowDrawSignature(false)} className="rounded p-1 text-muted hover:bg-ivory">
                <X className="h-4 w-4" />
              </button>
            </div>
            <p className="mt-2 text-[11px] text-muted">
              Inserts a visual signature image for document layout only (not a legally verified cryptographic digital signature).
            </p>
            <div className="mt-3 flex items-center justify-end gap-2">
              <button
                type="button"
                aria-label="Black ink"
                onClick={() => setSigColor("#0f172a")}
                className={`h-5 w-5 rounded-full bg-slate-900 ${sigColor === "#0f172a" ? "ring-2 ring-brass" : ""}`}
              />
              <button
                type="button"
                aria-label="Blue ink"
                onClick={() => setSigColor("#1d4ed8")}
                className={`h-5 w-5 rounded-full bg-blue-700 ${sigColor === "#1d4ed8" ? "ring-2 ring-brass" : ""}`}
              />
            </div>
            <canvas
              ref={sigCanvasRef}
              width={380}
              height={150}
              className="mt-2 w-full cursor-crosshair touch-none rounded border border-dashed border-slate-300 bg-white"
              onPointerDown={(e) => {
                const c = sigCanvasRef.current;
                const ctx = c?.getContext("2d");
                if (!c || !ctx) return;
                const r = c.getBoundingClientRect();
                isDrawingSigRef.current = true;
                ctx.strokeStyle = sigColor;
                ctx.lineWidth = 2.2;
                ctx.lineCap = "round";
                ctx.beginPath();
                ctx.moveTo(((e.clientX - r.left) * c.width) / r.width, ((e.clientY - r.top) * c.height) / r.height);
              }}
              onPointerMove={(e) => {
                if (!isDrawingSigRef.current) return;
                const c = sigCanvasRef.current;
                const ctx = c?.getContext("2d");
                if (!c || !ctx) return;
                const r = c.getBoundingClientRect();
                ctx.lineTo(((e.clientX - r.left) * c.width) / r.width, ((e.clientY - r.top) * c.height) / r.height);
                ctx.stroke();
              }}
              onPointerUp={() => { isDrawingSigRef.current = false; }}
              onPointerLeave={() => { isDrawingSigRef.current = false; }}
            />
            <div className="mt-4 flex justify-between">
              <button
                type="button"
                onClick={() => sigCanvasRef.current?.getContext("2d")?.clearRect(0, 0, 380, 150)}
                className="rounded border border-line px-3 py-1.5 text-xs"
              >
                Clear
              </button>
              <button type="button" onClick={handleInsertDrawnSignature} className="rounded bg-courtroom px-4 py-1.5 text-xs font-semibold text-white">
                Insert Signature
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Citation Audit Modal */}
      {showAuditModal && (
        <div role="dialog" aria-modal="true" className="lc-backdrop fixed inset-0 z-50 flex justify-end bg-black/30">
          <div className="lc-drawer-right flex h-full w-full max-w-xl flex-col bg-paper shadow-xl">
            <div className="flex items-center justify-between border-b border-line px-4 py-3">
              <h3 className="flex items-center gap-2 font-serif text-lg font-semibold text-ink">
                <Scale className="h-4 w-4 text-courtroom" /> Citation & Fact Audit ({auditResults.length})
              </h3>
              <button type="button" onClick={() => setShowAuditModal(false)} className="rounded p-1 hover:bg-ivory">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-3 overflow-y-auto p-4 text-xs">
              {auditResults.length === 0 ? (
                <p className="text-muted">No statutory or case citations detected in this draft.</p>
              ) : (
                auditResults.map((item, idx) => {
                  const badge = STATUS_BADGES[item.status] || { label: item.status, color: "bg-slate-100 text-slate-700", icon: Search };
                  return (
                    <div key={idx} className="rounded-lg border border-line bg-white p-3">
                      <span className={`inline-flex rounded px-2 py-0.5 text-[11px] font-semibold ${badge.color}`}>
                        {badge.label}
                      </span>
                      <p className="mt-1 font-mono text-sm text-ink">{item.original_text || (item as any).citation}</p>
                      {(item as any).verification_notes && <p className="mt-1 text-muted">{(item as any).verification_notes}</p>}
                      {item.suggested_replacement && (
                        <button
                          type="button"
                          onClick={() => {
                            setShowAuditModal(false);
                            setActiveAuthority({
                              title: item.canonical_citation || item.original_text,
                              citation: item.canonical_citation || item.original_text,
                              full_text: item.suggested_replacement || item.original_text,
                              authority_type: "ecourts_order",
                            });
                          }}
                          className="mt-2 inline-flex items-center gap-1 text-[11px] font-semibold text-courtroom hover:underline"
                        >
                          <BookOpen className="h-3 w-3" /> View Authority
                        </button>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>
      )}

      <LegalDocumentReaderDrawer
        caseId={caseId || undefined}
        authority={activeAuthority}
        onClose={() => setActiveAuthority(null)}
      />
    </div>
  );
};
