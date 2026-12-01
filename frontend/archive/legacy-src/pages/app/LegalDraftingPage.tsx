import { useState } from "react";
import {
  Check,
  Copy,
  Download,
  Edit3,
  FileText,
  PenTool,
  Scale,
} from "lucide-react";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { LEGAL_DRAFT_TEMPLATES, type LegalDraftTemplate } from "@/utils/legalDraftTemplates";
import { BilingualDocumentEditor } from "@/components/drafting/BilingualDocumentEditor";

export default function LegalDraftingPage() {
  const [activeTab, setActiveTab] = useState<"drafter" | "editor">("drafter");
  const [selectedTemplate, setSelectedTemplate] = useState<LegalDraftTemplate>(LEGAL_DRAFT_TEMPLATES[0]);
  const [fieldValues, setFieldValues] = useState<Record<string, string>>({});
  const [draftLanguage, setDraftLanguage] = useState<"en" | "hi">("en");
  const [generatedDraft, setGeneratedDraft] = useState<string>("");
  const [editorContent, setEditorContent] = useState<string>("");
  const [copied, setCopied] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<string>("All");
  const [selectedJurisdiction] = useState<string>("All");

  const filteredTemplates = LEGAL_DRAFT_TEMPLATES.filter((tmpl) => {
    const matchesSearch =
      !searchQuery.trim() ||
      tmpl.titleEn.toLowerCase().includes(searchQuery.toLowerCase()) ||
      tmpl.titleHi.toLowerCase().includes(searchQuery.toLowerCase()) ||
      tmpl.actReference.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesCategory = selectedCategory === "All" || tmpl.category === selectedCategory;
    const matchesJurisdiction = selectedJurisdiction === "All" || tmpl.courtJurisdiction === selectedJurisdiction;
    return matchesSearch && matchesCategory && matchesJurisdiction;
  });

  const handleFieldChange = (id: string, value: string) => {
    setFieldValues((prev) => ({ ...prev, [id]: value }));
  };

  const handleGenerate = () => {
    const filled: Record<string, string> = {};
    selectedTemplate.fields.forEach((f) => {
      filled[f.id] = fieldValues[f.id] || f.defaultValue || "";
    });
    const draftText = selectedTemplate.generateDraft(filled, draftLanguage);
    setGeneratedDraft(draftText);
    setEditorContent(draftText);
  };

  const handleTransferToEditor = () => {
    if (!generatedDraft) handleGenerate();
    setActiveTab("editor");
  };

  const copyToClipboard = () => {
    if (!generatedDraft) return;
    navigator.clipboard.writeText(generatedDraft);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const downloadDraft = () => {
    if (!generatedDraft) return;
    const blob = new Blob([generatedDraft], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${selectedTemplate.id}-draft.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Indian Legal Drafting & Editor Studio"
        title="Court Pleadings & Document Studio"
        description="Structured drafting and live editing for High Court and District Court pleadings in Hindi and English. All statutory provisions conform to BNSS, BNS, BSA, CPC, and the Constitution of India."
      />

      {/* Primary Studio Tabs */}
      <div className="mt-6 flex border-b border-line">
        <button
          type="button"
          onClick={() => setActiveTab("drafter")}
          className={`flex items-center gap-2 border-b-2 px-6 py-3 font-serif text-[15px] font-semibold transition-colors ${
            activeTab === "drafter"
              ? "border-brass text-ink bg-paper"
              : "border-transparent text-muted hover:text-ink hover:border-line"
          }`}
        >
          <PenTool className="h-4 w-4 text-brass" />
          Pleading Generator (Courtbook Style)
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("editor")}
          className={`flex items-center gap-2 border-b-2 px-6 py-3 font-serif text-[15px] font-semibold transition-colors ${
            activeTab === "editor"
              ? "border-brass text-ink bg-paper"
              : "border-transparent text-muted hover:text-ink hover:border-line"
          }`}
        >
          <Edit3 className="h-4 w-4 text-navy" />
          Live Document Editor &amp; Modifier
          {editorContent && <span className="h-2 w-2 rounded-full bg-brass"></span>}
        </button>
      </div>

      {activeTab === "drafter" && (
        <div className="mt-6 grid min-w-0 gap-6 lg:grid-cols-[330px_1fr]">
          {/* Left: Template Selector */}
          <aside className="space-y-4">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-bold uppercase tracking-wider text-brass">
                Indian Pleading Categories
              </p>
              <span className="font-mono text-[10px] text-muted">{filteredTemplates.length} of {LEGAL_DRAFT_TEMPLATES.length} Types</span>
            </div>

            {/* Search and Filters */}
            <div className="space-y-2">
              <input
                type="text"
                placeholder="Search 30 templates or acts…"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full rounded border border-line bg-paper px-3 py-1.5 text-[12px] placeholder:text-muted focus:border-brass focus:outline-none"
              />
              <div className="flex flex-wrap gap-1">
                {["All", "Criminal", "Civil", "Constitutional", "Family", "Commercial", "Agreements", "Procedural"].map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setSelectedCategory(cat)}
                    className={`rounded px-2 py-0.5 text-[10px] font-medium transition-colors ${
                      selectedCategory === cat ? "bg-navy text-ivory" : "bg-paper-warm text-muted hover:text-ink"
                    }`}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2 max-h-[620px] overflow-y-auto pr-1">
              {filteredTemplates.map((tmpl) => {
                const active = selectedTemplate.id === tmpl.id;
                return (
                  <button
                    key={tmpl.id}
                    type="button"
                    onClick={() => {
                      setSelectedTemplate(tmpl);
                      setFieldValues({});
                      setGeneratedDraft("");
                    }}
                    className={`flex w-full flex-col rounded-[4px] border p-3 text-left transition-colors ${
                      active ? "border-brass bg-ivory shadow-xs" : "border-line bg-paper hover:border-brass/50"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-serif text-[14.5px] font-semibold text-ink leading-tight">
                        {tmpl.titleEn}
                      </span>
                      <span className="rounded bg-brass/10 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-brass shrink-0 ml-1">
                        {tmpl.category}
                      </span>
                    </div>
                    <div className="mt-1 flex items-center justify-between text-[10px] text-muted">
                      <span className="font-mono">{tmpl.actReference}</span>
                      <span className="italic">{tmpl.courtJurisdiction}</span>
                    </div>
                  </button>
                );
              })}
              {filteredTemplates.length === 0 && (
                <div className="rounded border border-dashed border-line p-4 text-center text-[12px] text-muted">
                  No templates match the selected filter.
                </div>
              )}
            </div>

            <div className="rounded border border-line bg-paper-warm p-4 text-[12px] text-muted space-y-1.5">
              <span className="font-semibold text-ink">Bilingual Compliance:</span>
              <p className="leading-relaxed">
                Generates verbatim court prayer, cause title, and statutory grounds in both formal English and High Court Devanagari Hindi.
              </p>
            </div>
          </aside>

          {/* Right: Form & Generated Output */}
          <div className="space-y-6">
            <section className="rounded-[4px] border border-line bg-paper p-5 sm:p-6 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
                <div>
                  <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-brass">
                    {selectedTemplate.category} PLEADING · {selectedTemplate.actReference}
                  </span>
                  <h3 className="mt-1 font-serif text-[1.4rem] font-bold text-ink">
                    {selectedTemplate.titleEn}
                  </h3>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-[12px] font-medium text-muted">Language:</span>
                  <div className="flex rounded border border-line bg-ivory p-0.5">
                    <button
                      type="button"
                      onClick={() => setDraftLanguage("en")}
                      className={`rounded px-2.5 py-1 text-[11px] font-medium transition-colors ${
                        draftLanguage === "en" ? "bg-navy text-ivory shadow-xs" : "text-muted hover:text-ink"
                      }`}
                    >
                      English
                    </button>
                    <button
                      type="button"
                      onClick={() => setDraftLanguage("hi")}
                      className={`rounded px-2.5 py-1 font-devanagari text-[12px] font-medium transition-colors ${
                        draftLanguage === "hi" ? "bg-navy text-ivory shadow-xs" : "text-muted hover:text-ink"
                      }`}
                    >
                      हिन्दी
                    </button>
                  </div>
                </div>
              </div>

              {/* Fields Grid */}
              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                {selectedTemplate.fields.map((field) => (
                  <div
                    key={field.id}
                    className={
                      field.id === "bailGrounds" ||
                      field.id === "prayer" ||
                      field.id === "preliminaryObjections" ||
                      field.id === "facts" ||
                      field.id === "subjectMatter"
                        ? "sm:col-span-2"
                        : ""
                    }
                  >
                    <label className="block text-[12px] font-medium text-ink">
                      {draftLanguage === "hi" ? field.labelHi : field.labelEn}
                    </label>
                    {field.id === "bailGrounds" ||
                    field.id === "prayer" ||
                    field.id === "preliminaryObjections" ||
                    field.id === "facts" ||
                    field.id === "subjectMatter" ? (
                      <textarea
                        rows={3}
                        value={fieldValues[field.id] ?? field.defaultValue ?? ""}
                        onChange={(e) => handleFieldChange(field.id, e.target.value)}
                        placeholder={field.placeholder}
                        className="field-input mt-1.5 w-full font-serif text-[13.5px] leading-relaxed"
                      />
                    ) : (
                      <input
                        type="text"
                        value={fieldValues[field.id] ?? field.defaultValue ?? ""}
                        onChange={(e) => handleFieldChange(field.id, e.target.value)}
                        placeholder={field.placeholder}
                        className="field-input mt-1.5 w-full text-[13px]"
                      />
                    )}
                  </div>
                ))}
              </div>

              <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-line/60 pt-4">
                <span className="text-[12px] text-muted">
                  Drafts follow standard formatting prescribed under the High Court Rules.
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    onClick={handleGenerate}
                    size="sm"
                    leadingIcon={<Scale className="h-4 w-4" />}
                    className="!bg-navy !text-ivory"
                  >
                    Generate Draft Pleading
                  </Button>
                </div>
              </div>
            </section>

            {/* Generated Draft Preview */}
            {generatedDraft && (
              <section className="rounded-[4px] border border-brass/50 bg-paper p-5 sm:p-6 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
                  <div className="flex items-center gap-2">
                    <FileText className="h-4 w-4 text-brass" />
                    <span className="font-serif text-[15px] font-bold text-ink">
                      Court-Ready Pleading Text
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={handleTransferToEditor}
                      leadingIcon={<Edit3 className="h-3.5 w-3.5" />}
                      className="!bg-brass !text-navy font-semibold"
                    >
                      Open in Live Editor
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={copyToClipboard}
                      leadingIcon={copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                    >
                      {copied ? "Copied" : "Copy"}
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={downloadDraft}
                      leadingIcon={<Download className="h-3.5 w-3.5" />}
                    >
                      Download
                    </Button>
                  </div>
                </div>
                <pre className="mt-4 max-h-[500px] overflow-auto whitespace-pre-wrap rounded border border-line bg-paper-warm p-4 font-serif text-[14.5px] leading-relaxed text-ink">
                  {generatedDraft}
                </pre>
              </section>
            )}
          </div>
        </div>
      )}

      {activeTab === "editor" && (
        <div className="mt-6 space-y-4">
          <div className="flex items-center justify-between">
            <p className="text-[12.5px] text-muted">
              Live Indian legal editor with 1.5&quot; court margins, custom clauses, and document modification.
            </p>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setActiveTab("drafter")}
              leadingIcon={<PenTool className="h-3.5 w-3.5" />}
            >
              Back to Generator
            </Button>
          </div>
          <BilingualDocumentEditor
            initialContent={editorContent || generatedDraft}
            documentTitle={selectedTemplate.titleEn}
            onContentChange={setEditorContent}
          />
        </div>
      )}
    </ContentContainer>
  );
}
