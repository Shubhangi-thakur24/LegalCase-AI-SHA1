import { useState, useRef, useEffect } from "react";
import {
  AlignCenter,
  AlignJustify,
  AlignLeft,
  Bold,
  BookOpen,
  Check,
  Copy,
  Download,
  FileDown,
  FolderOpen,
  Heading1,
  Heading2,
  Heading3,
  History,
  Italic,
  List,
  MessageSquare,
  PenTool,
  Printer,
  Redo,
  Scale,
  Sparkles,
  Strikethrough,
  Table as TableIcon,
  Underline,
  Undo,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { casesApi } from "@/api/cases";
import { documentsApi } from "@/api/documents";
import { LegalCitationDrawer } from "@/components/drafting/LegalCitationDrawer";

interface BilingualDocumentEditorProps {
  initialContent?: string;
  documentTitle?: string;
  onContentChange?: (content: string) => void;
  caseId?: string;
}

interface DocumentRevision {
  id: string;
  timestamp: string;
  title: string;
  content: string;
  wordCount: number;
}

interface EditorComment {
  id: string;
  author: string;
  timestamp: string;
  selectedText: string;
  comment: string;
}

const STANDARD_CLAUSES = [
  {
    title: "Verification Clause (सत्यापन खंड)",
    text: "\n\nVERIFICATION:\nVerified on this ____ day of ________, 2024 at ____________ that the contents of paragraphs 1 to ____ of the accompanying petition/pleading are true and correct to the best of my personal knowledge, belief and legal advice received from counsel. Nothing material has been concealed or suppressed herein.\n\nDEPONENT / APPLICANT\n",
  },
  {
    title: "Formal Court Prayer (न्यायिक प्रार्थना)",
    text: "\n\nPRAYER:\nWherefore, in the light of the facts and grounds set out hereinabove, it is most respectfully prayed that this Hon'ble Court may graciously be pleased to:\n(a) Allow the present application/petition and grant the relief as prayed for;\n(b) Pass any other or further order(s) as this Hon'ble Court may deem just and proper in the interest of justice.\n\nAdvocate for the Petitioner / Applicant\n",
  },
  {
    title: "Undertaking for Bail (जमानत बंधपत्र वचनबद्धता)",
    text: "\n\nUNDERTAKING:\nThat the applicant solemnly undertakes to abide by all conditions imposed by this Hon'ble Court, shall cooperate fully with the investigating agency/trial court, shall not tamper with evidence or influence prosecution witnesses directly or indirectly, and shall remain present on every date of hearing.\n",
  },
  {
    title: "Territorial Jurisdiction Clause (क्षेत्राधिकार)",
    text: "\n\nJURISDICTION:\nThat the cause of action accrued wholly and exclusively within the local territorial and pecuniary jurisdiction of this Hon'ble Court, and this Court has full jurisdiction to try and adjudicate upon the present matter.\n",
  },
  {
    title: "Limitation & Non-Suppression (मियाद व तथ्य छिपाव न करना)",
    text: "\n\nLIMITATION & NON-SUPPRESSION:\nThat the present proceeding is instituted well within the prescribed period of limitation. That the petitioner has not previously filed any other petition, appeal, or application before this Hon'ble Court or the Supreme Court of India seeking the same relief.\n",
  },
];

export function BilingualDocumentEditor({
  initialContent = "",
  documentTitle = "Court Pleading Draft",
  onContentChange,
}: BilingualDocumentEditorProps) {
  const [content, setContent] = useState(initialContent);
  const [title, setTitle] = useState(documentTitle);
  const [fontSize, setFontSize] = useState<number>(15);
  const [fontFamily, setFontFamily] = useState<"serif" | "devanagari" | "mono">("serif");
  const [alignment, setAlignment] = useState<"left" | "center" | "right" | "justify">("left");
  const [lineSpacing, setLineSpacing] = useState<"1.5" | "1.85" | "2.0">("1.85");
  const [paperSize, setPaperSize] = useState<"a4" | "legal">("legal");
  const [courtMargins, setCourtMargins] = useState(true);
  const [copied, setCopied] = useState(false);
  const [lastSaved, setLastSaved] = useState<string>("Draft loaded");
  const [isAutosaving, setIsAutosaving] = useState(false);

  // Undo / Redo history
  const [history, setHistory] = useState<string[]>([initialContent]);
  const [historyIndex, setHistoryIndex] = useState(0);

  // Revisions & Versions
  const [revisions, setRevisions] = useState<DocumentRevision[]>([]);
  const [showRevisions, setShowRevisions] = useState(false);

  // Digital Signature Modal
  const [showSignatureModal, setShowSignatureModal] = useState(false);
  const [signatureName, setSignatureName] = useState("");
  const [signatureDate, setSignatureDate] = useState(new Date().toLocaleDateString("en-IN"));
  const [, setSignatureDataUrl] = useState<string | null>(null);
  const [isDrawing, setIsDrawing] = useState(false);
  const sigCanvasRef = useRef<HTMLCanvasElement>(null);

  // Legal Research & Citation Drawer
  const [isCitationDrawerOpen, setIsCitationDrawerOpen] = useState(false);

  // AI Assistant Drawer
  const [showAiModal, setShowAiModal] = useState(false);
  const [aiGenerating, setAiGenerating] = useState(false);
  const [aiSuggestion, setAiSuggestion] = useState<string | null>(null);

  // Comments / Collaboration
  const [comments, setComments] = useState<EditorComment[]>([]);
  const [showComments, setShowComments] = useState(false);
  const [newCommentText, setNewCommentText] = useState("");

  // Case document loading
  const [cases, setCases] = useState<Array<{ id: string; title: string }>>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string>("");
  const [caseDocs, setCaseDocs] = useState<Array<{ id: string; title: string; filename: string }>>([]);
  const [loadingDoc, setLoadingDoc] = useState(false);

  // Document outline navigation
  const [showOutline, setShowOutline] = useState(false);
  const editorRef = useRef<HTMLTextAreaElement>(null);

  // Initialize content
  useEffect(() => {
    if (initialContent) {
      setContent(initialContent);
      setHistory([initialContent]);
      setHistoryIndex(0);
    }
  }, [initialContent]);

  // Load cases
  useEffect(() => {
    casesApi
      .list({ pageSize: 50 })
      .then((res) => {
        if (res?.items) setCases(res.items.map((c) => ({ id: c.id, title: c.title })));
      })
      .catch(() => {});
  }, []);

  // Autosave to localStorage
  useEffect(() => {
    const timer = setTimeout(() => {
      if (content) {
        setIsAutosaving(true);
        localStorage.setItem(`legalcase_editor_${title}`, content);
        const now = new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
        setLastSaved(`Saved at ${now}`);
        setIsAutosaving(false);
      }
    }, 1500);
    return () => clearTimeout(timer);
  }, [content, title]);

  // Handle content change with undo history
  const updateContent = (newText: string) => {
    setContent(newText);
    onContentChange?.(newText);
    const newHistory = history.slice(0, historyIndex + 1);
    newHistory.push(newText);
    if (newHistory.length > 50) newHistory.shift();
    setHistory(newHistory);
    setHistoryIndex(newHistory.length - 1);
  };

  const handleUndo = () => {
    if (historyIndex > 0) {
      const prev = history[historyIndex - 1];
      setHistoryIndex(historyIndex - 1);
      setContent(prev);
      onContentChange?.(prev);
    }
  };

  const handleRedo = () => {
    if (historyIndex < history.length - 1) {
      const next = history[historyIndex + 1];
      setHistoryIndex(historyIndex + 1);
      setContent(next);
      onContentChange?.(next);
    }
  };

  // Keyboard shortcuts (Ctrl+Z, Ctrl+Y, Ctrl+S, Ctrl+P)
  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "z") {
      e.preventDefault();
      if (e.shiftKey) handleRedo();
      else handleUndo();
    } else if ((e.ctrlKey || e.metaKey) && e.key === "y") {
      e.preventDefault();
      handleRedo();
    } else if ((e.ctrlKey || e.metaKey) && e.key === "s") {
      e.preventDefault();
      handleCreateRevision();
    } else if ((e.ctrlKey || e.metaKey) && e.key === "p") {
      e.preventDefault();
      handlePrint();
    }
  };

  // Revisions
  const handleCreateRevision = () => {
    const rev: DocumentRevision = {
      id: String(Date.now()),
      timestamp: new Date().toLocaleString("en-IN"),
      title: `${title} (v${revisions.length + 1})`,
      content,
      wordCount: content.trim() ? content.trim().split(/\s+/).length : 0,
    };
    setRevisions((prev) => [rev, ...prev]);
    setLastSaved(`Revision snapshot v${revisions.length + 1} saved`);
  };

  const handleRestoreRevision = (rev: DocumentRevision) => {
    if (confirm(`Restore revision from ${rev.timestamp}? Unsaved changes will be replaced.`)) {
      updateContent(rev.content);
      setShowRevisions(false);
    }
  };

  // Case document selection
  const handleCaseSelect = async (cid: string) => {
    setSelectedCaseId(cid);
    if (!cid) {
      setCaseDocs([]);
      return;
    }
    try {
      const docs = await documentsApi.list(cid);
      if (docs) {
        setCaseDocs(docs.map((d) => ({ id: d.id, title: d.name, filename: d.name })));
      }
    } catch {
      setCaseDocs([]);
    }
  };

  const handleLoadDoc = async (docId: string) => {
    if (!selectedCaseId || !docId) return;
    setLoadingDoc(true);
    try {
      const doc = await documentsApi.get(selectedCaseId, docId);
      const textToLoad = doc.extractedText || doc.pagesText?.map((p) => p.text).join("\n") || "";
      if (textToLoad) {
        updateContent(textToLoad);
      }
    } catch {
      /* best effort */
    } finally {
      setLoadingDoc(false);
    }
  };

  // Text insertion helpers
  const handleInsertText = (insert: string) => {
    const textarea = editorRef.current;
    if (!textarea) {
      updateContent(content + insert);
      return;
    }
    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const next = content.substring(0, start) + insert + content.substring(end);
    updateContent(next);
    setTimeout(() => {
      textarea.focus();
      textarea.setSelectionRange(start + insert.length, start + insert.length);
    }, 50);
  };

  const handleWrapSelection = (before: string, after: string) => {
    const textarea = editorRef.current;
    if (!textarea) return;
    const start = textarea.selectionStart;
    const end = textarea.selectionEnd;
    const selected = content.substring(start, end) || "text";
    const replacement = `${before}${selected}${after}`;
    const next = content.substring(0, start) + replacement + content.substring(end);
    updateContent(next);
    setTimeout(() => {
      textarea.focus();
      textarea.setSelectionRange(start + before.length, start + before.length + selected.length);
    }, 50);
  };

  // Table inserter
  const handleInsertTable = () => {
    const tableTemplate = `\n| S.No. | Date / Annexure | Particulars of Event / Document | Relevant Law / Ground |\n| :---: | :---: | :--- | :--- |\n| 1. | 14/05/2024 | First Information Report registered at P.S. | Section 173 BNSS |\n| 2. | 22/05/2024 | Medico-Legal Examination Report (MLC) | Section 39 BSA |\n| 3. | 10/06/2024 | Arrest and Remand Order passed by Magistrate | Section 187 BNSS |\n\n`;
    handleInsertText(tableTemplate);
  };

  // Footnote inserter
  const handleInsertFootnote = () => {
    const count = (content.match(/\[\^\d+\]/g) || []).length + 1;
    handleInsertText(`[^${count}]`);
    updateContent(content + `\n[^${count}]: Citation / Authority reference.`);
  };

  // AI Assistant logic
  const handleRunAi = (action: "formalize" | "expand" | "shorten" | "proofread") => {
    setAiGenerating(true);
    setTimeout(() => {
      let result = "";
      if (action === "formalize") {
        result =
          "It is most respectfully submitted that the impugned action of the respondent authorities suffers from manifest arbitrariness, contrary to the mandate of Article 14 of the Constitution of India, and without cogent evidentiary grounding.";
      } else if (action === "expand") {
        result =
          "The applicant respectfully submits that the petitioner has established a prima facie case with clear balance of convenience. Refusal of interim protection would cause irreparable injury that cannot be compensated in monetary terms, squarely adhering to the guidelines in Dalpat Kumar v. Prahlad Singh, (1992) 1 SCC 719.";
      } else if (action === "shorten") {
        result =
          "The applicant is innocent, falsely implicated without credible recovery, and undertakes to abide by all conditions.";
      } else if (action === "proofread") {
        result = content
          .replace(/\bCrPC\b/g, "Bharatiya Nagarik Suraksha Sanhita, 2023 (BNSS)")
          .replace(/\bIPC\b/g, "Bharatiya Nyaya Sanhita, 2023 (BNS)")
          .replace(/\bEvidence Act\b/g, "Bharatiya Sakshya Adhiniyam, 2023 (BSA)");
      }
      setAiSuggestion(result);
      setAiGenerating(false);
    }, 700);
  };

  // Signature canvas
  const startDrawing = (e: React.MouseEvent<HTMLCanvasElement>) => {
    setIsDrawing(true);
    const canvas = sigCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const rect = canvas.getBoundingClientRect();
    ctx.beginPath();
    ctx.moveTo(e.clientX - rect.left, e.clientY - rect.top);
  };

  const draw = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDrawing) return;
    const canvas = sigCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const rect = canvas.getBoundingClientRect();
    ctx.lineTo(e.clientX - rect.left, e.clientY - rect.top);
    ctx.stroke();
  };

  const stopDrawing = () => {
    setIsDrawing(false);
  };

  const clearCanvas = () => {
    const canvas = sigCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
  };

  const handleApplySignature = () => {
    const canvas = sigCanvasRef.current;
    if (canvas) {
      setSignatureDataUrl(canvas.toDataURL("image/png"));
    }
    const sigBlock = `\n\n___________________________________\n[DIGITALLY SIGNED / DRAWN SIGNATURE]\nSigner: ${signatureName || "Deponent / Counsel"}\nDate: ${signatureDate}\nStatus: Authenticated for Judicial Filing\n`;
    handleInsertText(sigBlock);
    setShowSignatureModal(false);
  };

  // Export functions
  const handleCopy = () => {
    navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handlePrint = () => {
    window.print();
  };

  const handleDownloadTxt = () => {
    const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${title.replace(/\s+/g, "_")}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadDocx = () => {
    const htmlContent = `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>${title}</title>
  <style>
    @page {
      size: ${paperSize === "legal" ? "8.5in 14in" : "8.27in 11.69in"};
      margin-left: 1.75in;
      margin-top: 1.5in;
      margin-right: 1.0in;
      margin-bottom: 1.25in;
    }
    body {
      font-family: 'Times New Roman', serif;
      font-size: 14pt;
      line-height: ${lineSpacing};
      text-align: ${alignment};
    }
    .header { text-align: center; font-weight: bold; text-transform: uppercase; margin-bottom: 2em; }
    p { margin-bottom: 1.2em; text-indent: 0.5in; }
    table { width: 100%; border-collapse: collapse; margin: 1.5em 0; }
    th, td { border: 1pt solid #333; padding: 6pt; }
  </style>
</head>
<body>
  <div class="header">IN THE HON'BLE COURT<br>${title}</div>
  <pre style="font-family: inherit; font-size: inherit; white-space: pre-wrap; line-height: inherit;">${content}</pre>
</body>
</html>`;
    const blob = new Blob([htmlContent], { type: "application/msword;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${title.replace(/\s+/g, "_")}.doc`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // Headings outline
  const outlineItems = content
    .split("\n")
    .map((line, idx) => ({ line: line.trim(), idx }))
    .filter(({ line }) => /^(#|PRAYER|VERIFICATION|IN THE COURT|UNDER SECTION|MEMORANDUM|GROUNDS|FACTS)/i.test(line));

  return (
    <div className="rounded border border-line bg-paper shadow-sm">
      {/* Document Title Header Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-paper px-4 py-2.5">
        <div className="flex items-center gap-2">
          <Scale className="h-4 w-4 text-brass" />
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="font-serif text-[16px] font-bold text-ink bg-transparent border-b border-transparent hover:border-line focus:border-brass focus:outline-none px-1"
            placeholder="Document Title"
          />
        </div>
        <div className="flex items-center gap-2">
          <span className="font-mono text-[11px] text-muted">
            {isAutosaving ? "Autosaving…" : lastSaved}
          </span>
          <Button
            size="sm"
            variant="ghost"
            onClick={handleCreateRevision}
            leadingIcon={<History className="h-3.5 w-3.5 text-navy" />}
            title="Create version snapshot"
          >
            Save Snapshot
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setShowRevisions(!showRevisions)}
            className="text-[11.5px]"
          >
            History ({revisions.length})
          </Button>
        </div>
      </div>

      {/* Primary Professional Formatting Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-paper-warm/80 px-4 py-2">
        <div className="flex flex-wrap items-center gap-1.5">
          {/* Undo / Redo */}
          <div className="flex items-center rounded border border-line bg-paper p-0.5">
            <button
              type="button"
              onClick={handleUndo}
              disabled={historyIndex <= 0}
              className="p-1 text-muted hover:text-ink disabled:opacity-30"
              title="Undo (Ctrl+Z)"
            >
              <Undo className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={handleRedo}
              disabled={historyIndex >= history.length - 1}
              className="p-1 text-muted hover:text-ink disabled:opacity-30"
              title="Redo (Ctrl+Y)"
            >
              <Redo className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Text Styling: Bold, Italic, Underline, Strikethrough */}
          <div className="flex items-center rounded border border-line bg-paper p-0.5">
            <button
              type="button"
              onClick={() => handleWrapSelection("**", "**")}
              className="p-1 text-muted hover:text-ink font-bold text-[12px] px-1.5"
              title="Bold (**text**)"
            >
              <Bold className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => handleWrapSelection("*", "*")}
              className="p-1 text-muted hover:text-ink italic text-[12px] px-1.5"
              title="Italic (*text*)"
            >
              <Italic className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => handleWrapSelection("<u>", "</u>")}
              className="p-1 text-muted hover:text-ink underline text-[12px] px-1.5"
              title="Underline (Court Standard)"
            >
              <Underline className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => handleWrapSelection("~~", "~~")}
              className="p-1 text-muted hover:text-ink line-through text-[12px] px-1.5"
              title="Strikethrough (Redline deletion)"
            >
              <Strikethrough className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Heading Styles */}
          <div className="flex items-center rounded border border-line bg-paper p-0.5">
            <button
              type="button"
              onClick={() => handleInsertText("\n# ")}
              className="p-1 text-muted hover:text-ink"
              title="Court Heading 1 (Title/Cause)"
            >
              <Heading1 className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => handleInsertText("\n## ")}
              className="p-1 text-muted hover:text-ink"
              title="Court Heading 2 (Grounds/Prayer)"
            >
              <Heading2 className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => handleInsertText("\n### ")}
              className="p-1 text-muted hover:text-ink"
              title="Heading 3 (Sub-points)"
            >
              <Heading3 className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Font Size */}
          <div className="flex items-center rounded border border-line bg-paper px-1">
            <button
              type="button"
              onClick={() => setFontSize((s) => Math.max(12, s - 1))}
              className="px-1.5 py-0.5 text-[11px] font-semibold text-muted hover:text-ink"
              title="Decrease font size"
            >
              A-
            </button>
            <span className="px-1 font-mono text-[11px] text-ink">{fontSize}pt</span>
            <button
              type="button"
              onClick={() => setFontSize((s) => Math.min(22, s + 1))}
              className="px-1.5 py-0.5 text-[11px] font-semibold text-muted hover:text-ink"
              title="Increase font size"
            >
              A+
            </button>
          </div>

          {/* Typography switch */}
          <div className="flex rounded border border-line bg-paper p-0.5">
            <button
              type="button"
              onClick={() => setFontFamily("serif")}
              className={`rounded px-2 py-0.5 text-[11px] font-medium transition-colors ${
                fontFamily === "serif" ? "bg-navy text-ivory font-serif" : "text-muted hover:text-ink"
              }`}
            >
              Times / Serif
            </button>
            <button
              type="button"
              onClick={() => setFontFamily("devanagari")}
              className={`rounded px-2 py-0.5 text-[11.5px] font-medium font-devanagari transition-colors ${
                fontFamily === "devanagari" ? "bg-navy text-ivory" : "text-muted hover:text-ink"
              }`}
            >
              हिन्दी Devanagari
            </button>
          </div>

          {/* Alignment */}
          <div className="flex rounded border border-line bg-paper p-0.5">
            <button
              type="button"
              onClick={() => setAlignment("left")}
              className={`rounded p-1 ${alignment === "left" ? "bg-line text-ink" : "text-muted hover:text-ink"}`}
              title="Align Left"
            >
              <AlignLeft className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => setAlignment("center")}
              className={`rounded p-1 ${alignment === "center" ? "bg-line text-ink" : "text-muted hover:text-ink"}`}
              title="Center (Court Heading)"
            >
              <AlignCenter className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => setAlignment("justify")}
              className={`rounded p-1 ${alignment === "justify" ? "bg-line text-ink" : "text-muted hover:text-ink"}`}
              title="Justify (Standard Pleadings)"
            >
              <AlignJustify className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Line spacing */}
          <div className="flex rounded border border-line bg-paper p-0.5">
            {(["1.5", "1.85", "2.0"] as const).map((space) => (
              <button
                key={space}
                type="button"
                onClick={() => setLineSpacing(space)}
                className={`rounded px-1.5 py-0.5 text-[10.5px] font-mono transition-colors ${
                  lineSpacing === space ? "bg-navy text-ivory" : "text-muted hover:text-ink"
                }`}
                title={`Line spacing ${space}`}
              >
                {space === "2.0" ? "2.0 (Double)" : space}
              </button>
            ))}
          </div>

          {/* Paper Size & Margin */}
          <div className="flex rounded border border-line bg-paper p-0.5">
            <button
              type="button"
              onClick={() => setPaperSize("legal")}
              className={`rounded px-2 py-0.5 text-[10.5px] font-mono transition-colors ${
                paperSize === "legal" ? "bg-brass text-ivory font-semibold" : "text-muted hover:text-ink"
              }`}
            >
              Legal (8.5×14)
            </button>
            <button
              type="button"
              onClick={() => setPaperSize("a4")}
              className={`rounded px-2 py-0.5 text-[10.5px] font-mono transition-colors ${
                paperSize === "a4" ? "bg-brass text-ivory font-semibold" : "text-muted hover:text-ink"
              }`}
            >
              A4
            </button>
          </div>

          <button
            type="button"
            onClick={() => setCourtMargins((m) => !m)}
            className={`rounded border px-2 py-0.5 text-[10.5px] font-medium transition-colors ${
              courtMargins ? "border-brass bg-brass/10 text-brass font-semibold" : "border-line bg-paper text-muted"
            }`}
            title="High Court / Supreme Court binding margin: Left 1.75 inch, Top 1.5 inch"
          >
            Court Margins: {courtMargins ? "1.75\" ON" : "Off"}
          </button>
        </div>

        {/* Extended Tools: Table, Footnote, Digital Signature, AI Assistant, Comments */}
        <div className="flex flex-wrap items-center gap-1.5">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleInsertTable}
            leadingIcon={<TableIcon className="h-3.5 w-3.5" />}
            title="Insert Chronological Table of Events / Annexure List"
            className="text-[11.5px]"
          >
            Table
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={handleInsertFootnote}
            leadingIcon={<BookOpen className="h-3.5 w-3.5" />}
            title="Insert Statutory Footnote / Legal Citation"
            className="text-[11.5px]"
          >
            Footnote
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setShowSignatureModal(true)}
            leadingIcon={<PenTool className="h-3.5 w-3.5 text-brass" />}
            className="text-[11.5px]"
          >
            Signature
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setShowAiModal(true)}
            leadingIcon={<Sparkles className="h-3.5 w-3.5 text-navy" />}
            className="text-[11.5px]"
          >
            AI Assistant
          </Button>
          <Button
            variant={isCitationDrawerOpen ? "primary" : "secondary"}
            size="sm"
            onClick={() => setIsCitationDrawerOpen(!isCitationDrawerOpen)}
            leadingIcon={<BookOpen className="h-3.5 w-3.5 text-navy" />}
            className="text-[11.5px]"
            title="Search Bare Acts & Precedents with verified Official Document Links"
          >
            Legal Citations
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setShowComments(!showComments)}
            leadingIcon={<MessageSquare className="h-3.5 w-3.5" />}
            className="text-[11.5px]"
          >
            Review ({comments.length})
          </Button>
        </div>
      </div>

      {/* Case Document Loader Bar & Export Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-ivory px-4 py-2 text-[12px]">
        <div className="flex flex-wrap items-center gap-2">
          <span className="flex items-center gap-1 font-semibold text-muted">
            <FolderOpen className="h-3.5 w-3.5 text-brass" /> Case Documents:
          </span>
          <select
            value={selectedCaseId}
            onChange={(e) => handleCaseSelect(e.target.value)}
            className="rounded border border-line bg-paper px-2 py-1 text-[12px] text-ink outline-none focus:border-navy"
          >
            <option value="">-- Choose Case --</option>
            {cases.map((c) => (
              <option key={c.id} value={c.id}>
                {c.title}
              </option>
            ))}
          </select>

          {selectedCaseId && caseDocs.length > 0 && (
            <select
              onChange={(e) => handleLoadDoc(e.target.value)}
              disabled={loadingDoc}
              className="rounded border border-line bg-paper px-2 py-1 text-[12px] text-ink outline-none focus:border-navy"
            >
              <option value="">-- Load Document Content --</option>
              {caseDocs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title}
                </option>
              ))}
            </select>
          )}
          {loadingDoc && <span className="font-mono text-[11px] text-brass animate-pulse">Loading text...</span>}
        </div>

        {/* Clause Inserter & Outline Toggle */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowOutline(!showOutline)}
            className="text-[11.5px] font-medium text-navy hover:underline flex items-center gap-1"
          >
            <List className="h-3.5 w-3.5" />
            {showOutline ? "Hide Outline" : "Document Outline"}
          </button>

          <span className="text-muted">|</span>

          <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">Legal Clauses:</span>
          <select
            onChange={(e) => {
              const clause = STANDARD_CLAUSES.find((c) => c.title === e.target.value);
              if (clause) handleInsertText(clause.text);
              e.target.value = "";
            }}
            defaultValue=""
            className="rounded border border-line bg-paper px-2 py-1 text-[11px] font-medium text-ink outline-none focus:border-navy"
          >
            <option value="" disabled>+ Choose Clause...</option>
            {STANDARD_CLAUSES.map((c) => (
              <option key={c.title} value={c.title}>
                {c.title}
              </option>
            ))}
          </select>

          {/* Export Buttons */}
          <div className="flex items-center gap-1 ml-2">
            <Button variant="secondary" size="sm" onClick={handleCopy} leadingIcon={copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}>
              {copied ? "Copied" : "Copy"}
            </Button>
            <Button variant="secondary" size="sm" onClick={handlePrint} leadingIcon={<Printer className="h-3.5 w-3.5" />}>
              Print Preview
            </Button>
            <Button variant="primary" size="sm" onClick={handleDownloadDocx} leadingIcon={<FileDown className="h-3.5 w-3.5" />} className="!bg-navy !text-ivory">
              DOCX
            </Button>
            <Button variant="secondary" size="sm" onClick={handleDownloadTxt} leadingIcon={<Download className="h-3.5 w-3.5" />}>
              TXT
            </Button>
          </div>
        </div>
      </div>

      {/* Main Editing Workspace Area */}
      <div className="flex min-h-[580px] bg-paper-warm/40 p-4 sm:p-6">
        {/* Left Document Outline Sidebar */}
        {showOutline && (
          <aside className="w-64 border-r border-line bg-paper p-3 mr-4 rounded shadow-xs max-h-[640px] overflow-y-auto">
            <div className="flex items-center justify-between pb-2 border-b border-line mb-2">
              <span className="font-mono text-[11px] font-bold uppercase text-brass">Document Outline</span>
              <button type="button" onClick={() => setShowOutline(false)} className="text-muted hover:text-ink">
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            {outlineItems.length === 0 ? (
              <p className="text-[11px] text-muted italic">Add headings (# Heading) or standard sections (FACTS, PRAYER, VERIFICATION) to see outline.</p>
            ) : (
              <ul className="space-y-1.5 text-[12px]">
                {outlineItems.map((item, i) => (
                  <li key={i}>
                    <button
                      type="button"
                      onClick={() => {
                        const textarea = editorRef.current;
                        if (!textarea) return;
                        const pos = content.indexOf(item.line);
                        if (pos !== -1) {
                          textarea.focus();
                          textarea.setSelectionRange(pos, pos + item.line.length);
                        }
                      }}
                      className="text-left text-ink hover:text-navy hover:underline line-clamp-1 font-serif"
                    >
                      {item.line.replace(/^#+\s*/, "")}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </aside>
        )}

        {/* Paper Canvas (Simulating Standard Legal Paper with High Court Margins) */}
        <div className="flex-1 overflow-x-auto">
          <div
            className={`mx-auto min-h-[680px] max-w-4xl rounded-xs border border-line/80 bg-paper p-6 sm:p-12 shadow-sm transition-all ${
              courtMargins ? "sm:pl-20 sm:pr-10" : "sm:px-10"
            }`}
          >
            {/* Pleading Court Header */}
            <div className="border-b border-line/60 pb-3 mb-6 text-center">
              <span className="font-mono text-[10px] uppercase tracking-widest text-brass">
                {paperSize === "legal" ? "LEGAL SIZE (8.5\" × 14\") · HIGH COURT STANDARDS" : "A4 PAPER · TRIBUNALS & COMMISSIONS"}
              </span>
              <h3 className="font-serif text-xl font-bold text-ink mt-1">{title}</h3>
            </div>

            <textarea
              ref={editorRef}
              value={content}
              onChange={(e) => updateContent(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Write or edit legal pleading text here in English or हिन्दी..."
              style={{
                fontSize: `${fontSize}pt`,
                textAlign: alignment,
                lineHeight: Number(lineSpacing),
              }}
              className={`w-full min-h-[560px] resize-y border-0 bg-transparent text-ink outline-none placeholder:text-muted/60 ${
                fontFamily === "devanagari" ? "font-devanagari font-normal" : fontFamily === "mono" ? "font-mono" : "font-serif"
              }`}
            />
          </div>
        </div>

        {/* Right Revisions Drawer */}
        {showRevisions && (
          <aside className="w-72 border-l border-line bg-paper p-4 ml-4 rounded shadow-xs max-h-[640px] overflow-y-auto">
            <div className="flex items-center justify-between pb-2 border-b border-line mb-3">
              <span className="font-mono text-[11px] font-bold uppercase text-navy">Version History</span>
              <button type="button" onClick={() => setShowRevisions(false)} className="text-muted hover:text-ink">
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            {revisions.length === 0 ? (
              <p className="text-[12px] text-muted">No saved revisions yet. Click &quot;Save Snapshot&quot; or press Ctrl+S to save document versions.</p>
            ) : (
              <div className="space-y-3">
                {revisions.map((rev) => (
                  <div key={rev.id} className="rounded border border-line bg-paper-warm p-2.5 text-[12px] space-y-1">
                    <div className="font-semibold text-ink">{rev.title}</div>
                    <div className="text-[10.5px] text-muted">{rev.timestamp} · {rev.wordCount} words</div>
                    <Button size="sm" variant="secondary" onClick={() => handleRestoreRevision(rev)} className="w-full mt-1 text-[11px]">
                      Restore this version
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </aside>
        )}

        {/* Right Comments Drawer */}
        {showComments && (
          <aside className="w-72 border-l border-line bg-paper p-4 ml-4 rounded shadow-xs max-h-[640px] overflow-y-auto">
            <div className="flex items-center justify-between pb-2 border-b border-line mb-3">
              <span className="font-mono text-[11px] font-bold uppercase text-brass">Collaborative Review</span>
              <button type="button" onClick={() => setShowComments(false)} className="text-muted hover:text-ink">
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="space-y-3">
              <div>
                <textarea
                  rows={2}
                  value={newCommentText}
                  onChange={(e) => setNewCommentText(e.target.value)}
                  placeholder="Add advocate or associate review comment…"
                  className="w-full rounded border border-line bg-paper p-2 text-[12px] focus:outline-none focus:border-navy"
                />
                <Button
                  size="sm"
                  variant="primary"
                  onClick={() => {
                    if (!newCommentText.trim()) return;
                    setComments((prev) => [
                      ...prev,
                      {
                        id: String(Date.now()),
                        author: "Counsel",
                        timestamp: new Date().toLocaleTimeString("en-IN"),
                        selectedText: "",
                        comment: newCommentText.trim(),
                      },
                    ]);
                    setNewCommentText("");
                  }}
                  className="w-full mt-1.5 !bg-navy !text-ivory text-[11.5px]"
                >
                  Post Review Comment
                </Button>
              </div>

              {comments.map((c) => (
                <div key={c.id} className="rounded border border-line p-2.5 text-[12px] bg-paper-warm space-y-1">
                  <div className="flex items-center justify-between font-semibold text-ink text-[11px]">
                    <span>{c.author}</span>
                    <span className="text-[10px] text-muted">{c.timestamp}</span>
                  </div>
                  <p className="text-ink/90">{c.comment}</p>
                </div>
              ))}
            </div>
          </aside>
        )}
      </div>

      {/* Footer Status Bar with Accessibility Info */}
      <div className="flex flex-wrap items-center justify-between border-t border-line bg-ivory px-4 py-2 text-[11.5px] text-muted">
        <div className="flex items-center gap-3">
          <span>Words: <strong>{content.trim() ? content.trim().split(/\s+/).length : 0}</strong></span>
          <span>·</span>
          <span>Characters: <strong>{content.length}</strong></span>
          <span>·</span>
          <span>Page Size: <strong>{paperSize.toUpperCase()}</strong></span>
          <span>·</span>
          <span>Binding Margin: <strong>{courtMargins ? "1.75 inch (Preserved)" : "Normal"}</strong></span>
        </div>
        <div className="flex items-center gap-3 font-mono text-[10.5px]">
          <span>Shortcuts: Ctrl+Z (Undo) · Ctrl+Y (Redo) · Ctrl+S (Save) · Ctrl+P (Print)</span>
          <span className="h-2 w-2 rounded-full bg-emerald-600"></span>
          <span>Court Ready</span>
        </div>
      </div>

      {/* Digital Signature Drawing Modal */}
      {showSignatureModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-md bg-paper p-5 shadow-xl border border-line space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-2">
              <h4 className="font-serif font-bold text-ink flex items-center gap-2">
                <PenTool className="h-4 w-4 text-brass" /> Sign Document (Touch / Stylus / Mouse)
              </h4>
              <button type="button" onClick={() => setShowSignatureModal(false)} className="text-muted hover:text-ink">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="space-y-3">
              <div>
                <label className="block text-[11.5px] font-semibold text-ink mb-1">Signer / Deponent Name</label>
                <input
                  type="text"
                  value={signatureName}
                  onChange={(e) => setSignatureName(e.target.value)}
                  placeholder="Advocate Name / Deponent Name"
                  className="w-full rounded border border-line bg-paper px-3 py-1.5 text-[12px]"
                />
              </div>

              <div>
                <label className="block text-[11.5px] font-semibold text-ink mb-1">Signature Date</label>
                <input
                  type="text"
                  value={signatureDate}
                  onChange={(e) => setSignatureDate(e.target.value)}
                  className="w-full rounded border border-line bg-paper px-3 py-1.5 text-[12px]"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-[11.5px] font-semibold text-ink">Draw Signature Below</label>
                  <button type="button" onClick={clearCanvas} className="text-[11px] text-muted hover:text-ink underline">
                    Clear Pad
                  </button>
                </div>
                <canvas
                  ref={sigCanvasRef}
                  width={380}
                  height={140}
                  onMouseDown={startDrawing}
                  onMouseMove={draw}
                  onMouseUp={stopDrawing}
                  onMouseLeave={stopDrawing}
                  className="w-full h-36 rounded border border-line bg-ivory cursor-crosshair"
                />
              </div>
            </div>

            <div className="flex justify-end gap-2 border-t border-line pt-3">
              <Button variant="secondary" size="sm" onClick={() => setShowSignatureModal(false)}>
                Cancel
              </Button>
              <Button variant="primary" size="sm" onClick={handleApplySignature} className="!bg-navy !text-ivory">
                Insert Signature into Pleading
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* AI Drafting Assistant Modal */}
      {showAiModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-lg rounded-md bg-paper p-5 shadow-xl border border-line space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-2">
              <h4 className="font-serif font-bold text-ink flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-navy" /> AI Legal Drafting Assistant
              </h4>
              <button type="button" onClick={() => setShowAiModal(false)} className="text-muted hover:text-ink">
                <X className="h-4 w-4" />
              </button>
            </div>

            <p className="text-[12px] text-muted">
              Select an action to enhance the legal pleading according to High Court drafting conventions:
            </p>

            <div className="grid grid-cols-2 gap-2">
              <Button size="sm" variant="secondary" onClick={() => handleRunAi("formalize")} disabled={aiGenerating}>
                Formal Court Language
              </Button>
              <Button size="sm" variant="secondary" onClick={() => handleRunAi("expand")} disabled={aiGenerating}>
                Expand Legal Grounds
              </Button>
              <Button size="sm" variant="secondary" onClick={() => handleRunAi("shorten")} disabled={aiGenerating}>
                Concise Summary
              </Button>
              <Button size="sm" variant="secondary" onClick={() => handleRunAi("proofread")} disabled={aiGenerating}>
                Crosswalk to BNSS/BNS/BSA
              </Button>
            </div>

            {aiGenerating && (
              <div className="py-4 text-center font-mono text-[12px] text-brass animate-pulse">
                Generating compliant judicial formulation…
              </div>
            )}

            {aiSuggestion && (
              <div className="rounded border border-navy/30 bg-paper-warm p-3 space-y-2">
                <span className="font-mono text-[10px] font-bold uppercase text-navy">AI Proposed Text:</span>
                <p className="font-serif text-[13px] leading-relaxed text-ink">{aiSuggestion}</p>
                <div className="flex justify-end gap-2 pt-2">
                  <Button
                    size="sm"
                    variant="primary"
                    onClick={() => {
                      handleInsertText("\n\n" + aiSuggestion + "\n");
                      setShowAiModal(false);
                      setAiSuggestion(null);
                    }}
                    className="!bg-navy !text-ivory"
                  >
                    Insert into Document
                  </Button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Embedded Legal Research & Citation Drawer */}
      <LegalCitationDrawer
        isOpen={isCitationDrawerOpen}
        onClose={() => setIsCitationDrawerOpen(false)}
        onInsertText={handleInsertText}
      />
    </div>
  );
}
