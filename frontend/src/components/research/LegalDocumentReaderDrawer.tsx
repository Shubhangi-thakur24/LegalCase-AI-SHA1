import React, { useState, useMemo, useEffect, useRef } from "react";
import { WorkingIndicator } from "@/components/ui/States";
import { SafeMarkdown } from "@/components/chat/safeMarkdown";
import {
  X,
  Search,
  Copy,
  Check,
  Scale,
  ShieldCheck,
  ExternalLink,
  BookOpen,
  BookmarkPlus,
  Landmark,
  Gavel,
  Loader2,
  Sparkles,
} from "lucide-react";
import { legalSourcesApi } from "@/api/legalSources";

export interface LegalDocumentItem {
  id?: string;
  sourceId?: string | null;
  sourceDocumentId?: string | null;
  source_id?: string | null;
  source_document_id?: string | null;
  title: string;
  full_text?: string | null;
  fullText?: string | null;
  excerpt?: string | null;
  official_reference_url?: string | null;
  officialReferenceUrl?: string | null;
  source_url?: string | null;
  sourceUrl?: string | null;
  officialUrl?: string | null;
  url?: string | null;
  authority_type?: "statute" | "supreme_court" | "high_court" | "gazette" | "ecourts_order" | string | null;
  authorityType?: "statute" | "supreme_court" | "high_court" | "gazette" | "ecourts_order" | string | null;
  old_law_mapping?: string | null;
  oldLawMapping?: string | null;
  court?: string | null;
  court_or_source?: string | null;
  source?: string | null;
  statute?: string | null;
  provision?: string | null;
  section?: string | null;
  article?: string | null;
  citation?: string | null;
  neutral_citation?: string | null;
  citation_or_number?: string | null;
  date?: string | null;
  judgmentDate?: string | null;
  language?: string | null;
}

export interface ReadableLegalAuthority extends LegalDocumentItem {
  judgment_date?: string | null;
  source_ref?: string | null;
  sourceRef?: string | null;
  caseName?: string | null;
  case_name?: string | null;
  quote?: string | null;
  pageNumber?: number | null;
  kind?: string | null;
  label?: string | null;
  filename?: string | null;
}

export interface LegalDocumentReaderDrawerProps {
  isOpen?: boolean;
  onClose: () => void;
  document?: LegalDocumentItem | ReadableLegalAuthority | null;
  authority?: LegalDocumentItem | ReadableLegalAuthority | null;
  caseId?: string | null;
  onSavedToCase?: (doc: any) => void;
  onCiteInEditor?: (citation: string) => void;
}

const AUTHORITY_META: Record<
  string,
  { label: string; tone: string; icon: React.FC<{ className?: string }> }
> = {
  statute: {
    label: "Bare Act Statute",
    tone: "bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-950/40 dark:text-blue-300 dark:border-blue-800",
    icon: BookOpen,
  },
  supreme_court: {
    label: "Supreme Court of India",
    tone: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800",
    icon: Landmark,
  },
  high_court: {
    label: "High Court Judgment",
    tone: "bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-950/40 dark:text-purple-300 dark:border-purple-800",
    icon: Gavel,
  },
  gazette: {
    label: "Official Gazette Notification",
    tone: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800",
    icon: ShieldCheck,
  },
  ecourts_order: {
    label: "eCourts Judicial Record",
    tone: "bg-teal-50 text-teal-700 border-teal-200 dark:bg-teal-950/40 dark:text-teal-300 dark:border-teal-800",
    icon: Scale,
  },
};

function officialReferenceUrl(...values: Array<string | null | undefined>): { url: string; isGov: boolean } | undefined {
  for (const value of values) {
    if (!value) continue;
    try {
      const url = new URL(value);
      if (url.protocol === "https:" || url.protocol === "http:") {
        const host = url.hostname.toLowerCase();
        const isGov = host === "indiacode.nic.in" || host.endsWith(".gov.in") || host.endsWith(".nic.in");
        return { url: url.toString(), isGov };
      }
    } catch {
      continue;
    }
  }
  return undefined;
}

function formatLegalBlocks(raw: string): Array<{ kind: "heading" | "paragraph"; text: string }> {
  const normalized = raw
    .replace(/\r\n/g, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
  if (!normalized) return [];

  const blocks = normalized.split(/\n\n+/);
  const out: Array<{ kind: "heading" | "paragraph"; text: string }> = [];

  for (const block of blocks) {
    const lines = block.split("\n").map((l) => l.trim()).filter(Boolean);
    if (lines.length === 0) continue;
    const joined = lines.join(" ").replace(/\s+/g, " ");
    const isHeading =
      joined.length <= 120 &&
      (/^(?:Article|Section|Order|Rule|Chapter|Part|Schedule|SHORT ANSWER|LEGAL PRINCIPLES|SUPPORTING SOURCES|CONFLICTS AND GAPS|LIMITATIONS)\b/i.test(joined) ||
        /^\d+\.\s+[A-Z][A-Za-z\s,()-]{4,90}$/.test(joined));
    out.push({ kind: isHeading ? "heading" : "paragraph", text: joined });
  }
  return out;
}

function buildDocumentSummary(doc: LegalDocumentItem | ReadableLegalAuthority): string {
  const parts: string[] = [];
  const authorityLabel = doc.court || doc.court_or_source || doc.source;
  const dateLabel = doc.judgmentDate || doc.date;
  const refLabel = doc.neutral_citation || doc.citation_or_number || doc.citation || [doc.statute, doc.provision || doc.section || doc.article].filter(Boolean).join(", ");

  parts.push(
    `"${doc.title}"${authorityLabel ? ` is a legal record from ${authorityLabel}` : " is a public legal record"}${dateLabel ? ` (${dateLabel})` : ""}${refLabel ? `, cited as ${refLabel}` : ""}.`
  );

  const snippet = (doc.excerpt || (doc as ReadableLegalAuthority).quote || "").trim();
  if (snippet) {
    parts.push(`Matched passage: ${snippet}`);
  } else {
    parts.push("The full text of this document is hosted externally by the publisher and is not mirrored directly in this reader.");
  }

  return parts.join("\n\n");
}

export const LegalDocumentReaderDrawer: React.FC<LegalDocumentReaderDrawerProps> = ({
  isOpen,
  onClose,
  document: docProp,
  authority,
  caseId,
  onSavedToCase,
  onCiteInEditor,
}) => {
  const document = docProp ?? authority ?? null;
  const isDrawerOpen = isOpen !== undefined ? isOpen : Boolean(document);
  const [searchQuery, setSearchQuery] = useState("");
  const [copiedCitation, setCopiedCitation] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [fontSize, setFontSize] = useState<"sm" | "base" | "lg">("base");
  const [sourceText, setSourceText] = useState<string | null>(null);
  const [loadingText, setLoadingText] = useState(false);
  const [contentNote, setContentNote] = useState<string | null>(null);
  const [translatedText, setTranslatedText] = useState<string | null>(null);
  const [translating, setTranslating] = useState(false);
  const [translateError, setTranslateError] = useState<string | null>(null);
  const [showTranslation, setShowTranslation] = useState(false);
  const [geminiSummary, setGeminiSummary] = useState<string | null>(null);
  const [summarizing, setSummarizing] = useState(false);
  const [summarizeError, setSummarizeError] = useState<string | null>(null);

  const contentRef = useRef<HTMLDivElement>(null);

  // Close on Escape key
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isDrawerOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isDrawerOpen, onClose]);

  // Reset local states when document changes
  useEffect(() => {
    setSearchQuery("");
    setCopiedCitation(false);
    setIsSaving(false);
    setSaveSuccess(false);
    setSaveError(null);
    setTranslatedText(null);
    setShowTranslation(false);
    setTranslateError(null);
    setGeminiSummary(null);
    setSummarizeError(null);
  }, [document?.id, document?.title]);

  const sourceId = document?.sourceId || document?.source_id;
  const sourceDocumentId = document?.sourceDocumentId || document?.source_document_id;
  const suppliedText = document?.full_text || document?.fullText;

  useEffect(() => {
    setSourceText(null);
    setContentNote(null);
    if (!isDrawerOpen || suppliedText || !sourceId || !sourceDocumentId) return;
    let active = true;
    setLoadingText(true);
    legalSourcesApi.getContent(sourceId, sourceDocumentId)
      .then((response) => {
        if (active) {
          const text = response.content?.text || response.content?.paragraphs?.join("\n\n") || "";
          setSourceText(text || null);
          if (!text) setContentNote("This source returned no readable full text. Use the source link to open the record.");
        }
      })
    .catch(() => active && setContentNote("The source text could not be loaded. Use the source link to open the record."))
      .finally(() => active && setLoadingText(false));
    return () => { active = false; };
  }, [isDrawerOpen, sourceDocumentId, sourceId, suppliedText]);

  // Resolve fields safely before hooks so hooks are never called conditionally
  const rawText = suppliedText || sourceText || "";

  // Match count and highlighted text
  const searchMatches = useMemo(() => {
    if (!searchQuery.trim() || !rawText) return 0;
    try {
      const regex = new RegExp(searchQuery.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi");
      const matches = rawText.match(regex);
      return matches ? matches.length : 0;
    } catch {
      return 0;
    }
  }, [rawText, searchQuery]);

  if (!isDrawerOpen || !document) return null;

  const displayText = showTranslation && translatedText ? translatedText : rawText;
  const rawAuthority = document.authority_type || document.authorityType || "legal_record";
  const authorityMeta = AUTHORITY_META[rawAuthority] || {
    label: "Legal Record",
    tone: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
    icon: Scale,
  };
  const AuthorityIcon = authorityMeta.icon;

  const oldLawMapping = document.old_law_mapping || document.oldLawMapping;
  const officialRef = officialReferenceUrl(
    document.official_reference_url,
    document.officialReferenceUrl,
    document.source_url,
    document.sourceUrl,
    document.officialUrl,
    document.url,
  );
  const officialUrl = officialRef?.url;
  const isGovOfficial = Boolean(officialRef?.isGov);

  const isSourceHindi = /[\u0900-\u097F]/.test(rawText);
  const targetLang: "en" | "hi" = isSourceHindi ? "en" : "hi";

  const handleToggleTranslate = async () => {
    if (showTranslation) {
      setShowTranslation(false);
      return;
    }
    if (translatedText) {
      setShowTranslation(true);
      return;
    }
    if (!rawText.trim() || translating) return;
    setTranslating(true);
    setTranslateError(null);
    try {
      const res = await legalSourcesApi.translate(rawText, targetLang);
      if (res.translatedText) {
        setTranslatedText(res.translatedText);
        setShowTranslation(true);
      }
    } catch (err: any) {
      setTranslateError(err?.message || "Translation unavailable.");
    } finally {
      setTranslating(false);
    }
  };

  const handleSummarizeWithGemini = async () => {
    const sourcePayload = (rawText || document.excerpt || "").trim();
    if (!sourcePayload && !document.title) return;
    if (summarizing) return;
    setSummarizing(true);
    setSummarizeError(null);
    try {
      const res = await legalSourcesApi.summarize(document.title, sourcePayload);
      if (res.summary) setGeminiSummary(res.summary);
    } catch (err: any) {
      setSummarizeError(err?.message || "Gemini summary unavailable.");
    } finally {
      setSummarizing(false);
    }
  };

  const citationText =
    document.neutral_citation ||
    document.citation_or_number ||
    document.citation ||
    (document.statute && document.provision
      ? `${document.statute}, ${document.provision}`
      : document.title);

  // Detect Hindi script in verbatim text
  const isHindi = /[\u0900-\u097F]/.test(displayText);

  const handleCopyCitation = async () => {
    try {
      await navigator.clipboard.writeText(citationText);
      setCopiedCitation(true);
      setTimeout(() => setCopiedCitation(false), 2500);
      onCiteInEditor?.(citationText);
    } catch {
      // Fallback
    }
  };

  const handleSaveToCase = async () => {
    if (!caseId) {
      setSaveError("Please open a case to save this document directly.");
      return;
    }

    setIsSaving(true);
    setSaveError(null);
    try {
      const sourceId = document.sourceId || document.source_id;
      const sourceDocumentId = document.sourceDocumentId || document.source_document_id;
      if (!sourceId || !sourceDocumentId) throw new Error("This authority has no verified source record to import.");
      const response = await legalSourcesApi.importDocument(caseId, sourceId, sourceDocumentId, document.title, rawAuthority);
      setSaveSuccess(true);
      onSavedToCase?.({ id: response.documentId, name: response.sourceDocumentTitle, filename: response.sourceDocumentTitle });
      setTimeout(() => setSaveSuccess(false), 3500);
    } catch (err: any) {
      setSaveError(err?.message || "Failed to save document to case.");
    } finally {
      setIsSaving(false);
    }
  };

  // Render structured, aligned text with optional search highlighting
  const renderHighlightedContent = () => {
    const blocks = formatLegalBlocks(displayText);
    if (blocks.length === 0) {
      return <div className="whitespace-pre-wrap leading-relaxed text-ink">{displayText}</div>;
    }

    const highlight = (text: string) => {
      if (!searchQuery.trim()) return text;
      try {
        const escaped = searchQuery.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        const parts = text.split(new RegExp(`(${escaped})`, "gi"));
        return parts.map((part, i) =>
          part.toLowerCase() === searchQuery.toLowerCase() ? (
            <mark key={i} className="rounded bg-amber-200 px-0.5 font-semibold text-ink">
              {part}
            </mark>
          ) : (
            part
          )
        );
      } catch {
        return text;
      }
    };

    return (
      <article className="mx-auto max-w-2xl space-y-4 text-ink">
        {blocks.map((block, idx) =>
          block.kind === "heading" ? (
            <h3 key={idx} className="pt-2 font-serif text-[1.15rem] font-bold leading-snug text-courtroom border-b border-line-soft pb-1">
              {highlight(block.text)}
            </h3>
          ) : (
            <p key={idx} className="text-justify leading-[1.78] text-ink/95">
              {highlight(block.text)}
            </p>
          )
        )}
      </article>
    );
  };

  return (
    <div className="fixed inset-0 z-50 overflow-hidden bg-slate-950/60 backdrop-blur-xs transition-opacity duration-300">
      <div className="absolute inset-y-0 right-0 flex max-w-full pl-0 sm:pl-10">
        <aside
          role="dialog"
          aria-modal="true"
          aria-labelledby="reader-drawer-title"
          className="flex w-screen max-w-2xl sm:max-w-3xl flex-col bg-paper text-ink shadow-2xl transition-transform duration-300 ease-in-out border-l border-line"
        >
          {/* Header */}
          <header className="border-b border-line bg-ivory px-4 py-3 sm:px-6 sm:py-4">
            <div className="flex items-start justify-between gap-4">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 mb-2">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11.5px] font-semibold ${authorityMeta.tone}`}
                  >
                    <AuthorityIcon className="h-3.5 w-3.5" />
                    {authorityMeta.label}
                  </span>

                  {officialUrl && <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {isGovOfficial ? "Official Government Record" : "Source Document Link"}
                  </span>}

                  {oldLawMapping && (
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 border border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800">
                      <span className="font-medium">Transition:</span>
                      <span>{oldLawMapping}</span>
                    </span>
                  )}
                </div>

                <h2
                  id="reader-drawer-title"
                  className="font-serif text-lg sm:text-xl font-bold leading-snug text-ink"
                >
                  {document.title}
                </h2>

                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
                  {document.court && <span>{document.court}</span>}
                  {document.statute && <span>· {document.statute}</span>}
                  {document.provision && <span>· {document.provision}</span>}
                  {document.judgmentDate || document.date ? (
                    <span>· Date: {document.judgmentDate || document.date}</span>
                  ) : null}
                </div>
              </div>

              <button
                type="button"
                onClick={onClose}
                aria-label="Close reader"
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200 cursor-pointer transition-colors"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* In-Document Search & Text Controls */}
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200/80 dark:border-slate-800/80">
              <div className="relative flex-1 min-w-[200px] max-w-md">
                <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search in this document..."
                  className="w-full rounded-md border border-slate-200 bg-white py-1.5 pl-8 pr-16 text-xs text-slate-800 placeholder-slate-400 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                />
                {searchQuery && (
                  <span className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[11px] font-medium text-slate-400">
                    {searchMatches} {searchMatches === 1 ? "match" : "matches"}
                  </span>
                )}
              </div>

              {/* Translation, Gemini Summary & Font Sizing */}
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => void handleSummarizeWithGemini()}
                  disabled={summarizing}
                  className="inline-flex items-center gap-1.5 rounded-md border border-brass/50 bg-paper px-2.5 py-1 text-xs font-semibold text-courtroom hover:bg-parchment/50 disabled:opacity-50 cursor-pointer"
                >
                  {summarizing ? <Loader2 className="h-3 w-3 animate-spin" /> : <Sparkles className="h-3 w-3 text-brass" />}
                  <span>{summarizing ? "Summarizing…" : "Gemini Summary"}</span>
                </button>
                <button
                  type="button"
                  onClick={() => void handleToggleTranslate()}
                  disabled={!rawText.trim() || translating}
                  className="inline-flex items-center gap-1.5 rounded-md border border-line bg-paper px-2.5 py-1 text-xs font-medium text-ink hover:bg-parchment/50 disabled:opacity-50 cursor-pointer"
                >
                  {translating ? (
                    <>
                      <Loader2 className="h-3 w-3 animate-spin" />
                      <span>Translating…</span>
                    </>
                  ) : showTranslation ? (
                    <span>Show Original</span>
                  ) : (
                    <span>{targetLang === "hi" ? "Translate (हिन्दी)" : "Translate (English)"}</span>
                  )}
                </button>
              <div className="flex items-center gap-1 border border-slate-200 rounded-md p-0.5 bg-white dark:border-slate-700 dark:bg-slate-800">
                <button
                  type="button"
                  onClick={() => setFontSize("sm")}
                  className={`px-2 py-0.5 text-xs rounded font-medium cursor-pointer ${
                    fontSize === "sm"
                      ? "bg-slate-100 text-slate-900 dark:bg-slate-700 dark:text-slate-100"
                      : "text-slate-500 hover:text-slate-700"
                  }`}
                >
                  A-
                </button>
                <button
                  type="button"
                  onClick={() => setFontSize("base")}
                  className={`px-2 py-0.5 text-xs rounded font-medium cursor-pointer ${
                    fontSize === "base"
                      ? "bg-slate-100 text-slate-900 dark:bg-slate-700 dark:text-slate-100"
                      : "text-slate-500 hover:text-slate-700"
                  }`}
                >
                  A
                </button>
                <button
                  type="button"
                  onClick={() => setFontSize("lg")}
                  className={`px-2 py-0.5 text-xs rounded font-medium cursor-pointer ${
                    fontSize === "lg"
                      ? "bg-slate-100 text-slate-900 dark:bg-slate-700 dark:text-slate-100"
                      : "text-slate-500 hover:text-slate-700"
                  }`}
                >
                  A+
                </button>
              </div>
              </div>
            </div>
            {translateError && <p className="mt-1.5 text-xs text-danger">{translateError}</p>}
            {summarizeError && <p className="mt-1.5 text-xs text-danger">{summarizeError}</p>}
          </header>

          {/* Body Content */}
          <main
            ref={contentRef}
            className={`flex-1 overflow-y-auto bg-paper px-6 sm:px-8 py-6 text-ink ${
              fontSize === "sm"
                ? "text-[13.5px] leading-relaxed"
                : fontSize === "lg"
                ? "text-[16.5px] leading-relaxed"
                : "text-[15px] leading-relaxed"
            } ${isHindi ? "font-devanagari" : "font-serif"}`}
          >
            {geminiSummary && (
              <div className="mx-auto mb-6 max-w-2xl rounded-[4px] border border-brass/50 bg-ivory p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-walnut">
                    <Sparkles className="h-3.5 w-3.5 text-brass" />
                    Gemini Structured Summary
                  </span>
                  <button type="button" onClick={() => setGeminiSummary(null)} className="text-xs text-muted hover:text-ink">
                    Dismiss
                  </button>
                </div>
                <div className="font-sans text-[13px] leading-relaxed text-ink"><SafeMarkdown markdown={geminiSummary} citations={[]} /></div>
              </div>
            )}
            {loadingText && <div className="mb-3"><WorkingIndicator label="Loading source text" size="xs" /></div>}
            {displayText ? (
              renderHighlightedContent()
            ) : (
              !loadingText && (
                <div className="rounded-lg border border-slate-200 bg-slate-50/80 p-5 dark:border-slate-800 dark:bg-slate-800/40 space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      Document Summary (Full Text Hosted Externally)
                    </span>
                  </div>
                  <p className="whitespace-pre-line font-serif text-[15px] leading-relaxed text-slate-800 dark:text-slate-200">
                    {buildDocumentSummary(document)}
                  </p>
                  {officialUrl ? (
                    <div className="pt-2 border-t border-slate-200/80 dark:border-slate-700/80">
                      <a
                        href={officialUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-2 rounded-md bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 transition-colors"
                      >
                        <span>Read Full Document on Official Source</span>
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    </div>
                  ) : (
                    contentNote && <p role="status" className="text-xs text-amber-700 dark:text-amber-400">{contentNote}</p>
                  )}
                </div>
              )
            )}
          </main>

          {/* Footer with Official Reference & Save to Case */}
          <footer className="border-t border-slate-200 bg-slate-50 px-6 py-3.5 dark:border-slate-800 dark:bg-slate-900/90">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              {/* Official Gazette / Court Reference badge */}
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Official Reference:
                  </span>
                  {officialUrl ? (
                    <a
                      href={officialUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 font-mono text-[12px] text-indigo-600 hover:underline dark:text-indigo-400 truncate max-w-xs"
                      title={officialUrl}
                    >
                      <span className="truncate">{officialUrl}</span>
                      <ExternalLink className="h-3 w-3 shrink-0" />
                    </a>
                  ) : (
                    <span className="text-xs text-slate-500 dark:text-slate-400 italic">
                      Official source link not available
                    </span>
                  )}
                </div>

                {saveError && (
                  <p className="mt-1 text-xs text-rose-600 dark:text-rose-400">{saveError}</p>
                )}
                {saveSuccess && (
                  <p className="mt-1 text-xs font-semibold text-emerald-600 dark:text-emerald-400 flex items-center gap-1">
                    <Check className="h-3.5 w-3.5" />
                    Saved to case documents! Available immediately for Case Chat RAG.
                  </p>
                )}
              </div>

              {/* Actions */}
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={handleCopyCitation}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-xs hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700 cursor-pointer transition-colors"
                >
                  {copiedCitation ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-600" />
                      <span>Copied Citation</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" />
                      <span>Copy Official Citation</span>
                    </>
                  )}
                </button>

                <button
                  type="button"
                  onClick={handleSaveToCase}
                  disabled={isSaving || saveSuccess}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-indigo-700 disabled:opacity-50 cursor-pointer transition-colors"
                >
                  {isSaving ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Saving to Case...</span>
                    </>
                  ) : saveSuccess ? (
                    <>
                      <Check className="h-3.5 w-3.5" />
                      <span>Saved to Case</span>
                    </>
                  ) : (
                    <>
                      <BookmarkPlus className="h-3.5 w-3.5" />
                      <span>Save to Case Documents</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </footer>
        </aside>
      </div>
    </div>
  );
};
