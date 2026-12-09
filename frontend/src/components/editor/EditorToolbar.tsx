import React, { useRef, useState } from "react";
import type { Editor } from "@tiptap/react";
import {
  AlignCenter,
  AlignJustify,
  AlignLeft,
  AlignRight,
  Bold,
  BookMarked,
  Calendar,
  ChevronDown,
  Columns,
  FilePlus,
  Heading1,
  Heading2,
  Highlighter,
  ImagePlus,
  Indent,
  Italic,
  Link2,
  List,
  ListOrdered,
  Merge,
  Minus,
  Outdent,
  PaintBucket,
  PenTool,
  PlusSquare,
  Quote,
  RemoveFormatting,
  Rows,
  Search,
  Settings,
  SlidersHorizontal,
  Split,
  SquareCode,
  Strikethrough,
  Subscript as SubscriptIcon,
  Superscript as SuperscriptIcon,
  Table as TableIcon,
  Trash2,
  Type,
  Underline as UnderlineIcon,
} from "lucide-react";
import { LEGAL_TABLE_PRESETS, SPECIAL_CHARACTERS, buildPresetTableNode } from "./legalTablePresets";

interface EditorToolbarProps {
  editor: Editor | null;
  onAddPage: () => void;
  onOpenPageSetup: () => void;
  onOpenHeaderFooter: (tab?: "header" | "footer" | "pageNumbers") => void;
  onOpenDrawSignature: () => void;
  onUploadImage: (file: File, asSignature?: boolean) => Promise<void>;
  onInsertLink: () => void;
  onInsertFootnote: (kind: "footnote" | "endnote") => void;
  onOpenFindReplace?: () => void;
  uiLanguage?: "en" | "hi" | "bilingual";
  onError: (msg: string) => void;
}

export const EditorToolbar: React.FC<EditorToolbarProps> = ({
  editor,
  onAddPage,
  onOpenPageSetup,
  onOpenHeaderFooter,
  onOpenDrawSignature,
  onUploadImage,
  onInsertLink,
  onInsertFootnote,
  onOpenFindReplace,
  uiLanguage = "en",
}) => {
  const hindi = uiLanguage === "hi";
  const [openMenu, setOpenMenu] = useState<"paragraph" | "legal" | "table" | "insert" | "highlight" | "color" | null>(null);
  const [gridHover, setGridHover] = useState<{ r: number; c: number }>({ r: 3, c: 3 });
  const [lineSpacingCustom, setLineSpacingCustom] = useState("1.5");
  const [spaceBefore, setSpaceBefore] = useState("0");
  const [spaceAfter, setSpaceAfter] = useState("6");
  const [firstIndent, setFirstIndent] = useState("0");
  const [hangingIndent, setHangingIndent] = useState("0");

  const imgInputRef = useRef<HTMLInputElement>(null);
  const sigImgInputRef = useRef<HTMLInputElement>(null);

  if (!editor) return null;

  const isInTable = editor.isActive("table");
  const isImageSelected = editor.isActive("image");

  const toggleMenu = (m: typeof openMenu) => setOpenMenu((cur) => (cur === m ? null : m));

  const applyParagraphSettings = () => {
    const lh = Number(lineSpacingCustom);
    if (Number.isFinite(lh) && lh >= 0.8 && lh <= 4) {
      editor.chain().focus().setLineHeightAttr(String(lh)).run();
    }
    editor
      .chain()
      .focus()
      .setParagraphSpacing({
        spaceBefore: Number(spaceBefore) || 0,
        spaceAfter: Number(spaceAfter) || 0,
      })
      .setParagraphIndent({
        firstLineIndent: Number(firstIndent) || 0,
        hangingIndent: Number(hangingIndent) || 0,
      })
      .run();
  };

  return (
    <div className="sticky top-0 z-20 border-b border-line bg-ivory/95 px-3 py-2 backdrop-blur-xs">
      <div className="flex flex-wrap items-center gap-1">
        {/* Font Family & Size */}
        <select
          aria-label="Font family"
          value={editor.getAttributes("textStyle").fontFamily || "Georgia"}
          onChange={(e) => {
            editor.chain().focus().setFontFamily(e.target.value).run();
          }}
          className="rounded border border-line bg-white px-2 py-1 text-xs text-ink"
        >
          <option value="Georgia">Georgia</option>
          <option value="Times New Roman">Times New Roman</option>
          <option value="Garamond">Garamond</option>
          <option value="Noto Serif Devanagari">Devanagari Serif</option>
          <option value="Noto Sans Devanagari">Devanagari Sans</option>
          <option value="Arial">Arial</option>
        </select>

        <select
          aria-label="Font size"
          value={editor.getAttributes("textStyle").fontSize || "12pt"}
          onChange={(e) => editor.chain().focus().setFontSize(e.target.value).run()}
          className="rounded border border-line bg-white px-2 py-1 text-xs text-ink"
        >
          {["8pt", "9pt", "10pt", "11pt", "12pt", "14pt", "16pt", "18pt", "20pt", "22pt", "24pt", "28pt", "32pt", "36pt", "40pt", "48pt", "56pt", "64pt", "72pt"].map((sz) => (
            <option key={sz} value={sz}>
              {sz}
            </option>
          ))}
        </select>

        <span className="mx-1 h-4 w-px bg-line" aria-hidden />

        {/* Basic Text Marks */}
        {[
          { label: "Bold (Ctrl+B)", active: editor.isActive("bold"), icon: Bold, run: () => editor.chain().focus().toggleBold().run() },
          { label: "Italic (Ctrl+I)", active: editor.isActive("italic"), icon: Italic, run: () => editor.chain().focus().toggleItalic().run() },
          { label: "Underline (Ctrl+U)", active: editor.isActive("underline"), icon: UnderlineIcon, run: () => editor.chain().focus().toggleUnderline().run() },
          { label: "Strikethrough", active: editor.isActive("strike"), icon: Strikethrough, run: () => editor.chain().focus().toggleStrike().run() },
          { label: "Superscript", active: editor.isActive("superscript"), icon: SuperscriptIcon, run: () => editor.chain().focus().toggleSuperscript().run() },
          { label: "Subscript", active: editor.isActive("subscript"), icon: SubscriptIcon, run: () => editor.chain().focus().toggleSubscript().run() },
        ].map(({ label, active, icon: Icon, run }) => (
          <button
            key={label}
            type="button"
            title={label}
            aria-label={label}
            onMouseDown={(e) => e.preventDefault()}
            onClick={run}
            className={`rounded p-1.5 transition ${active ? "bg-courtroom text-white" : "text-ink hover:bg-parchment"}`}
          >
            <Icon className="h-3.5 w-3.5" />
          </button>
        ))}

        {/* Text Color */}
        <div className="relative">
          <button
            type="button"
            title="Text color"
            aria-label="Text color"
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => toggleMenu("color")}
            className="flex items-center gap-0.5 rounded p-1.5 text-ink hover:bg-parchment"
          >
            <Type className="h-3.5 w-3.5" />
            <ChevronDown className="h-3 w-3" />
          </button>
          {openMenu === "color" && (
            <div className="absolute left-0 top-full z-30 mt-1 flex items-center gap-1.5 rounded-lg border border-line bg-paper p-2 shadow-paper-lg">
              {["#0f172a", "#1e293b", "#70502b", "#8c3a32", "#1d4ed8", "#15803d", "#64748b"].map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-label={`Text color ${c}`}
                  onClick={() => {
                    editor.chain().focus().setColor(c).run();
                    setOpenMenu(null);
                  }}
                  className="h-5 w-5 rounded-full border border-slate-300"
                  style={{ backgroundColor: c }}
                />
              ))}
              <button
                type="button"
                onClick={() => {
                  editor.chain().focus().unsetColor().run();
                  setOpenMenu(null);
                }}
                className="rounded border border-line px-1.5 py-0.5 text-[11px] text-ink"
              >
                Reset
              </button>
            </div>
          )}
        </div>

        {/* Highlight Color */}
        <div className="relative">
          <button
            type="button"
            title="Highlight color"
            aria-label="Highlight color"
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => toggleMenu("highlight")}
            className={`flex items-center gap-0.5 rounded p-1.5 ${editor.isActive("highlight") ? "bg-amber-200 text-ink" : "text-ink hover:bg-parchment"}`}
          >
            <Highlighter className="h-3.5 w-3.5" />
            <ChevronDown className="h-3 w-3" />
          </button>
          {openMenu === "highlight" && (
            <div className="absolute left-0 top-full z-30 mt-1 flex items-center gap-1.5 rounded-lg border border-line bg-paper p-2 shadow-paper-lg">
              {["#fef08a", "#bbf7d0", "#bae6fd", "#fbcfe8", "#fed7aa"].map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-label={`Highlight ${c}`}
                  onClick={() => {
                    editor.chain().focus().toggleHighlight({ color: c }).run();
                    setOpenMenu(null);
                  }}
                  className="h-5 w-5 rounded-full border border-slate-300"
                  style={{ backgroundColor: c }}
                />
              ))}
              <button
                type="button"
                onClick={() => {
                  editor.chain().focus().unsetHighlight().run();
                  setOpenMenu(null);
                }}
                className="rounded border border-line px-1.5 py-0.5 text-[11px] text-ink"
              >
                Clear
              </button>
            </div>
          )}
        </div>

        <button
          type="button"
          title="Clear formatting"
          aria-label="Clear formatting"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => editor.chain().focus().unsetAllMarks().clearNodes().run()}
          className="rounded p-1.5 text-ink hover:bg-parchment"
        >
          <RemoveFormatting className="h-3.5 w-3.5" />
        </button>

        <span className="mx-1 h-4 w-px bg-line" aria-hidden />

        {/* Alignment */}
        {[
          { align: "left", label: "Align Left", icon: AlignLeft },
          { align: "center", label: "Align Center", icon: AlignCenter },
          { align: "right", label: "Align Right", icon: AlignRight },
          { align: "justify", label: "Justify", icon: AlignJustify },
        ].map(({ align, label, icon: Icon }) => (
          <button
            key={align}
            type="button"
            title={label}
            aria-label={label}
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => editor.chain().focus().setTextAlign(align).run()}
            className={`rounded p-1.5 ${editor.isActive({ textAlign: align }) ? "bg-courtroom text-white" : "text-ink hover:bg-parchment"}`}
          >
            <Icon className="h-3.5 w-3.5" />
          </button>
        ))}

        <span className="mx-1 h-4 w-px bg-line" aria-hidden />

        {/* Lists & Indentation */}
        <button
          type="button"
          title="Bulleted list"
          aria-label="Bulleted list"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => editor.chain().focus().toggleBulletList().run()}
          className={`rounded p-1.5 ${editor.isActive("bulletList") ? "bg-courtroom text-white" : "text-ink hover:bg-parchment"}`}
        >
          <List className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          title="Numbered list"
          aria-label="Numbered list"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => editor.chain().focus().toggleOrderedList().run()}
          className={`rounded p-1.5 ${editor.isActive("orderedList") ? "bg-courtroom text-white" : "text-ink hover:bg-parchment"}`}
        >
          <ListOrdered className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          title="Increase indent"
          aria-label="Increase indent"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => editor.chain().focus().increaseIndent().run()}
          className="rounded p-1.5 text-ink hover:bg-parchment"
        >
          <Indent className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          title="Decrease indent"
          aria-label="Decrease indent"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => editor.chain().focus().decreaseIndent().run()}
          className="rounded p-1.5 text-ink hover:bg-parchment"
        >
          <Outdent className="h-3.5 w-3.5" />
        </button>

        <span className="mx-1 h-4 w-px bg-line" aria-hidden />

        {/* Paragraph & Line Spacing Dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() => toggleMenu("paragraph")}
            className="inline-flex items-center gap-1 rounded border border-line bg-white px-2 py-1 text-xs font-medium text-ink hover:bg-parchment"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Spacing & Indent
          </button>
          {openMenu === "paragraph" && (
            <div className="absolute left-0 top-full z-30 mt-1 w-72 rounded-xl border border-line bg-paper p-3 shadow-paper-lg text-xs">
              <p className="mb-2 font-semibold text-ink">Line Spacing</p>
              <div className="flex flex-wrap gap-1">
                {["1.0", "1.15", "1.5", "2.0"].map((lh) => (
                  <button
                    key={lh}
                    type="button"
                    onClick={() => {
                      setLineSpacingCustom(lh);
                      editor.chain().focus().setLineHeightAttr(lh).run();
                    }}
                    className="rounded border border-line bg-white px-2 py-1 hover:bg-ivory"
                  >
                    {lh}
                  </button>
                ))}
                <input
                  type="number"
                  step="0.05"
                  min="0.8"
                  max="3.5"
                  value={lineSpacingCustom}
                  onChange={(e) => setLineSpacingCustom(e.target.value)}
                  className="w-14 rounded border border-line bg-white px-1.5 py-1"
                />
              </div>

              <div className="mt-3 grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] text-muted">Space Before (pt)</label>
                  <input
                    type="number"
                    min={0}
                    max={72}
                    value={spaceBefore}
                    onChange={(e) => setSpaceBefore(e.target.value)}
                    className="mt-0.5 w-full rounded border border-line bg-white px-2 py-1"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-muted">Space After (pt)</label>
                  <input
                    type="number"
                    min={0}
                    max={72}
                    value={spaceAfter}
                    onChange={(e) => setSpaceAfter(e.target.value)}
                    className="mt-0.5 w-full rounded border border-line bg-white px-2 py-1"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-muted">First-Line Indent (pt)</label>
                  <input
                    type="number"
                    min={0}
                    max={120}
                    value={firstIndent}
                    onChange={(e) => setFirstIndent(e.target.value)}
                    className="mt-0.5 w-full rounded border border-line bg-white px-2 py-1"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-muted">Hanging Indent (pt)</label>
                  <input
                    type="number"
                    min={0}
                    max={120}
                    value={hangingIndent}
                    onChange={(e) => setHangingIndent(e.target.value)}
                    className="mt-0.5 w-full rounded border border-line bg-white px-2 py-1"
                  />
                </div>
              </div>

              <div className="mt-3 flex flex-col gap-1.5 border-t border-line pt-2">
                <button
                  type="button"
                  onClick={() => editor.chain().focus().toggleKeepWithNext().run()}
                  className="rounded border border-line bg-ivory/60 px-2.5 py-1 text-left font-medium hover:bg-parchment"
                >
                  Toggle Keep With Next Paragraph
                </button>
                <button
                  type="button"
                  onClick={() => editor.chain().focus().togglePageBreakBefore().run()}
                  className="rounded border border-line bg-ivory/60 px-2.5 py-1 text-left font-medium hover:bg-parchment"
                >
                  Toggle Page Break Before Section
                </button>
              </div>

              <div className="mt-3 flex justify-end gap-1.5">
                <button
                  type="button"
                  onClick={() => setOpenMenu(null)}
                  className="rounded border border-line px-2.5 py-1"
                >
                  Close
                </button>
                <button
                  type="button"
                  onClick={() => {
                    applyParagraphSettings();
                    setOpenMenu(null);
                  }}
                  className="rounded bg-courtroom px-3 py-1 font-semibold text-white"
                >
                  Apply
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Legal Formatting Dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() => toggleMenu("legal")}
            className="inline-flex items-center gap-1 rounded border border-line bg-white px-2 py-1 text-xs font-medium text-ink hover:bg-parchment"
          >
            <BookMarked className="h-3.5 w-3.5 text-courtroom" />
            Legal Styles
            <ChevronDown className="h-3 w-3" />
          </button>
          {openMenu === "legal" && (
            <div className="absolute left-0 top-full z-30 mt-1 w-64 rounded-xl border border-line bg-paper p-2 shadow-paper-lg text-xs">
              <p className="px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-muted">Headings & Blocks</p>
              <button
                type="button"
                onClick={() => {
                  editor.chain().focus().toggleHeading({ level: 1 }).run();
                  setOpenMenu(null);
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <Heading1 className="h-3.5 w-3.5" /> Legal Heading / Cause Title (H1)
              </button>
              <button
                type="button"
                onClick={() => {
                  editor.chain().focus().toggleHeading({ level: 2 }).run();
                  setOpenMenu(null);
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <Heading2 className="h-3.5 w-3.5" /> Section Subheading (H2)
              </button>
              <button
                type="button"
                onClick={() => {
                  editor.chain().focus().toggleBlockquote().run();
                  setOpenMenu(null);
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <Quote className="h-3.5 w-3.5" /> Block Quotation
              </button>
              <button
                type="button"
                onClick={() => {
                  editor
                    .chain()
                    .focus()
                    .insertContent('<span style="font-style: italic; color: #493225;">[Case Citation, (Year) Vol SCC Page]</span> ')
                    .run();
                  setOpenMenu(null);
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <BookMarked className="h-3.5 w-3.5" /> Insert Case Citation Format
              </button>

              <p className="mt-2 px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-muted">Clause Numbering</p>
              {([
                ["decimal", "1, 2, 3 — Numbered Paragraphs"],
                ["legal-clause", "Clause 1, Clause 2 — Numbered Clauses"],
                ["lower-alpha", "(a), (b), (c) — Subclauses"],
                ["upper-alpha", "A, B, C — Alphabetical"],
                ["lower-roman", "i, ii, iii — Lower Roman"],
                ["upper-roman", "I, II, III — Upper Roman"],
              ] as const).map(([style, label]) => (
                <button
                  key={style}
                  type="button"
                  onClick={() => {
                    editor.chain().focus().setLegalListStyle(style).run();
                    setOpenMenu(null);
                  }}
                  className="block w-full rounded px-2 py-1 text-left hover:bg-ivory"
                >
                  {label}
                </button>
              ))}

              <p className="mt-2 px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-muted">Notes & Signatories</p>
              <button
                type="button"
                onClick={() => {
                  setOpenMenu(null);
                  onInsertFootnote("footnote");
                }}
                className="block w-full rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                Insert Footnote
              </button>
              <button
                type="button"
                onClick={() => {
                  setOpenMenu(null);
                  onInsertFootnote("endnote");
                }}
                className="block w-full rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                Insert Endnote
              </button>
              <button
                type="button"
                onClick={() => {
                  editor.chain().focus().insertSignatureBlock().run();
                  setOpenMenu(null);
                }}
                className="block w-full rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                Insert Signature Block
              </button>
              <button
                type="button"
                onClick={() => {
                  const today = new Date().toLocaleDateString("en-IN", { day: "2-digit", month: "long", year: "numeric" });
                  editor.chain().focus().insertContent(`<p><strong>Place:</strong> __________ &nbsp;&nbsp;|&nbsp;&nbsp; <strong>Date:</strong> ${today}</p>`).run();
                  setOpenMenu(null);
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <Calendar className="h-3.5 w-3.5" /> Date & Place Field
              </button>
            </div>
          )}
        </div>

        {/* Table Menu */}
        <div className="relative">
          <button
            type="button"
            onClick={() => toggleMenu("table")}
            className="inline-flex items-center gap-1 rounded border border-line bg-white px-2 py-1 text-xs font-medium text-ink hover:bg-parchment"
          >
            <TableIcon className="h-3.5 w-3.5 text-courtroom" />
            Table
            <ChevronDown className="h-3 w-3" />
          </button>
          {openMenu === "table" && (
            <div className="absolute left-0 top-full z-30 mt-1 w-72 rounded-xl border border-line bg-paper p-3 shadow-paper-lg text-xs">
              <p className="mb-1.5 font-semibold text-ink">
                Insert Table ({gridHover.r} × {gridHover.c})
              </p>
              <div className="grid grid-cols-8 gap-1 rounded border border-line bg-ivory/40 p-2">
                {Array.from({ length: 6 }).map((_, rIdx) =>
                  Array.from({ length: 8 }).map((__, cIdx) => {
                    const r = rIdx + 1;
                    const c = cIdx + 1;
                    const active = r <= gridHover.r && c <= gridHover.c;
                    return (
                      <button
                        key={`${r}-${c}`}
                        type="button"
                        aria-label={`Insert ${r} by ${c} table`}
                        onMouseEnter={() => setGridHover({ r, c })}
                        onClick={() => {
                          editor.chain().focus().insertTable({ rows: r, cols: c, withHeaderRow: true }).run();
                          setOpenMenu(null);
                        }}
                        className={`h-4 w-4 rounded-xs border ${active ? "border-courtroom bg-courtroom/80" : "border-slate-300 bg-white"}`}
                      />
                    );
                  })
                )}
              </div>

              <p className="mt-3 mb-1.5 font-semibold text-ink">Legal Table Presets</p>
              <div className="max-h-48 space-y-1 overflow-y-auto">
                {LEGAL_TABLE_PRESETS.map((preset) => (
                  <button
                    key={preset.id}
                    type="button"
                    onClick={() => {
                      editor.chain().focus().insertContent(buildPresetTableNode(preset)).run();
                      setOpenMenu(null);
                    }}
                    className="block w-full rounded border border-line-soft bg-white px-2.5 py-1.5 text-left hover:border-brass hover:bg-ivory"
                  >
                    <p className="font-semibold text-ink">{preset.label}</p>
                    <p className="text-[10px] text-muted">{preset.description}</p>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Insert Menu */}
        <div className="relative">
          <button
            type="button"
            onClick={() => toggleMenu("insert")}
            className="inline-flex items-center gap-1 rounded border border-line bg-white px-2 py-1 text-xs font-medium text-ink hover:bg-parchment"
          >
            <PlusSquare className="h-3.5 w-3.5 text-courtroom" />
            Insert
            <ChevronDown className="h-3 w-3" />
          </button>
          {openMenu === "insert" && (
            <div className="absolute left-0 top-full z-30 mt-1 w-64 rounded-xl border border-line bg-paper p-2 shadow-paper-lg text-xs">
              <button
                type="button"
                onClick={() => {
                  setOpenMenu(null);
                  imgInputRef.current?.click();
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <ImagePlus className="h-3.5 w-3.5" /> Image Upload
              </button>
              <button
                type="button"
                onClick={() => {
                  editor.chain().focus().insertTextBox().run();
                  setOpenMenu(null);
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <SquareCode className="h-3.5 w-3.5" /> Text Box / Callout
              </button>
              <button
                type="button"
                onClick={() => {
                  editor.chain().focus().setHorizontalRule().run();
                  setOpenMenu(null);
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <Minus className="h-3.5 w-3.5" /> Horizontal Line
              </button>
              <button
                type="button"
                onClick={() => {
                  setOpenMenu(null);
                  onAddPage();
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <FilePlus className="h-3.5 w-3.5" /> Page Break
              </button>
              <button
                type="button"
                onClick={() => {
                  setOpenMenu(null);
                  onInsertLink();
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <Link2 className="h-3.5 w-3.5" /> Hyperlink (Ctrl+K)
              </button>
              <button
                type="button"
                onClick={() => {
                  setOpenMenu(null);
                  onOpenDrawSignature();
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <PenTool className="h-3.5 w-3.5" /> Draw Signature
              </button>
              <button
                type="button"
                onClick={() => {
                  setOpenMenu(null);
                  sigImgInputRef.current?.click();
                }}
                className="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left hover:bg-ivory"
              >
                <ImagePlus className="h-3.5 w-3.5" /> Upload Signature Image
              </button>

              <p className="mt-2 px-2 py-1 text-[10px] font-bold uppercase tracking-wider text-muted">Special Characters</p>
              <div className="grid grid-cols-8 gap-1 px-1 pb-1">
                {SPECIAL_CHARACTERS.map((ch) => (
                  <button
                    key={ch}
                    type="button"
                    onClick={() => {
                      editor.chain().focus().insertContent(ch).run();
                      setOpenMenu(null);
                    }}
                    className="rounded border border-line-soft bg-white py-1 text-center font-serif hover:bg-ivory"
                  >
                    {ch}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        <input
          ref={imgInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void onUploadImage(f, false);
            e.target.value = "";
          }}
        />
        <input
          ref={sigImgInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void onUploadImage(f, true);
            e.target.value = "";
          }}
        />

        <span className="mx-1 h-4 w-px bg-line" aria-hidden />

        {/* Page Actions */}
        {onOpenFindReplace && (
          <button
            type="button"
            title="Ctrl+F / Ctrl+H"
            onClick={onOpenFindReplace}
            className="inline-flex items-center gap-1 rounded border border-line bg-white px-2 py-1 text-xs font-medium text-ink hover:bg-parchment"
          >
            <Search className="h-3.5 w-3.5" />
            {hindi ? "खोजें और बदलें" : "Find & Replace"}
          </button>
        )}
        <button
          type="button"
          onClick={onAddPage}
          className="inline-flex items-center gap-1 rounded border border-brass/50 bg-copper-soft/50 px-2.5 py-1 text-xs font-semibold text-courtroom hover:bg-copper-soft"
        >
          <FilePlus className="h-3.5 w-3.5" />
          {hindi ? "नया पृष्ठ" : "Add Page"}
        </button>
        <button
          type="button"
          onClick={onOpenPageSetup}
          className="inline-flex items-center gap-1 rounded border border-line bg-white px-2 py-1 text-xs font-medium text-ink hover:bg-parchment"
        >
          <Settings className="h-3.5 w-3.5" />
          {hindi ? "पृष्ठ सेटअप" : "Page Setup"}
        </button>
        <button
          type="button"
          onClick={() => onOpenHeaderFooter("header")}
          className="rounded border border-line bg-white px-2 py-1 text-xs font-medium text-ink hover:bg-parchment"
        >
          {hindi ? "हेडर व फुटर" : "Header & Footer"}
        </button>
        <button
          type="button"
          onClick={() => onOpenHeaderFooter("pageNumbers")}
          className="rounded border border-line bg-white px-2 py-1 text-xs font-medium text-ink hover:bg-parchment"
        >
          {hindi ? "पृष्ठ संख्या" : "Page Numbers"}
        </button>
      </div>

      {/* Contextual Table Toolbar */}
      {isInTable && (
        <div className="mt-1.5 flex flex-wrap items-center gap-1 rounded-lg border border-brass/40 bg-white px-2.5 py-1.5 text-[11px]">
          <span className="mr-1 font-semibold uppercase tracking-wider text-courtroom">Table:</span>
          <button type="button" onClick={() => editor.chain().focus().addRowBefore().run()} className="inline-flex items-center gap-1 rounded border border-line px-2 py-0.5 hover:bg-ivory">
            <Rows className="h-3 w-3" /> +Row Above
          </button>
          <button type="button" onClick={() => editor.chain().focus().addRowAfter().run()} className="rounded border border-line px-2 py-0.5 hover:bg-ivory">
            +Row Below
          </button>
          <button type="button" onClick={() => editor.chain().focus().deleteRow().run()} className="rounded border border-line px-2 py-0.5 text-danger hover:bg-danger-soft">
            -Row
          </button>
          <button type="button" onClick={() => editor.chain().focus().addColumnBefore().run()} className="inline-flex items-center gap-1 rounded border border-line px-2 py-0.5 hover:bg-ivory">
            <Columns className="h-3 w-3" /> +Col Left
          </button>
          <button type="button" onClick={() => editor.chain().focus().addColumnAfter().run()} className="rounded border border-line px-2 py-0.5 hover:bg-ivory">
            +Col Right
          </button>
          <button type="button" onClick={() => editor.chain().focus().deleteColumn().run()} className="rounded border border-line px-2 py-0.5 text-danger hover:bg-danger-soft">
            -Col
          </button>
          <button type="button" onClick={() => editor.chain().focus().mergeCells().run()} className="inline-flex items-center gap-1 rounded border border-line px-2 py-0.5 hover:bg-ivory">
            <Merge className="h-3 w-3" /> Merge
          </button>
          <button type="button" onClick={() => editor.chain().focus().splitCell().run()} className="inline-flex items-center gap-1 rounded border border-line px-2 py-0.5 hover:bg-ivory">
            <Split className="h-3 w-3" /> Split
          </button>
          <button type="button" onClick={() => editor.chain().focus().toggleHeaderRow().run()} className="rounded border border-line px-2 py-0.5 hover:bg-ivory">
            Header Row
          </button>
          <button type="button" onClick={() => editor.chain().focus().setCellAttribute("textAlign", "left").run()} className="rounded border border-line px-1.5 py-0.5 hover:bg-ivory">L</button>
          <button type="button" onClick={() => editor.chain().focus().setCellAttribute("textAlign", "center").run()} className="rounded border border-line px-1.5 py-0.5 hover:bg-ivory">C</button>
          <button type="button" onClick={() => editor.chain().focus().setCellAttribute("textAlign", "right").run()} className="rounded border border-line px-1.5 py-0.5 hover:bg-ivory">R</button>
          <button
            type="button"
            onClick={() => editor.chain().focus().setCellAttribute("backgroundColor", "#f8fafc").run()}
            className="inline-flex items-center gap-1 rounded border border-line px-2 py-0.5 hover:bg-ivory"
          >
            <PaintBucket className="h-3 w-3" /> Tint Cell
          </button>
          <button
            type="button"
            onClick={() => editor.chain().focus().setCellAttribute("cellPadding", 10).run()}
            className="rounded border border-line px-2 py-0.5 hover:bg-ivory"
          >
            Pad+
          </button>
          <button
            type="button"
            onClick={() => editor.chain().focus().deleteTable().run()}
            className="ml-auto inline-flex items-center gap-1 rounded border border-danger/30 px-2 py-0.5 text-danger hover:bg-danger-soft"
          >
            <Trash2 className="h-3 w-3" /> Delete Table
          </button>
        </div>
      )}

      {/* Contextual Image Resize & Align Bar */}
      {isImageSelected && (
        <div className="mt-1.5 flex flex-wrap items-center gap-1.5 rounded-lg border border-brass/40 bg-white px-2.5 py-1.5 text-[11px]">
          <span className="font-semibold uppercase tracking-wider text-courtroom">Image:</span>
          {["25%", "50%", "75%", "100%"].map((w) => (
            <button
              key={w}
              type="button"
              onClick={() => editor.chain().focus().updateAttributes("image", { width: w }).run()}
              className="rounded border border-line px-2 py-0.5 hover:bg-ivory"
            >
              {w}
            </button>
          ))}
          <span className="mx-1 h-3 w-px bg-line" />
          {(["left", "center", "right"] as const).map((al) => (
            <button
              key={al}
              type="button"
              onClick={() => editor.chain().focus().updateAttributes("image", { align: al }).run()}
              className="rounded border border-line px-2 py-0.5 capitalize hover:bg-ivory"
            >
              {al}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
