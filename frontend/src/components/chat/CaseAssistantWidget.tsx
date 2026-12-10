import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import {
  BookOpen,
  Bot,
  Check,
  Copy,
  ExternalLink,
  FileCheck2,
  FileText,
  Globe,
  Network,
  RotateCcw,
  Scale,
  Send,
  Tag,
  X,
  Zap,
} from "lucide-react";
import { chatApi, type ChatFilterMode } from "@/api/chat";
import type { ChatMessage, CaseDetail, Citation } from "@/api/types";
import { useLanguage } from "@/services/preferences";
import { cn } from "@/utils/cn";
import { CitationBadge } from "@/components/legal/Badges";
import { SafeMarkdown } from "@/components/chat/safeMarkdown";
import { ClaudeThinkingIndicator } from "@/components/chat/ClaudeThinkingIndicator";
import {
  getEnhancedCaseAnalysis,
} from "@/services/legalAnalysisService";

interface ExtendedChatMessage extends ChatMessage {
  followUpSuggestions?: string[];
  isAnalysisSummary?: boolean;
}

interface CaseAssistantWidgetProps {
  caseDetail: CaseDetail;
}

export function CaseAssistantWidget({ caseDetail }: CaseAssistantWidgetProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [language] = useLanguage();
  const [mode, setMode] = useState<ChatFilterMode>("all");
  const [messages, setMessages] = useState<ExtendedChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [showLatest, setShowLatest] = useState(false);
  const [widgetProgress, setWidgetProgress] = useState<string[]>([]);

  const messagesFeedRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const scrollToBottom = () => {
    if (messagesFeedRef.current) messagesFeedRef.current.scrollTop = messagesFeedRef.current.scrollHeight;
  };

  useEffect(() => {
    if (isOpen) {
      const feed = messagesFeedRef.current;
      if (feed) setShowLatest(feed.scrollHeight - feed.scrollTop - feed.clientHeight > 96);
      inputRef.current?.focus();
    }
  }, [isOpen, messages.length]);

  const updateMessagesPosition = () => {
    const feed = messagesFeedRef.current;
    if (feed) {
      setShowLatest(feed.scrollHeight - feed.scrollTop - feed.clientHeight > 96);
    }
  };

  const resetChat = () => {
    setMessages([]);
    setDraft("");
  };

  const copyAnswer = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      setCopiedId(null);
    }
  };

  // Helper to extract follow-up suggestions from AI text or supply relevant ones
  const extractFollowUps = (text: string): string[] => {
    const suggestions: string[] = [];
    const lines = text.split("\n");
    let inSection = false;

    for (const line of lines) {
      if (
        line.toLowerCase().includes("suggested next") ||
        line.toLowerCase().includes("next recommended") ||
        line.includes("सुझाए गए")
      ) {
        inSection = true;
        continue;
      }
      if (inSection) {
        const cleaned = line.replace(/^[\s*-•\d.)]+/, "").trim();
        if (cleaned.length > 5 && cleaned.length < 120) {
          suggestions.push(cleaned);
        }
        if (suggestions.length >= 4) break;
      }
    }

    if (suggestions.length === 0) {
      return language === "hi"
        ? [
            "लागू होने वाली BNS और IPC धाराओं की तुलना",
            "सर्वोच्च न्यायालय के प्रामाणिक निर्णयों की सूची",
            "दस्तावेज में वैधानिक कमियों व सुधार का प्रारूप",
            "केस के मुख्य तथ्यों का संक्षिप्त कानूनी सार",
          ]
        : [
            "Predict relevant precedents & confidence scores",
            "Cross-walk statutory articles with 2023 BNS / BNSS",
            "Draft protective clause / prayer amendments",
            "Extract legal entities (NER) and jurisdiction",
          ];
    }
    return suggestions;
  };

  const handleSend = async (contentToSend?: string) => {
    const text = (contentToSend ?? draft).trim();
    if (!text || sending) return;

    const userMsg: ExtendedChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: text,
      language: language === "hi" ? "hi" : "en",
      createdAt: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setWidgetProgress([]);
    setDraft("");
    setSending(true);

    const assistantId = `assistant-${Date.now()}`;
    let accText = "";
    let accCitations: Citation[] = [];
    let addedPlaceholder = false;
    const ensureAssistant = () => {
      if (addedPlaceholder) return;
      addedPlaceholder = true;
      setMessages((prev) => [
        ...prev,
        { id: assistantId, role: "assistant", language: language === "hi" ? "hi" : "en", content: "", citations: [], createdAt: new Date().toISOString() },
      ]);
    };

    try {
      await chatApi.stream(
        caseDetail.id,
        {
          content: text,
          language,
          mode,
          caseTitle: caseDetail.title,
          history: messages.filter((message) => !message.status).slice(-6).map(({ role, content }) => ({ role, content })),
        },
        {
          onAgentStep: (ev) => {
            if (typeof ev.step !== "string") return;
            const s = ev.step === "verifying_citations" || ev.step === "verified_citations" ? `${ev.step}:${ev.evidence_count ?? 0}` : ev.step;
            setWidgetProgress((prev) => (prev.includes(s) ? prev : [...prev, s]));
          },
          onCitations: (cites) => {
            accCitations = cites;
            setWidgetProgress((prev) => (prev.some((x) => x.startsWith("sources:")) ? prev : [...prev, `sources:${cites.length}`]));
            ensureAssistant();
            setMessages((prev) => prev.map((m) => (m.id === assistantId ? { ...m, citations: accCitations } : m)));
          },
          onToken: (delta) => {
            accText += delta;
            ensureAssistant();
            setMessages((prev) => prev.map((m) => (m.id === assistantId ? { ...m, content: accText, citations: accCitations } : m)));
          },
          onDone: (meta) => {
            ensureAssistant();
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, content: accText, citations: accCitations, followUpSuggestions: meta?.suggestedQueries?.length ? meta.suggestedQueries : extractFollowUps(accText) }
                  : m
              )
            );
          },
          onError: (err) => {
            throw err;
          },
        }
      );
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          id: `error-${Date.now()}`,
          role: "assistant",
          language,
          content:
            language === "hi"
              ? "क्षमा करें, इस समय उत्तर प्राप्त नहीं हो सका। कृपया पुनः प्रयास करें।"
              : "Unable to complete request at this time. Please try again.",
          createdAt: new Date().toISOString(),
          followUpSuggestions: [
            "Retry with Case Documents (RAG) mode",
            "Analyze current case document",
          ],
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  /**
   * Quick Action 1: Full AI Document Analysis
   */
  const handleAnalyzeDocument = async () => {
    if (sending) return;
    setSending(true);

    const userMsg: ExtendedChatMessage = {
      id: `user-analyze-${Date.now()}`,
      role: "user",
      content:
        language === "hi"
          ? "दस्तावेज़ का संपूर्ण कानूनी विश्लेषण, जोखिम स्कोर, नज़ीरें और सुधार सुझाव दें।"
          : "Analyze this document: predict relevant precedents, statutory articles with confidence scores, extract legal NER, and suggest drafting improvements.",
      language: language === "hi" ? "hi" : "en",
      createdAt: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);

    try {
      const analysis = await getEnhancedCaseAnalysis(caseDetail, false, language);

      const precSummary = (analysis.precedentsWithConfidence ?? [])
        .slice(0, 3)
        .map(
          (p) =>
            `• **${p.title}** (${p.citation}) — **${Math.round(
              p.confidence * 100
            )}% Confidence**\n  *Ratio:* ${p.relevance}`
        )
        .join("\n");

      const secSummary = (analysis.statutoryProvisionsWithConfidence ?? [])
        .slice(0, 3)
        .map(
          (s) =>
            `• **${s.act} §${s.provision}** ${
              s.crosswalk2023 ? `(→ ${s.crosswalk2023})` : ""
            } — **${Math.round(s.confidence * 100)}% Confidence**\n  *Title:* ${
              s.title
            }`
        )
        .join("\n");

      const nerSummary = (analysis.legalNerEntities ?? [])
        .slice(0, 8)
        .map((e) => `\`${e.text}\` (${e.label})`)
        .join(", ");

      const draftingSummary = (analysis.draftingSuggestions ?? [])
        .slice(0, 2)
        .map((d) => `• **${d.title}** (${d.category}):\n  _${d.suggestedClause}_`)
        .join("\n\n");

      const content =
        language === "hi"
          ? `### ⚖️ दस्तावेज कानूनी विश्लेषण परिणाम (Nyaya AI Analysis)

**दस्तावेज वर्गीकरण:** ${analysis.documentClassification?.label || "विधिक दस्तावेज"} (${Math.round(
              (analysis.documentClassification?.confidence || 0.94) * 100
            )}% विश्वास स्तर)  
**समग्र जोखिम स्कोर:** **${analysis.overallRiskScore}/100** (${
              analysis.overallRiskLevel === "high"
                ? "उच्च जोखिम"
                : "मध्यम जोखिम"
            })  
**धारा वितरण:** ${analysis.clauseDistribution?.high} उच्च · ${
              analysis.clauseDistribution?.medium
            } मध्यम · ${analysis.clauseDistribution?.low} न्यून जोखिम

---

#### 🏛️ प्रामाणिक नज़ीरें (Predicted Precedents):
${precSummary}

---

#### 📜 लागू वैधानिक धाराएं व 2023 क्रॉस-वॉक:
${secSummary}

---

#### 🏷️ निकाले गए विधिक विवरण (Legal NER):
${nerSummary}

---

#### ✍️ विधिक प्रारूपण सुझाव (Drafting Improvements):
${draftingSummary}

---
**Suggested Next Steps:**
- इस मामले में विशिष्ट बचाव याचिका तैयार करें
- धारा 63 BSA / 65B साक्ष्य प्रमाणपत्र की जांच करें
- गैर-प्रतिस्पर्धा खंड में संशोधन का प्रारूप तैयार करें`
          : `### ⚖️ Document Legal Analysis & Intelligence Dossier

**Classification:** ${analysis.documentClassification?.label || "Legal Document"} · **${Math.round(
              (analysis.documentClassification?.confidence || 0.94) * 100
            )}% Confidence**  
**Overall Risk Score:** **${analysis.overallRiskScore}/100 (${
              analysis.overallRiskLevel === "high" ? "High Risk" : "Moderate Risk"
            })**  
**Clause Distribution:** ${analysis.clauseDistribution?.high} high · ${
              analysis.clauseDistribution?.medium
            } med · ${analysis.clauseDistribution?.low} low (Total: ${
              analysis.clauseDistribution?.total
            })  
**Document Favorability:** ${analysis.favorabilityLabel || "Favors counterparty"}

---

#### 🏛️ Predicted Supreme Court / High Court Precedents:
${precSummary}

---

#### 📜 Applicable Statutory Articles & 2023 Crosswalk:
${secSummary}

---

#### 🏷️ Extracted Legal NER:
${nerSummary}

---

#### ✍️ High-Impact Drafting Suggestions:
${draftingSummary}

---
**Suggested Next Steps:**
- Draft customized prayer clause for interim protective relief
- Replace unenforceable non-compete with trade secret covenant
- Verify electronic records under Section 63 BSA / 65B Evidence Act
- Open the full document analysis layout`;

      const assistantMsg: ExtendedChatMessage = {
        id: `assistant-analysis-${Date.now()}`,
        role: "assistant",
        content,
        language: language === "hi" ? "hi" : "en",
        createdAt: new Date().toISOString(),
        isAnalysisSummary: true,
        followUpSuggestions: [
          "Draft revised non-compete clause under Section 27",
          "Check limitation under Section 5 Limitation Act",
          "Verify mandatory Section 63 BSA certificate",
          "Formulate bail grounds under Section 483 BNSS",
        ],
      };

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `error-${Date.now()}`,
          role: "assistant",
          language,
          content:
            "Could not complete full analysis. Please ensure documents are uploaded or retry.",
          createdAt: new Date().toISOString(),
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  /**
   * Quick Action 2: Extract Legal NER & Classify
   */
  const handleExtractNerAndClassify = () => {
    void handleSend(
      "Classify this case document and extract all legal Named Entities (Judges, Parties, Statutes, Provisions, Dates, Monetary Amounts)."
    );
  };

  /**
   * Quick Action 3: Predict Precedents & Articles
   */
  const handlePredictPrecedents = () => {
    void handleSend(
      "Predict relevant Supreme Court and High Court precedents and statutory articles for this case with authentic citations and confidence scores."
    );
  };

  /**
   * Quick Action 4: Drafting Suggestions
   */
  const handleDraftingSuggestions = () => {
    void handleSend(
      "Provide actionable legal drafting suggestions, protective clauses, and prayer amendments for this case."
    );
  };

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSend();
    }
  };

  const promptSuggestions =
    language === "hi"
      ? [
          "प्राथमिकी (FIR) और आरोपों का संक्षिप्त विवरण",
          "लागू होने वाली BNS और IPC धाराएं",
          "घटनाक्रम और महत्वपूर्ण तारीखें (Timeline)",
          "जमानत से जुड़े सर्वोच्च न्यायालय के प्रमुख निर्णय",
        ]
      : [
          "Summarize document facts and charges",
          "Applicable BNS and IPC provisions with confidence",
          "Predict relevant Supreme Court precedents",
          "Suggest protective drafting clauses",
        ];

  return (
    <>
      {/* Floating Trigger Button (when collapsed) */}
      {!isOpen && (
        <button
          type="button"
          onClick={() => setIsOpen(true)}
          className="fixed bottom-5 right-5 z-50 flex items-center gap-2.5 rounded-full border border-orange-500/40 bg-gradient-to-r from-orange-600 via-amber-600 to-orange-700 px-4 py-3 text-white shadow-xl shadow-orange-950/25 transition-all duration-200 hover:scale-105 hover:shadow-2xl active:scale-95"
          aria-label="Open Nyaya Case Assistant"
        >
          <div className="relative flex h-2.5 w-2.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-400" />
          </div>
          <Scale className="h-4 w-4 text-amber-200" />
          <span className="font-serif text-[13.5px] font-bold tracking-wide">
            {language === "hi" ? "न्याय वाद विश्लेषक" : "Nyaya Case Assistant"}
          </span>
          <span className="rounded bg-black/20 px-1.5 py-0.5 text-[9.5px] font-black uppercase text-amber-100">
            CHAMBER
          </span>
        </button>
      )}

      {/* Floating Assistant Card Widget */}
      {isOpen && (
        <div className="fixed bottom-[max(1rem,env(safe-area-inset-bottom))] right-3 z-50 flex h-[660px] max-h-[calc(100dvh-2rem)] w-[430px] max-w-[calc(100vw-1.5rem)] flex-col overflow-hidden rounded-2xl border border-kd-line bg-paper shadow-2xl shadow-black/25 animate-in fade-in zoom-in-95 duration-200 sm:right-5 sm:max-w-[calc(100vw-2.5rem)]">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-kd-line bg-white/95 px-4 py-3.5 backdrop-blur-sm">
            <div className="flex items-center gap-3">
              <div className="relative flex h-9 w-9 items-center justify-center rounded-full border border-orange-200 bg-orange-50 text-orange-600">
                <Bot className="h-5 w-5" />
                <span className="absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full border-2 border-white bg-emerald-500" />
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-1.5">
                  <h3 className="font-serif text-[14.5px] font-bold tracking-tight text-ink">
                    {language === "hi" ? "न्याय AI विश्लेषक" : "Nyaya AI Case Assistant"}
                  </h3>
                  <span className="rounded bg-orange-100 px-1.5 py-0.2 text-[9px] font-bold uppercase tracking-wider text-orange-700">
                    Advocate AI
                  </span>
                </div>
                <p className="line-clamp-1 text-[11px] text-muted">
                  {caseDetail.title}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-1">
              <Link
                to={`/cases/${caseDetail.id}/analysis`}
                title="Open full document analysis view"
                className="rounded-lg p-1.5 text-muted transition-colors hover:bg-slate-100 hover:text-ink active:scale-95"
              >
                <FileText className="h-4 w-4" />
              </Link>
              <button
                type="button"
                onClick={resetChat}
                title="Reset conversation"
                className="rounded-lg p-1.5 text-muted transition-colors hover:bg-slate-100 hover:text-ink active:scale-95"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setIsOpen(false)}
                title="Close assistant"
                className="rounded-lg p-1.5 text-muted transition-colors hover:bg-slate-100 hover:text-ink active:scale-95"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          {/* Quick Actions Toolbar */}
          <div className="grid grid-cols-2 gap-1.5 border-b border-kd-line-soft bg-white/70 p-2 text-[11px]">
            <button
              type="button"
              onClick={handleAnalyzeDocument}
              disabled={sending}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-orange-200 bg-orange-50/70 px-2.5 py-1.5 font-bold text-orange-800 transition-colors hover:bg-orange-100 disabled:opacity-50"
            >
              <Zap className="h-3.5 w-3.5 text-orange-600" />
              <span>Analyze Document</span>
            </button>

            <button
              type="button"
              onClick={handlePredictPrecedents}
              disabled={sending}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-line bg-white px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-slate-50 disabled:opacity-50"
            >
              <Scale className="h-3.5 w-3.5 text-brass" />
              <span>Predict Precedents</span>
            </button>

            <button
              type="button"
              onClick={handleExtractNerAndClassify}
              disabled={sending}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-line bg-white px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-slate-50 disabled:opacity-50"
            >
              <Tag className="h-3.5 w-3.5 text-indigo-600" />
              <span>Legal NER &amp; Classify</span>
            </button>

            <button
              type="button"
              onClick={handleDraftingSuggestions}
              disabled={sending}
              className="flex items-center justify-center gap-1.5 rounded-lg border border-line bg-white px-2.5 py-1.5 font-semibold text-ink transition-colors hover:bg-slate-50 disabled:opacity-50"
            >
              <FileCheck2 className="h-3.5 w-3.5 text-emerald-600" />
              <span>Drafting Suggestions</span>
            </button>
          </div>

          {/* Source Filter Pills Bar */}
          <div className="flex items-center gap-1.5 overflow-x-auto border-b border-kd-line-soft bg-ivory/60 px-3 py-1.5 scrollbar-none">
            <button
              type="button"
              onClick={() => setMode("all")}
              className={cn(
                "flex shrink-0 items-center gap-1 rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold transition-all",
                mode === "all"
                  ? "bg-orange-600 text-white shadow-xs"
                  : "border border-kd-line bg-white text-muted hover:border-orange-300 hover:text-ink"
              )}
            >
              <span>{language === "hi" ? "समस्त (All)" : "All"}</span>
            </button>

            <button
              type="button"
              onClick={() => setMode("rag")}
              className={cn(
                "flex shrink-0 items-center gap-1 rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold transition-all",
                mode === "rag"
                  ? "bg-orange-600 text-white shadow-xs"
                  : "border border-kd-line bg-white text-muted hover:border-orange-300 hover:text-ink"
              )}
            >
              <BookOpen className="h-3 w-3" />
              <span>{language === "hi" ? "केस साक्ष्य" : "Case Docs"}</span>
            </button>

            <button
              type="button"
              onClick={() => setMode("graph")}
              className={cn(
                "flex shrink-0 items-center gap-1 rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold transition-all",
                mode === "graph"
                  ? "bg-orange-600 text-white shadow-xs"
                  : "border border-kd-line bg-white text-muted hover:border-orange-300 hover:text-ink"
              )}
            >
              <Network className="h-3 w-3" />
              <span>{language === "hi" ? "कानूनी संदर्भ" : "Legal Authorities"}</span>
            </button>

            <button
              type="button"
              onClick={() => setMode("web")}
              className={cn(
                "flex shrink-0 items-center gap-1 rounded-full px-2.5 py-0.5 text-[10.5px] font-semibold transition-all",
                mode === "web"
                  ? "bg-orange-600 text-white shadow-xs"
                  : "border border-kd-line bg-white text-muted hover:border-orange-300 hover:text-ink"
              )}
            >
              <Globe className="h-3 w-3" />
              <span>{language === "hi" ? "वेब व नज़ीरें" : "Live Web"}</span>
            </button>
          </div>

          {/* Messages Container */}
          <div ref={messagesFeedRef} onScroll={updateMessagesPosition} className="flex-1 space-y-3.5 overflow-y-auto px-4 py-4 text-[13.5px]">
            {/* Initial Welcome Greeting */}
            <div className="flex justify-start">
              <div className="max-w-[90%] rounded-2xl rounded-tl-sm border border-kd-line bg-white px-3.5 py-3 shadow-xs">
                <p className="font-serif leading-relaxed text-ink">
                  {language === "hi"
                    ? `नमस्ते! मैं आपका न्याय AI कानूनी सहायक हूँ। इस केस "${caseDetail.title}" के दस्तावेजों का विश्लेषण करने, नज़ीरें व धाराएं खोजने, अथवा ड्राफ्टिंग सुधार हेतु आप प्रश्न पूछ सकते हैं या ऊपर "Analyze Document" पर क्लिक कर सकते हैं।`
                    : `Greetings Advocate! I'm your Nyaya AI intelligence agent for "${caseDetail.title}". Click "Analyze Document" above for full risk & precedent analysis, or ask any legal question below.`}
                </p>
              </div>
            </div>

            {/* Quick Prompt Suggestion Chips (when no messages sent yet) */}
            {messages.length === 0 && (
              <div className="pt-2">
                <p className="mb-2 text-[10.5px] font-bold uppercase tracking-wider text-muted">
                  {language === "hi" ? "सुझाए गए प्रश्न" : "Suggested inquiries"}
                </p>
                <div className="flex flex-col gap-1.5">
                  {promptSuggestions.map((item, index) => (
                    <button
                      key={index}
                      type="button"
                      onClick={() => void handleSend(item)}
                      className="rounded-xl border border-kd-line-soft bg-white/80 px-3 py-2 text-left text-[12px] font-medium text-ink transition-colors hover:border-orange-300 hover:bg-orange-50/50"
                    >
                      {item}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Message History */}
            {messages.map((message) => {
              const isUser = message.role === "user";
              return (
                <div
                  key={message.id}
                  className={cn("flex flex-col", isUser ? "items-end" : "items-start")}
                >
                  <div
                    className={cn(
                      "max-w-[92%] rounded-2xl px-3.5 py-2.5 text-[13.5px] shadow-xs",
                      isUser
                        ? "rounded-tr-sm bg-orange-600 text-white"
                        : "rounded-tl-sm border border-kd-line bg-white text-ink"
                    )}
                  >
                    {isUser ? (
                      <p className="whitespace-pre-wrap leading-relaxed">
                        {message.content}
                      </p>
                    ) : (
                      <>
                        {message.thoughtDurationSeconds != null && (
                          <div className="mb-2">
                            <ClaudeThinkingIndicator
                              isGenerating={false}
                              durationSeconds={message.thoughtDurationSeconds}
                              language={message.language}
                              defaultExpanded={false}
                              compact={true}
                            />
                          </div>
                        )}
                        <SafeMarkdown
                          markdown={message.content}
                          citations={message.citations ?? []}
                          caseId={caseDetail.id}
                        />

                        {/* Citations */}
                        {message.citations && message.citations.length > 0 && (
                          <div className="mt-2.5 flex flex-wrap gap-1 border-t border-kd-line-soft pt-2">
                            {message.citations.map((c, i) => (
                              <CitationBadge
                                key={c.id || i}
                                citation={c}
                                caseId={caseDetail.id}
                                index={i + 1}
                              />
                            ))}
                          </div>
                        )}

                        {/* If this was an analysis summary, render a direct link to the full page */}
                        {message.isAnalysisSummary && (
                          <div className="mt-3 border-t border-orange-200 pt-2.5">
                            <Link
                              to={`/cases/${caseDetail.id}/analysis`}
                              className="inline-flex items-center gap-1.5 rounded-lg bg-orange-600 px-3 py-1.5 text-[11.5px] font-bold text-white shadow-xs hover:bg-orange-700"
                            >
                              <span>Open Full Document Review &amp; Insights UI</span>
                              <ExternalLink className="h-3 w-3" />
                            </Link>
                          </div>
                        )}

                        {/* Action buttons */}
                        <div className="mt-2 flex items-center justify-end gap-2 border-t border-kd-line-soft/60 pt-1.5 text-[11px] text-muted">
                          <button
                            type="button"
                            onClick={() => copyAnswer(message.id, message.content)}
                            className="inline-flex items-center gap-1 hover:text-ink"
                          >
                            {copiedId === message.id ? (
                              <>
                                <Check className="h-3 w-3 text-emerald-600" />
                                <span>Copied</span>
                              </>
                            ) : (
                              <>
                                <Copy className="h-3 w-3" />
                                <span>Copy</span>
                              </>
                            )}
                          </button>
                        </div>
                      </>
                    )}
                  </div>

                  {/* "ALWAYS SUGGEST AFTER RESPONDING": Interactive Follow-Up Chips */}
                  {!isUser &&
                    message.followUpSuggestions &&
                    message.followUpSuggestions.length > 0 && (
                      <div className="mt-2 max-w-[92%] pl-1">
                        <p className="mb-1 text-[10px] font-bold uppercase tracking-wider text-muted">
                          {language === "hi"
                            ? "सुझाए गए अगले कदम"
                            : "Suggested follow-ups"}
                        </p>
                        <div className="flex flex-wrap gap-1.5">
                          {message.followUpSuggestions.map((suggestion, idx) => (
                            <button
                              key={idx}
                              type="button"
                              onClick={() => void handleSend(suggestion)}
                              className="rounded-full border border-orange-200 bg-orange-50/70 px-2.5 py-1 text-left text-[11.5px] font-medium text-orange-950 transition-colors hover:border-orange-400 hover:bg-orange-100 active:scale-95"
                            >
                              {suggestion}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                </div>
              );
            })}

            {/* Pending Typing Indicator */}
            {sending && (
              <div className="flex justify-start">
                <div className="w-full max-w-[95%]">
                  <ClaudeThinkingIndicator
                    isGenerating={true}
                    language={language}
                    progress={widgetProgress}
                    defaultExpanded={true}
                    compact={true}
                  />
                </div>
              </div>
            )}

            {showLatest && <button type="button" onClick={() => { scrollToBottom(); setShowLatest(false); }} className="sticky bottom-2 ml-auto flex items-center gap-1 rounded-full border border-kd-line bg-white px-3 py-1.5 text-xs font-semibold text-ink shadow-paper"><span aria-hidden>↓</span>Latest</button>}
          </div>

          {/* Composer Footer */}
          <div className="border-t border-kd-line bg-white p-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSend();
              }}
              className="relative rounded-xl border border-kd-line bg-paper focus-within:border-orange-500 focus-within:ring-1 focus-within:ring-orange-500"
            >
              <textarea
                ref={inputRef}
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={onKeyDown}
                rows={2}
                disabled={sending}
                placeholder={
                  language === "hi"
                    ? "केस के तथ्यों, धाराओं, चार्जशीट अथवा नज़ीरों के बारे में पूछें…"
                    : "Ask about facts, provisions, charges, precedents, or drafting..."
                }
                className="w-full resize-none bg-transparent px-3 py-2 text-[13px] leading-relaxed text-ink outline-none placeholder:text-muted/70 disabled:cursor-not-allowed"
              />

              <div className="flex items-center justify-between border-t border-kd-line-soft px-3 py-1.5">
                <span className="text-[10px] text-muted">
                  {mode === "all" && "All Sources (Case Files + Legal Authorities + Precedents)"}
                  {mode === "rag" && "Case Documents Only"}
                  {mode === "graph" && "Legal Authorities Network"}
                  {mode === "web" && "Precedents & Statutory Citations"}
                </span>

                <button
                  type="submit"
                  disabled={!draft.trim() || sending}
                  className="flex h-7 w-7 items-center justify-center rounded-lg bg-orange-600 text-white transition-all hover:bg-orange-700 disabled:opacity-40 disabled:pointer-events-none active:scale-90"
                  aria-label="Send message"
                >
                  <Send className="h-3.5 w-3.5" />
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
