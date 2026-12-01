import React, { useState } from "react";
import {
  Sparkles,
  X,
  Send,
  Loader2,
  CheckCircle2,
  ChevronRight,
} from "lucide-react";
import { libraryApi } from "@/api/library";

interface ReaderAIDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  documentTitle: string;
  selectedPassage?: string;
  onNavigateToDocument?: (docId: string) => void;
}

export function ReaderAIDrawer({
  isOpen,
  onClose,
  documentTitle,
  selectedPassage,
  onNavigateToDocument,
}: ReaderAIDrawerProps) {
  const [activeTab, setActiveTab] = useState<"explain" | "crossRef" | "chat">("explain");
  const [loading, setLoading] = useState(false);
  const [explanation, setExplanation] = useState<any>(null);
  const [crossRefs, setCrossRefs] = useState<any>(null);
  const [chatQuery, setChatQuery] = useState("");
  const [chatMessages, setChatMessages] = useState<Array<{ sender: "user" | "ai"; text: string; citations?: string[] }>>([
    {
      sender: "ai",
      text: `Hello! I am your LegalCase AI Research Assistant for "${documentTitle}". Highlight any passage to explain it, or ask questions below.`,
    },
  ]);

  // Fetch explanation when opened with selected passage
  React.useEffect(() => {
    if (isOpen && selectedPassage) {
      setLoading(true);
      libraryApi
        .getAIExplanation({
          passage: selectedPassage,
          contextTitle: documentTitle,
        })
        .then((res) => {
          setExplanation(res);
        })
        .catch(() => {
          setExplanation({
            explanation: "Could not retrieve AI explanation. Check network connectivity.",
            citations: [documentTitle],
          });
        })
        .finally(() => setLoading(false));

      // Also pre-fetch cross references
      libraryApi
        .getCrossReferences({
          provision: selectedPassage.slice(0, 100),
          caseTitle: documentTitle,
        })
        .then((res) => setCrossRefs(res))
        .catch(() => {});
    }
  }, [isOpen, selectedPassage, documentTitle]);

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatQuery.trim() || loading) return;

    const userText = chatQuery.trim();
    setChatQuery("");
    setChatMessages((prev) => [...prev, { sender: "user", text: userText }]);
    setLoading(true);

    try {
      const res = await libraryApi.getAIExplanation({
        passage: userText,
        contextTitle: documentTitle,
      });
      setChatMessages((prev) => [
        ...prev,
        {
          sender: "ai",
          text: res.explanation || "No explanation returned.",
          citations: res.citations || [],
        },
      ]);
    } catch {
      setChatMessages((prev) => [
        ...prev,
        {
          sender: "ai",
          text: "An error occurred while answering your research question.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <aside
      aria-label="AI Legal Assistant"
      className="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l border-line bg-paper shadow-paper-lg animate-in slide-in-from-right duration-200"
    >
      {/* Header */}
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-line px-5 bg-paper-warm">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-brass" />
          <h3 className="font-serif text-[15px] font-bold text-ink">AI Legal Assistant</h3>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="text-muted hover:text-ink transition-colors p-1"
        >
          <X className="h-4 w-4" />
        </button>
      </header>

      {/* Tabs */}
      <div className="flex border-b border-line bg-paper text-[12px] font-semibold">
        <button
          type="button"
          onClick={() => setActiveTab("explain")}
          className={`flex-1 py-2.5 text-center border-b-2 transition-colors ${
            activeTab === "explain"
              ? "border-brass text-ink bg-ivory"
              : "border-transparent text-muted hover:text-ink"
          }`}
        >
          Passage Explanation
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("crossRef")}
          className={`flex-1 py-2.5 text-center border-b-2 transition-colors ${
            activeTab === "crossRef"
              ? "border-brass text-ink bg-ivory"
              : "border-transparent text-muted hover:text-ink"
          }`}
        >
          Cross-References
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("chat")}
          className={`flex-1 py-2.5 text-center border-b-2 transition-colors ${
            activeTab === "chat"
              ? "border-brass text-ink bg-ivory"
              : "border-transparent text-muted hover:text-ink"
          }`}
        >
          Document Q&amp;A
        </button>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {loading && (
          <div className="flex items-center justify-center py-8 text-muted gap-2 text-[13px]">
            <Loader2 className="h-4 w-4 animate-spin text-brass" />
            Analyzing legal provisions and precedents...
          </div>
        )}

        {/* TAB 1: PASSAGE EXPLANATION */}
        {activeTab === "explain" && !loading && (
          <div className="space-y-4">
            {selectedPassage ? (
              <div className="rounded border border-line bg-ivory p-3 text-[12.5px] italic text-ink/90 font-serif border-l-2 border-brass">
                &quot;{selectedPassage}&quot;
              </div>
            ) : (
              <p className="text-[12.5px] text-muted italic">
                Select text in the reader and click &quot;Explain&quot; to inspect any passage.
              </p>
            )}

            {explanation && (
              <div className="space-y-3">
                <div className="rounded border border-line/80 bg-paper p-4 text-[13px] leading-relaxed text-ink space-y-2">
                  <span className="font-sans font-bold uppercase tracking-wider text-[10px] text-brass block">
                    Grounded Legal Analysis
                  </span>
                  <p>{explanation.explanation}</p>
                </div>

                {explanation.citations && explanation.citations.length > 0 && (
                  <div className="rounded border border-line bg-paper-warm p-3 text-[12px] space-y-1.5">
                    <span className="font-semibold text-ink flex items-center gap-1.5">
                      <CheckCircle2 className="h-3.5 w-3.5 text-success" />
                      Verifiable Authority &amp; Citations:
                    </span>
                    <ul className="list-disc pl-4 space-y-1 text-muted">
                      {explanation.citations.map((c: string, idx: number) => (
                        <li key={idx} className="font-mono text-[11px] text-ink">{c}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* TAB 2: CROSS-REFERENCES */}
        {activeTab === "crossRef" && (
          <div className="space-y-4">
            <span className="text-[11px] font-bold uppercase tracking-wider text-brass block">
              Related Judgments &amp; Statutory Provisions
            </span>

            {crossRefs && crossRefs.precedents && crossRefs.precedents.length > 0 ? (
              <div className="space-y-2">
                {crossRefs.precedents.map((p: any) => (
                  <div
                    key={p.id}
                    className="rounded border border-line bg-paper p-3 text-[12.5px] space-y-1 hover:border-brass transition-colors"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-serif font-bold text-ink">{p.title}</span>
                      <span className="rounded bg-paper-warm border border-line px-1.5 py-0.2 font-mono text-[9px]">
                        {p.citation}
                      </span>
                    </div>
                    {p.headnotes && (
                      <p className="text-[11.5px] text-muted line-clamp-2 italic font-serif">
                        &quot;{p.headnotes}&quot;
                      </p>
                    )}
                    {onNavigateToDocument && (
                      <button
                        type="button"
                        onClick={() => onNavigateToDocument(p.id)}
                        className="text-[11px] font-semibold text-brass flex items-center gap-0.5 hover:underline pt-1"
                      >
                        Read Precedent <ChevronRight className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-[12.5px] text-muted italic">
                No direct cross-referenced precedents linked to this selection.
              </p>
            )}
          </div>
        )}

        {/* TAB 3: DOCUMENT Q&A CHAT */}
        {activeTab === "chat" && (
          <div className="space-y-3">
            <div className="space-y-3">
              {chatMessages.map((msg, i) => (
                <div
                  key={i}
                  className={`rounded p-3 text-[12.5px] space-y-1.5 ${
                    msg.sender === "user"
                      ? "ml-8 bg-navy text-ivory rounded-br-none"
                      : "mr-8 bg-paper-warm border border-line rounded-bl-none text-ink"
                  }`}
                >
                  <p className="leading-relaxed">{msg.text}</p>
                  {msg.citations && msg.citations.length > 0 && (
                    <div className="pt-1 border-t border-line/40 text-[10.5px] font-mono text-brass">
                      Sources: {msg.citations.join(" · ")}
                    </div>
                  )}
                </div>
              ))}
            </div>

            <form onSubmit={handleSendMessage} className="pt-2 flex items-center gap-2">
              <input
                type="text"
                value={chatQuery}
                onChange={(e) => setChatQuery(e.target.value)}
                placeholder="Ask about this document or statutory section..."
                className="flex-1 rounded border border-line bg-ivory px-3 py-2 text-[12.5px] text-ink outline-none focus:border-navy"
              />
              <button
                type="submit"
                disabled={loading || !chatQuery.trim()}
                className="grid h-8 w-8 place-items-center rounded bg-navy text-ivory disabled:opacity-50 hover:bg-navy/90"
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            </form>
          </div>
        )}
      </div>
    </aside>
  );
}
