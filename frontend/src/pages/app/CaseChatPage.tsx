import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import {
  ArrowDown,
  BookOpen,
  Check,
  Copy,
  Download,
  Edit2,
  Edit3,
  FileText,
  Globe,
  Image as ImageIcon,
  Maximize2,
  Mic,
  MicOff,
  Minimize2,
  Network,
  Paperclip,
  RotateCcw,
  Scale,
  Send,
  Sparkles,
  Trash2,
  UserCheck,
  X,
} from "lucide-react";
import { chatApi, type ChatFilterMode } from "@/api/chat";
import { describeError, type UserFacingError } from "@/api/client";
import type { ChatMessage, Citation } from "@/api/types";
import { useResource } from "@/hooks/useResource";
import { useLanguage } from "@/services/preferences";
import { cn } from "@/utils/cn";
import { formatDate } from "@/utils/format";
import { copyToClipboard } from "@/utils/clipboard";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { SectionTitle } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, ResourceBoundary } from "@/components/ui/States";
import { AgentBadge, CitationBadge, PrivacyBadge } from "@/components/legal/Badges";
import { SourceCard } from "@/components/legal/SourceCard";
import { SafeMarkdown } from "@/components/chat/safeMarkdown";
import { ClaudeThinkingIndicator } from "@/components/chat/ClaudeThinkingIndicator";

const MESSAGE_MAX_LENGTH = 10_000;
const COMPOSER_MAX_HEIGHT = 200;
const MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024; // 25 MB

const COFFEE_BTN =
  "inline-flex items-center gap-1.5 rounded border border-line bg-courtroom text-white px-3 py-1.5 text-[11.5px] font-semibold transition-all duration-200 hover:bg-courtroom-deep active:scale-95 disabled:opacity-60 disabled:pointer-events-none";

const PERSONA_OPTIONS = [
  { id: "default", label: "Encouraging Counsel", icon: Sparkles, desc: "Supportive, empathetic & practical" },
  { id: "Senior Advocate", label: "Senior Advocate", icon: UserCheck, desc: "Tactical courtroom defense strategy" },
  { id: "Empathetic Counselor", label: "Empathetic Advisor", icon: HeartIcon, desc: "Reassuring, calming & client-focused" },
  { id: "Strict Judge", label: "Bench Inquiry", icon: Scale, desc: "Judicial scrutiny & counter-arguments" },
  { id: "Legal Drafter", label: "Legal Drafter", icon: Edit3, desc: "Pleadings, notices & custom templates" },
];

function HeartIcon(props: { className?: string }) {
  return (
    <svg className={props.className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z" />
    </svg>
  );
}

function UserMessage({
  message,
  onRetry,
  canRetry,
}: {
  message: ChatMessage;
  onRetry?: () => void;
  canRetry?: boolean;
}) {
  const failed = message.status === "failed";
  return (
    <li className="flex justify-end">
      <div
        className={cn(
          "max-w-[92%] border border-line bg-ivory px-4 py-3 sm:max-w-[80%]",
          message.status === "pending" && "opacity-70",
          failed && "border-danger/60 bg-danger-soft/20",
        )}
      >
        <p className="text-[10px] font-semibold tracking-[0.14em] text-muted">
          YOU
          {message.rolePersona && message.rolePersona !== "default" && (
            <span className="ml-2 font-normal text-amber-800">· {message.rolePersona}</span>
          )}
          {message.status === "pending" && <span className="ml-2 font-medium normal-case tracking-normal">· sending</span>}
          {failed && <span className="ml-2 font-medium normal-case tracking-normal text-danger">· not sent</span>}
        </p>

        {/* Attached Files in User Message */}
        {message.attachedFiles && message.attachedFiles.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {message.attachedFiles.map((f, i) => (
              <span key={i} className="inline-flex items-center gap-1 rounded bg-stone-200/80 px-2 py-0.5 text-[11px] font-medium text-stone-700">
                <Paperclip className="h-3 w-3 text-stone-500" />
                {f.name}
              </span>
            ))}
          </div>
        )}

        {/* Attached Images in User Message */}
        {message.attachedImages && message.attachedImages.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-2">
            {message.attachedImages.map((img, i) => (
              <div key={i} className="relative overflow-hidden rounded border border-line bg-white p-1">
                {img.url ? (
                  <img src={img.url} alt={img.name} className="h-16 w-16 object-cover rounded" />
                ) : (
                  <span className="inline-flex items-center gap-1 text-[11px] text-stone-600">
                    <ImageIcon className="h-3.5 w-3.5 text-stone-500" /> {img.name}
                  </span>
                )}
              </div>
            ))}
          </div>
        )}

        <p className="mt-1 whitespace-pre-wrap font-serif text-[15px] leading-relaxed text-ink">{message.content}</p>
        <div className="mt-2 flex items-center justify-between text-[11px] text-muted">
          <span>{formatDate(message.createdAt, { time: true })}</span>
          {failed && canRetry && onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="text-danger font-semibold underline underline-offset-4 hover:text-ink transition-colors"
            >
              Retry sending
            </button>
          )}
        </div>
      </div>
    </li>
  );
}

function extractFollowUps(text: string, language: string = "en"): string[] {
  const suggestions: string[] = [];
  const lines = text.split("\n");
  let inSection = false;

  for (const line of lines) {
    const lLower = line.toLowerCase();
    if (
      lLower.includes("suggested next") ||
      lLower.includes("next recommended") ||
      lLower.includes("strategic next") ||
      line.includes("सुझाए गए") ||
      line.includes("अनुवर्ती प्रश्न") ||
      line.includes("अगले कदम") ||
      line.includes("रणनीतिक")
    ) {
      inSection = true;
      continue;
    }
    if (inSection) {
      if (line.startsWith("###") || line.startsWith("---") || line.startsWith("*Legal Information")) {
        break;
      }
      const cleaned = line.replace(/^[\s*-•\d.)]+/, "").trim();
      if (cleaned.length > 5 && cleaned.length < 120) {
        suggestions.push(cleaned);
      }
      if (suggestions.length >= 4) break;
    }
  }

  if (suggestions.length === 0) {
    if (language === "hi") {
      return [
        "लागू होने वाली BNS और IPC धाराओं की तुलना",
        "सर्वोच्च न्यायालय के प्रामाणिक निर्णयों की सूची",
        "दस्तावेज में वैधानिक कमियों व सुधार का प्रारूप",
        "केस के मुख्य तथ्यों का संक्षिप्त कानूनी सार",
      ];
    }
    if (language === "hinglish") {
      return [
        "Relevant precedents aur binding authorities explore karein",
        "Statutory articles ko 2023 BNS / BNSS se cross-walk karein",
        "Interim relief aur protective clause draft karein",
        "Case facts aur jurisdiction points analyze karein",
      ];
    }
    return [
      "Explore relevant precedents & binding authorities",
      "Cross-walk statutory articles with 2023 BNS / BNSS",
      "Draft protective clause & relief grounds",
      "Analyze legal issues and judicial jurisdiction",
    ];
  }
  return suggestions;
}

function AssistantMessage({
  message,
  prompt = "",
  caseId,
  isSending,
  onSelectSuggestion,
  onRegenerate,
}: {
  message: ChatMessage;
  prompt?: string;
  caseId: string;
  isSending?: boolean;
  onSelectSuggestion?: (suggestion: string) => void;
  onRegenerate?: () => void;
}) {
  const [copied, setCopied] = useState<"answer" | "citations" | "draft" | null>(null);
  const [copiedTimer, setCopiedTimer] = useState<number | null>(null);
  const [showExcerpts, setShowExcerpts] = useState(false);

  useEffect(() => {
    return () => {
      if (copiedTimer) window.clearTimeout(copiedTimer);
    };
  }, [copiedTimer]);

  const flashCopied = (which: "answer" | "citations" | "draft") => {
    setCopied(which);
    setCopiedTimer(window.setTimeout(() => setCopied(null), 1600));
  };

  const copyAnswer = async () => {
    const success = await copyToClipboard(message.content);
    if (success) flashCopied("answer");
  };

  const copyCitations = async () => {
    const text = (message.citations ?? [])
      .map((citation, index) => {
        const hasPage = citation.page != null && citation.page !== 0 && !isNaN(Number(citation.page));
        const hasParagraph = citation.paragraph != null && citation.paragraph !== "" && citation.paragraph !== "null";
        const locator = [hasPage ? `p. ${citation.page}` : null, hasParagraph ? (String(citation.paragraph).startsWith("¶") ? citation.paragraph : `¶ ${citation.paragraph}`) : null].filter(Boolean).join(" ");
        const parts = [
          citation.label,
          citation.caseTitle,
          citation.court,
          citation.judgmentDate || citation.date,
          citation.provision && `· ${citation.provision}`,
          citation.documentName !== citation.caseTitle ? citation.documentName : null,
          locator,
        ].filter(Boolean).join(", ");
        return `[${index + 1}] ${parts}${citation.url ? ` (${citation.url})` : ""}`;
      })
      .join("\n");
    const success = await copyToClipboard(text);
    if (success) flashCopied("citations");
  };

  const copyDraft = async () => {
    const success = await copyToClipboard(message.content);
    if (success) flashCopied("draft");
  };

  const downloadDraft = () => {
    const blob = new Blob([message.content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `Legal_Pleading_Draft_${caseId.slice(0, 8)}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const isPending = message.status === "pending";
  const hasCitations = (message.citations?.length ?? 0) > 0;
  const followUps =
    message.suggestedQueries && message.suggestedQueries.length > 0
      ? message.suggestedQueries
      : extractFollowUps(message.content, message.language);

  const isLegalDraft =
    message.content.includes("IN THE COURT OF") ||
    message.content.includes("MEMO OF PARTIES") ||
    message.content.includes("PRAYER") ||
    message.content.includes("AFFIDAVIT") ||
    message.content.includes("LEGAL NOTICE") ||
    message.content.includes("BEFORE THE HON'BLE") ||
    message.content.includes("याचिका") ||
    (message.content.includes("```") && message.content.toLowerCase().includes("petition"));

  const actionBtnClass =
    "inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-courtroom transition-colors hover:text-courtroom-deep disabled:opacity-40 disabled:pointer-events-none";

  // Case 1: Message is completely pending and has not received any token yet
  if (isPending && !message.content.trim()) {
    return (
      <li className="flex flex-col items-start w-full">
        <div className="w-full max-w-[96%] sm:max-w-[88%] lg:max-w-[84%]">
          <ClaudeThinkingIndicator
            isGenerating={true}
            language={message.language}
            role={message.rolePersona || undefined}
            prompt={prompt}
            progress={message.thinkingProcess ?? []}
            defaultExpanded={true}
          />
        </div>
      </li>
    );
  }

  // Case 2: Streaming in progress OR completed answer
  return (
    <li className="flex flex-col items-start w-full">
      <div className="w-full max-w-[96%] border border-line bg-paper px-4 py-3.5 sm:max-w-[88%] lg:max-w-[84%] shadow-xs">
        {/* Header */}
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-[10px] font-bold tracking-[0.14em] text-courtroom">LEGALCASE AI</p>
          {message.rolePersona && message.rolePersona !== "default" && (
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10.5px] font-semibold text-amber-900 border border-amber-300/60">
              {message.rolePersona}
            </span>
          )}
          {message.agent && <AgentBadge name={message.agent} />}
          {isPending ? (
            <span className="flex items-center gap-1 text-[11px] font-medium text-amber-800">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-600 animate-ping" />
              <span>streaming response...</span>
            </span>
          ) : (
            message.createdAt && (
              <span className="text-[11px] text-muted">{formatDate(message.createdAt, { time: true })}</span>
            )
          )}
          {message.latencyMetrics && !isPending && (
            <span className="ml-auto inline-flex items-center gap-1.5 rounded bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-800 border border-emerald-200">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              {message.latencyMetrics.ttftMs != null && `TTFT: ${Math.round(message.latencyMetrics.ttftMs)}ms`}
              {message.latencyMetrics.tokensPerSecond != null && ` · ${Math.round(message.latencyMetrics.tokensPerSecond)} tok/s`}
              {message.latencyMetrics.retrievalMs != null && ` · RAG: ${Math.round(message.latencyMetrics.retrievalMs)}ms`}
            </span>
          )}
        </div>

        {/* Live research activity received from the chat service */}
        {(message.thoughtDurationSeconds != null || isPending) && (
          <div className="my-2.5">
            <ClaudeThinkingIndicator
              isGenerating={isPending}
              durationSeconds={message.thoughtDurationSeconds ?? undefined}
              language={message.language}
              role={message.rolePersona || undefined}
              prompt={prompt}
              progress={message.thinkingProcess ?? []}
              defaultExpanded={false}
            />
          </div>
        )}

        {/* Content with Markdown, Tables, Code and Citations */}
        <div className="mt-2 text-ink">
          <SafeMarkdown
            markdown={message.content}
            citations={message.citations ?? []}
            caseId={caseId}
            streaming={isPending}
          />
        </div>

        {/* Citations Footer */}
        {!isPending && (
          <>
            {hasCitations ? (
              <div className="mt-3.5 border-t border-line-soft pt-2.5">
                <div className="flex items-center justify-between mb-2">
                  <span
                    className="text-[10px] font-bold uppercase tracking-wider text-muted"
                    title="These passages were matched against the retrieved documents. This confirms the wording is traceable to a source — it is not a check of legal accuracy."
                  >
                    Cited Sources ({message.citations!.length})
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowExcerpts(!showExcerpts)}
                    className="text-[11px] font-medium text-courtroom hover:underline cursor-pointer"
                  >
                    {showExcerpts ? "Hide Excerpts" : "Show Excerpts"}
                  </button>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {message.citations!.map((citation, index) => (
                    <CitationBadge key={citation.id || index} citation={citation} caseId={caseId} index={index + 1} />
                  ))}
                </div>
                {showExcerpts && (
                  <div className="mt-2.5 space-y-2 rounded bg-ivory/80 p-2.5 text-[12px] border border-line-soft">
                    {message.citations!.map((cit, idx) => (
                      <div key={idx} className="border-b border-line-soft/60 pb-1.5 last:border-0 last:pb-0">
                        <span className="font-semibold text-courtroom">[{cit.label || idx + 1}] </span>
                        {cit.url ? (
                          <a
                            href={cit.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="font-medium text-courtroom underline underline-offset-2 hover:text-courtroom-deep"
                          >
                            {cit.caseTitle || cit.documentName || cit.label || "Source"}
                          </a>
                        ) : cit.documentId ? (
                          <Link
                            to={`/cases/${caseId}/documents/${cit.documentId}`}
                            className="font-medium text-courtroom underline underline-offset-2 hover:text-courtroom-deep"
                          >
                            {cit.caseTitle || cit.documentName || "Case Document"}
                          </Link>
                        ) : (
                          <span className="font-medium text-ink">{cit.caseTitle || cit.documentName || "Source"}</span>
                        )}
                        {cit.court && <span className="text-muted"> · {cit.court}</span>}
                        {cit.judgmentDate && <span className="text-muted"> ({cit.judgmentDate})</span>}
                        {cit.provision && <span className="text-muted"> · {cit.provision}</span>}
                        {cit.paragraph && <span className="text-muted"> · {cit.paragraph}</span>}
                        {cit.excerpt && <p className="mt-0.5 italic text-muted text-[11.5px] line-clamp-2">“{cit.excerpt}”</p>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <p className="mt-3 flex items-center gap-1.5 text-[11.5px] italic text-muted">
                <span className="h-1.5 w-1.5 rounded-full bg-line" aria-hidden /> No supporting document citations were cited for this answer.
              </p>
            )}

            {/* Interactive Actions Toolbar */}
            <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-line-soft pt-2.5">
              {/* Copy Answer */}
              <button type="button" onClick={() => void copyAnswer()} className={actionBtnClass}>
                {copied === "answer" ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-success" aria-hidden />
                    <span className="text-success">Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" aria-hidden />
                    <span>Copy answer</span>
                  </>
                )}
              </button>

              {/* Copy Citations */}
              {hasCitations && (
                <button type="button" onClick={() => void copyCitations()} className={actionBtnClass}>
                  {copied === "citations" ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-success" aria-hidden />
                      <span className="text-success">Copied</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" aria-hidden />
                      <span>Copy citations</span>
                    </>
                  )}
                </button>
              )}

              {/* Regenerate Button */}
              {onRegenerate && (
                <button
                  type="button"
                  disabled={isSending}
                  onClick={onRegenerate}
                  className={actionBtnClass}
                  title="Re-run legal query with latest citations and models"
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden />
                  <span>Regenerate response</span>
                </button>
              )}

              {/* Legal Draft Copy & Export Buttons */}
              {isLegalDraft && (
                <>
                  <button
                    type="button"
                    onClick={() => void copyDraft()}
                    className="inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-amber-800 transition-colors hover:text-amber-950"
                  >
                    {copied === "draft" ? <Check className="h-3.5 w-3.5 text-success" /> : <Edit3 className="h-3.5 w-3.5" />}
                    {copied === "draft" ? "Draft Copied" : "Copy Legal Draft"}
                  </button>
                  <button
                    type="button"
                    onClick={downloadDraft}
                    className="inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-courtroom transition-colors hover:text-courtroom-deep"
                  >
                    <Download className="h-3.5 w-3.5" />
                    <span>Export Draft (.txt)</span>
                  </button>
                </>
              )}
            </div>
          </>
        )}
      </div>

      {/* Suggested Follow-ups */}
      {!isPending && followUps.length > 0 && onSelectSuggestion && (
        <div className="mt-2.5 max-w-[96%] sm:max-w-[88%] lg:max-w-[84%] pl-1">
          <p className="mb-1 text-[10px] font-bold uppercase tracking-wider text-muted">
            Suggested follow-up inquiries:
          </p>
          <div className="flex flex-wrap gap-1.5">
            {followUps.map((sug, i) => (
              <button
                key={i}
                type="button"
                onClick={() => onSelectSuggestion(sug)}
                className="rounded-full border border-amber-300 bg-amber-50/80 px-2.5 py-1 text-left text-[11.5px] font-medium text-amber-950 transition-colors hover:border-amber-400 hover:bg-amber-100 active:scale-95 shadow-2xs"
              >
                {sug}
              </button>
            ))}
          </div>
        </div>
      )}
    </li>
  );
}

export default function CaseChatPage() {
  const detail = useCase();
  const [language] = useLanguage();
  const [chatName, setChatName] = useState(() =>
    chatApi.getChatName(detail.id, `Chat about ${detail.title}`)
  );
  const [editingName, setEditingName] = useState(false);
  const nameInputRef = useRef<HTMLInputElement>(null);
  const [draft, setDraft] = useState("");
  const [mode, setMode] = useState<ChatFilterMode>("all");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<UserFacingError | null>(null);
  const [fullWidthMode, setFullWidthMode] = useState(false);
  const [showScrollBottom, setShowScrollBottom] = useState(false);

  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const chatScrollContainerRef = useRef<HTMLDivElement>(null);
  const endRef = useRef<HTMLLIElement>(null);
  const isAtBottomRef = useRef(true);

  // Persona / Role Selection
  const [selectedPersona, setSelectedPersona] = useState<string>("default");

  // Attachment States
  const [attachedFiles, setAttachedFiles] = useState<File[]>([]);
  const [attachedImages, setAttachedImages] = useState<{ file: File; previewUrl: string }[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);

  // Voice Input State
  const [isListening, setIsListening] = useState(false);
  const recognitionRef = useRef<any>(null);

  // Streaming Cancellation & Lifecycle Controller
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      abortControllerRef.current?.abort();
    };
  }, []);

  const stopGenerating = () => {
    abortControllerRef.current?.abort();
    setSending(false);
  };

  const thread = useResource(
    (signal) => chatApi.thread(detail.id, signal),
    [detail.id],
    { subject: "this conversation", revalidateOnFocus: false }
  );
  const messages = thread.status === "success" ? thread.data.messages : [];
  const blocked = thread.status === "error" && thread.error.kind === "not_connected";

  // Auto-save messages to local storage whenever they change
  useEffect(() => {
    if (thread.status === "success" && thread.data.messages) {
      chatApi.saveThread(detail.id, thread.data.messages);
    }
  }, [detail.id, thread.status, thread.data?.messages]);

  const [sidebarScope, setSidebarScope] = useState<"latest" | "all">("latest");

  const sources = useMemo(() => {
    const seen = new Map<string, Citation>();
    for (const message of [...messages].reverse()) {
      for (const citation of message.citations ?? []) {
        if (!seen.has(citation.id)) seen.set(citation.id, citation);
      }
    }
    return Array.from(seen.values());
  }, [messages]);

  const latestAssistantMessage = useMemo(() => {
    return [...messages].reverse().find((m) => m.role === "assistant" && (m.citations?.length ?? 0) > 0);
  }, [messages]);

  const latestSources = latestAssistantMessage?.citations ?? [];

  const displayedSources = useMemo(() => {
    if (sidebarScope === "latest" && latestSources.length > 0) {
      return latestSources;
    }
    return sources;
  }, [sidebarScope, latestSources, sources]);

  // Window / Container scroll listener
  useEffect(() => {
    const handleScroll = () => {
      const scrollY = window.scrollY;
      const scrollHeight = document.documentElement.scrollHeight;
      const clientHeight = window.innerHeight;
      const distFromBottom = scrollHeight - scrollY - clientHeight;
      isAtBottomRef.current = distFromBottom < 120;
      setShowScrollBottom(distFromBottom > 240);
    };

    window.addEventListener("scroll", handleScroll, { passive: true });
    handleScroll();
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  useEffect(() => {
    if (messages.length) setShowScrollBottom(true);
    else setShowScrollBottom(false);
  }, [messages.length]);

  // Textarea auto-resize
  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(
        textareaRef.current.scrollHeight,
        COMPOSER_MAX_HEIGHT
      )}px`;
    }
  }, [draft]);

  // Clean up object URLs on unmount
  useEffect(() => {
    return () => {
      attachedImages.forEach((img) => URL.revokeObjectURL(img.previewUrl));
    };
  }, [attachedImages]);

  // Voice Input Speech Recognition
  const toggleVoiceInput = () => {
    const SpeechRecognition =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

    if (!SpeechRecognition) {
      alert("Speech recognition is not supported in this browser. Please type your query in the box.");
      return;
    }

    if (isListening) {
      recognitionRef.current?.stop();
      setIsListening(false);
      return;
    }

    try {
      const recognition = new SpeechRecognition();
      recognition.continuous = false;
      recognition.interimResults = true;
      recognition.lang = language === "hi" ? "hi-IN" : "en-IN";

      recognition.onstart = () => {
        setIsListening(true);
      };

      recognition.onresult = (event: any) => {
        const transcript = Array.from(event.results)
          .map((r: any) => r[0].transcript)
          .join("");
        setDraft((prev) => (prev ? `${prev} ${transcript}` : transcript));
      };

      recognition.onerror = () => {
        setIsListening(false);
      };

      recognition.onend = () => {
        setIsListening(false);
      };

      recognitionRef.current = recognition;
      recognition.start();
    } catch {
      setIsListening(false);
    }
  };

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files || []);
    const validFiles: File[] = [];

    for (const f of files) {
      if (f.size > MAX_FILE_SIZE_BYTES) {
        alert(`File "${f.name}" exceeds the 25MB limit. Please upload a smaller document.`);
      } else {
        validFiles.push(f);
      }
    }

    if (validFiles.length > 0) {
      setAttachedFiles((prev) => [...prev, ...validFiles]);
    }
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleImageSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files || []);
    const validImages = files.filter((f) => f.size <= MAX_FILE_SIZE_BYTES);

    if (validImages.length < files.length) {
      alert("Some images exceed the 25MB limit and were skipped.");
    }

    const newPreviews = validImages.map((file) => ({
      file,
      previewUrl: URL.createObjectURL(file),
    }));
    setAttachedImages((prev) => [...prev, ...newPreviews]);
    if (imageInputRef.current) imageInputRef.current.value = "";
  };

  const removeFile = (index: number) => {
    setAttachedFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const removeImage = (index: number) => {
    setAttachedImages((prev) => {
      URL.revokeObjectURL(prev[index].previewUrl);
      return prev.filter((_, i) => i !== index);
    });
  };

  const saveName = () => {
    if (nameInputRef.current) {
      const next = nameInputRef.current.value.trim();
      if (next) {
        setChatName(next);
        chatApi.saveChatName(detail.id, next);
      }
      setEditingName(false);
    }
  };

  const clearChatHistory = () => {
    if (window.confirm("Are you sure you want to clear all conversation messages for this case?")) {
      chatApi.clearThread(detail.id);
      thread.setData({ caseId: detail.id, messages: [] });
    }
  };

  const exportChatHistory = () => {
    if (messages.length === 0) return;
    const header = `# LegalCase AI Conversation: ${chatName}\n**Case:** ${detail.title} (${detail.id})\n**Date:** ${new Date().toLocaleDateString()}\n\n---\n\n`;
    const body = messages
      .map((m) => {
        const role = m.role === "user" ? "### Advocate / User" : "### LegalCase AI Assistant";
        const meta = `*Timestamp:* ${m.createdAt || "N/A"}${m.rolePersona ? ` · *Role:* ${m.rolePersona}` : ""}\n\n`;
        const citations =
          m.citations && m.citations.length > 0
            ? `\n\n**Citations:**\n${m.citations
                .map((c, i) => `${i + 1}. ${c.label} (${c.documentName || "Case Record"}${c.page ? ` p. ${c.page}` : ""})`)
                .join("\n")}`
            : "";
        return `${role}\n${meta}${m.content}${citations}\n\n---\n`;
      })
      .join("\n");

    const blob = new Blob([header + body], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `Case_Chat_${detail.title.replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 30)}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const scrollToBottom = () => {
    endRef.current?.scrollIntoView({ behavior: "auto", block: "end" });
  };

  const send = async (
    content: string,
    options?: { regenerateTargetAssistantId?: string; retryUserMessageId?: string }
  ) => {
    const trimmed = content.trim();
    if (
      (!trimmed && attachedFiles.length === 0 && attachedImages.length === 0) ||
      blocked ||
      sending ||
      trimmed.length > MESSAGE_MAX_LENGTH
    ) {
      return;
    }

    setSending(true);
    setSendError(null);

    abortControllerRef.current?.abort();
    const abortController = new AbortController();
    abortControllerRef.current = abortController;

    const startTime = Date.now();
    const currentFiles = [...attachedFiles];
    const currentImages = [...attachedImages];
    let priorMessages = messages;
    if (options?.retryUserMessageId) {
      const index = priorMessages.findIndex((message) => message.id === options.retryUserMessageId);
      if (index >= 0) priorMessages = priorMessages.slice(0, index);
    }
    if (options?.regenerateTargetAssistantId) {
      const assistantIndex = priorMessages.findIndex((message) => message.id === options.regenerateTargetAssistantId);
      if (assistantIndex >= 0) {
        let userIndex = assistantIndex - 1;
        while (userIndex >= 0 && priorMessages[userIndex].role !== "user") userIndex--;
        if (userIndex >= 0) priorMessages = priorMessages.slice(0, userIndex);
      }
    }
    const history = priorMessages
      .filter((message) => (message.role === "user" || message.role === "assistant") && !message.status && message.content.trim())
      .slice(-6)
      .map(({ role, content }) => ({ role, content }));

    const userMsgId = options?.retryUserMessageId || `user-${Date.now()}`;
    const assistantMsgId = options?.regenerateTargetAssistantId || `assistant-${Date.now()}`;

    const localUser: ChatMessage = {
      id: userMsgId,
      role: "user",
      content: trimmed || (currentFiles.length ? `[Attached ${currentFiles.length} file(s)]` : `[Attached image]`),
      language: language === "hi" ? "hi" : "en",
      createdAt: new Date().toISOString(),
      status: "pending",
      rolePersona: selectedPersona !== "default" ? selectedPersona : null,
      attachedFiles: currentFiles.map((f) => ({ name: f.name, size: f.size, type: f.type })),
      attachedImages: currentImages.map((img) => ({ name: img.file.name, url: img.previewUrl })),
    };

    const localAssistant: ChatMessage = {
      id: assistantMsgId,
      role: "assistant",
      content: "",
      language: language === "hi" ? "hi" : "en",
      createdAt: new Date().toISOString(),
      citations: [],
      thinkingProcess: [],
      status: "pending",
      rolePersona: selectedPersona !== "default" ? selectedPersona : null,
    };

    thread.setData((previous) => {
      const existing = previous?.messages ?? [];
      let nextMessages: ChatMessage[];

      if (options?.regenerateTargetAssistantId) {
        // Replace existing assistant message with pending one
        nextMessages = existing.map((m) =>
          m.id === options.regenerateTargetAssistantId ? localAssistant : m
        );
      } else if (options?.retryUserMessageId) {
        // Update user message and append new assistant message
        nextMessages = [
          ...existing.map((m) => (m.id === options.retryUserMessageId ? localUser : m)),
          localAssistant,
        ];
      } else {
        // Normal append
        nextMessages = [...existing, localUser, localAssistant];
      }
      return { caseId: detail.id, messages: nextMessages };
    });

    // Reset composer inputs
    setDraft("");
    setAttachedFiles([]);
    setAttachedImages([]);

    let accumulatedContent = "";
    let accumulatedCitations: Citation[] = [];
    let answerStarted = false;

    // Extract text from text/plain files to supply in payload
    const filesWithContent: Array<{ name: string; size?: number; type?: string; content?: string }> = [];
    for (const file of currentFiles) {
      if (file.type.includes("text") || file.name.endsWith(".txt")) {
        try {
          const text = await file.text();
          filesWithContent.push({ name: file.name, size: file.size, type: file.type, content: text.slice(0, 4000) });
        } catch {
          filesWithContent.push({ name: file.name, size: file.size, type: file.type });
        }
      } else {
        filesWithContent.push({ name: file.name, size: file.size, type: file.type });
      }
    }

    try {
      await chatApi.stream(
        detail.id,
        {
          content: trimmed,
          language,
          mode,
          caseTitle: detail.title,
          rolePersona: selectedPersona !== "default" ? selectedPersona : undefined,
          attachedFiles: filesWithContent,
          attachedImages: currentImages.map((img) => ({ name: img.file.name })),
          history,
        },
        {
          onAgentStep: (event) => {
            if (typeof event.step !== "string") return;
            const step = (event.step === "verifying_citations" || event.step === "verified_citations")
              ? `${event.step}:${event.evidence_count ?? 0}`
              : event.step;
            thread.setData((previous) => ({
              caseId: detail.id,
              messages: (previous?.messages ?? []).map((m) =>
                m.id === assistantMsgId
                  ? { ...m, thinkingProcess: m.thinkingProcess?.includes(step) ? m.thinkingProcess : [...(m.thinkingProcess ?? []), step] }
                  : m
              ),
            }));
          },
          onToken: (token) => {
            accumulatedContent += token;
            if (!answerStarted) {
              answerStarted = true;
              const writingLabel = "streaming_answer";
              thread.setData((previous) => ({
                caseId: detail.id,
                messages: (previous?.messages ?? []).map((m) =>
                  m.id === assistantMsgId
                    ? { ...m, thinkingProcess: [...(m.thinkingProcess ?? []), writingLabel] }
                    : m
                ),
              }));
            }
            thread.setData((previous) => ({
              caseId: detail.id,
              messages: (previous?.messages ?? []).map((m) =>
                m.id === userMsgId
                  ? { ...m, status: undefined }
                  : m.id === assistantMsgId
                  ? {
                      ...m,
                      content: accumulatedContent,
                      citations: accumulatedCitations,
                      status: "pending",
                    }
                  : m
              ),
            }));
          },
          onCitations: (citations) => {
            accumulatedCitations = citations;
            const sourceLabel = `sources:${citations.length}`;
            thread.setData((previous) => ({
              caseId: detail.id,
              messages: (previous?.messages ?? []).map((m) =>
                m.id === assistantMsgId
                  ? { ...m, citations: accumulatedCitations, thinkingProcess: m.thinkingProcess?.includes(sourceLabel) ? m.thinkingProcess : [...(m.thinkingProcess ?? []), sourceLabel] }
                  : m
              ),
            }));
          },
          onDone: (doneMeta?: { metrics?: any; suggestedQueries?: string[] }) => {
            const elapsed = Math.round((Date.now() - startTime) / 100) / 10;
            const rawMetrics = doneMeta?.metrics;
            const mappedMetrics = rawMetrics
              ? {
                  ttftMs: rawMetrics.ttftMs ?? rawMetrics.ttft_ms,
                  totalLatencyMs: rawMetrics.totalLatencyMs ?? rawMetrics.total_latency_ms,
                  retrievalMs: rawMetrics.retrievalMs ?? rawMetrics.retrieval_ms,
                  tokenCount: rawMetrics.tokenCount ?? rawMetrics.token_count,
                  tokensPerSecond: rawMetrics.tokensPerSecond ?? rawMetrics.tokens_per_second,
                }
              : undefined;
            thread.setData((previous) => ({
              caseId: detail.id,
              messages: (previous?.messages ?? []).map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: accumulatedContent,
                      citations: accumulatedCitations,
                      suggestedQueries: doneMeta?.suggestedQueries ?? m.suggestedQueries,
                      thoughtDurationSeconds: Math.max(elapsed, 1.2),
                      rolePersona: selectedPersona !== "default" ? selectedPersona : null,
                      status: undefined,
                      latencyMetrics: mappedMetrics,
                    }
                  : m
              ),
            }));
          },
          onError: () => {
            // Handled by stream fallback
          },
        },
        abortController.signal
      );
    } catch (error) {
      setSendError(describeError(error, "your question"));
      thread.setData((previous) => ({
        caseId: detail.id,
        messages: (previous?.messages ?? [])
          .map((message) =>
            message.id === userMsgId ? { ...message, status: "failed" as const } : message
          )
          .filter((m) => m.id !== assistantMsgId || m.content.trim().length > 0),
      }));
    } finally {
      setSending(false);
    }
  };

  const retry = (message: ChatMessage) => {
    void send(message.content, { retryUserMessageId: message.id });
  };

  const regenerateAssistantMessage = (assistantMsgId: string) => {
    // Find the previous user prompt in the message list
    const msgIndex = messages.findIndex((m) => m.id === assistantMsgId);
    if (msgIndex === -1) return;

    // Scan backwards for user prompt
    let userPrompt = "";
    for (let i = msgIndex - 1; i >= 0; i--) {
      if (messages[i].role === "user") {
        userPrompt = messages[i].content;
        break;
      }
    }

    if (!userPrompt) {
      userPrompt = "Provide an updated legal analysis for this case based on authentic records.";
    }

    void send(userPrompt, { regenerateTargetAssistantId: assistantMsgId });
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void send(draft);
    }
  };

  const overLimit = draft.length > MESSAGE_MAX_LENGTH;

  const messagesList = (
    <ul className="space-y-4" aria-live="polite">
      {messages.map((message, index) => {
        if (message.role === "user") {
          return (
            <UserMessage
              key={message.id}
              message={message}
              canRetry={message.status === "failed" && !sending}
              onRetry={() => retry(message)}
            />
          );
        }
        const prompt = messages.slice(0, index).reverse().find((item) => item.role === "user")?.content ?? "";
        return (
          <AssistantMessage
            key={message.id}
            message={message}
            prompt={prompt}
            caseId={detail.id}
            isSending={sending}
            onSelectSuggestion={(sug) => void send(sug)}
            onRegenerate={() => regenerateAssistantMessage(message.id)}
          />
        );
      })}
      <li aria-hidden ref={endRef} />
    </ul>
  );

  const nameEditor = editingName ? (
    <div className="mt-1 flex items-center gap-2">
      <input
        ref={nameInputRef}
        defaultValue={chatName}
        className="rounded border border-line bg-paper px-2 py-1 text-sm text-ink outline-none focus:border-courtroom"
      />
      <button type="button" onClick={saveName} className={COFFEE_BTN}>Save</button>
      <button type="button" onClick={() => setEditingName(false)} className="text-[11px] text-muted underline underline-offset-4 hover:text-ink">Cancel</button>
    </div>
  ) : null;

  return (
    <div className="grid gap-10 lg:grid-cols-12 lg:gap-12 relative" ref={chatScrollContainerRef}>
      {/* Hidden File and Image inputs */}
      <input
        type="file"
        ref={fileInputRef}
        onChange={handleFileSelect}
        accept=".pdf,.doc,.docx,.txt"
        multiple
        className="hidden"
      />
      <input
        type="file"
        ref={imageInputRef}
        onChange={handleImageSelect}
        accept="image/*"
        multiple
        className="hidden"
      />

      {/* Floating Scroll to Bottom Button */}
      {showScrollBottom && (
        <button
          type="button"
          onClick={scrollToBottom}
          aria-label="Scroll to newest message"
          className="fixed bottom-24 right-8 z-40 flex h-auto w-fit items-center gap-1.5 rounded-full border border-courtroom/20 bg-courtroom px-3.5 py-2 text-xs font-semibold text-white shadow-lg transition-transform hover:scale-105 active:scale-95 hover:bg-courtroom-deep"
        >
          <ArrowDown className="h-3.5 w-3.5" />
          <span>Latest</span>
        </button>
      )}

      {/* Chat header toolbar */}
      <section className="lg:col-span-12 border-b border-line pb-4 mb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 flex items-center gap-2">
            {editingName ? null : (
              <>
                <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Conversation</p>
                <h2 className="font-serif text-[17px] font-bold leading-tight text-ink truncate max-w-[260px] sm:max-w-md">
                  {chatName}
                </h2>
                <span
                  className="text-[10px] font-medium text-muted border border-line rounded px-1.5 py-0.5 shrink-0"
                  title="This conversation is saved only in this browser. It will not be visible on another device or browser, and will be lost if your browser storage is cleared."
                >
                  Saved in this browser only
                </span>
              </>
            )}
            {nameEditor}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {!editingName && (
              <button
                type="button"
                onClick={() => setEditingName(true)}
                className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-2.5 py-1.5 text-[11px] font-semibold text-ink transition-colors hover:bg-ivory"
              >
                <Edit2 className="h-3.5 w-3.5 text-muted" aria-hidden /> Rename
              </button>
            )}

            {/* Reading Mode Full Width Toggle */}
            <button
              type="button"
              onClick={() => setFullWidthMode(!fullWidthMode)}
              className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-2.5 py-1.5 text-[11px] font-semibold text-ink transition-colors hover:bg-ivory"
              title={fullWidthMode ? "Show sidebar" : "Expand chat area to full width"}
            >
              {fullWidthMode ? (
                <>
                  <Minimize2 className="h-3.5 w-3.5 text-courtroom" />
                  <span className="hidden sm:inline">Split View</span>
                </>
              ) : (
                <>
                  <Maximize2 className="h-3.5 w-3.5 text-courtroom" />
                  <span className="hidden sm:inline">Reading Mode</span>
                </>
              )}
            </button>

            {/* Export History */}
            {messages.length > 0 && (
              <button
                type="button"
                onClick={exportChatHistory}
                className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-2.5 py-1.5 text-[11px] font-semibold text-courtroom transition-colors hover:bg-ivory"
                title="Download complete conversation dossier"
              >
                <Download className="h-3.5 w-3.5 text-brass" />
                <span className="hidden sm:inline">Export</span>
              </button>
            )}

            {/* Clear History */}
            {messages.length > 0 && (
              <button
                type="button"
                onClick={clearChatHistory}
                className="inline-flex items-center gap-1.5 rounded border border-danger/30 bg-paper px-2.5 py-1.5 text-[11px] font-semibold text-danger transition-colors hover:bg-danger-soft/20"
                title="Clear conversation history for this case"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Clear</span>
              </button>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 mt-2.5">
          <PrivacyBadge level={detail.securityLevel || (detail as any).security_level || detail.privacy || "PRIVATE"} />
          <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">
            {(detail.securityLevel || (detail as any).security_level || detail.privacy || "PRIVATE").toUpperCase() === "PRIVATE"
              ? "Solo Chamber · Encrypted & isolated from external web search leakage"
              : (detail.securityLevel || (detail as any).security_level || detail.privacy || "PRIVATE").toUpperCase() === "RESTRICTED"
              ? "Chamber Team · Scoped strictly to authorized collaborators"
              : "Open Docket · Accessible across firm chambers"}
          </span>
        </div>
      </section>

      {/* Main Chat Column */}
      <div className={cn("min-w-0 transition-all", fullWidthMode ? "lg:col-span-12" : "lg:col-span-8")}>
        <p className="text-[12.5px] leading-relaxed text-muted">
          Answers may use case filings and legal authorities retrieved for your question. Check the sources shown with each answer; answers without supporting citations are unverified.
          AI outputs are segregated from the official judicial record and do not constitute legal advice.
        </p>

        <div className="mt-6">
          <ResourceBoundary
            resource={thread}
            loadingLabel="Loading conversation history"
            isEmpty={(data) => data.messages.length === 0 && !sending}
            empty={
              <EmptyState
                compact
                title="No questions in this case yet"
                description="Ask about this case or attach documents. Retrieved sources appear with an answer when available; answers without citations are not source-verified."
              />
            }
          >
            {() => (
              <div className="pb-20 sm:pb-24">
                {messagesList}
              </div>
            )}
          </ResourceBoundary>
        </div>

        {/* Mobile sources accordion (shown on mobile or when full width mode is enabled) */}
        {(fullWidthMode || sources.length > 0) && (
          <details className="mt-6 border-y border-line py-3 lg:hidden">
            <summary className="cursor-pointer text-[13px] font-semibold text-ink flex items-center justify-between">
              <span title="Traceable to a retrieved document, not a check of legal accuracy.">Cited Sources ({sources.length})</span>
              <span className="text-xs text-muted">Expand to review citations</span>
            </summary>
            <div className="pt-4">
              <div className="space-y-3">
                {sources.map((citation) => (
                  <SourceCard key={citation.id} citation={citation} caseId={detail.id} compact />
                ))}
              </div>
            </div>
          </details>
        )}

        {/* Composer */}
        <div className="sticky bottom-0 mt-6 bg-ivory pt-3 pb-[calc(0.5rem+env(safe-area-inset-bottom))] z-30">
          {/* Persona / Role Bar */}
          <div className="mb-2 flex flex-wrap items-center gap-1.5 pb-1 text-[11px]">
            <span className="font-semibold uppercase tracking-wider text-muted text-[10px] shrink-0 mr-1">
              AI Persona:
            </span>
            {PERSONA_OPTIONS.map((opt) => {
              const Icon = opt.icon;
              const active = selectedPersona === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setSelectedPersona(opt.id)}
                  title={opt.desc}
                  className={cn(
                    "inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-1 font-medium transition-all",
                    active
                      ? "border border-amber-600 bg-amber-100 text-amber-950 font-semibold shadow-2xs"
                      : "border border-line bg-paper text-stone-600 hover:border-courtroom/40 hover:text-ink"
                  )}
                >
                  <Icon className="h-3 w-3 text-amber-800" />
                  <span>{opt.label}</span>
                </button>
              );
            })}
          </div>

          {/* Quick Legal Analysis & Drafting Actions */}
          <div className="mb-2.5 flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              disabled={sending}
              onClick={() =>
                void send(
                  "Analyze this document: retrieve relevant precedents and statutory provisions with authentic citations, extract legal entities and statutory citations, and suggest drafting improvements without speculation."
                )
              }
              className="inline-flex items-center gap-1 rounded-full border border-brass/50 bg-paper px-2.5 py-1 text-[11.5px] font-semibold text-courtroom transition-colors hover:bg-ivory disabled:opacity-50"
            >
              <FileText className="h-3 w-3 text-courtroom" />
              <span>Analyze Document</span>
            </button>

            <button
              type="button"
              disabled={sending}
              onClick={() =>
                void send(
                  "Retrieve authentic Supreme Court and High Court precedents and statutory articles relevant to this case without unverified assumptions or outcome predictions."
                )
              }
              className="inline-flex items-center gap-1.5 rounded-full border border-line bg-paper px-2.5 py-1 text-[11.5px] font-medium text-ink transition-colors hover:bg-ivory disabled:opacity-50"
            >
              <Scale className="h-3 w-3 text-brass" />
              <span>Judicial Precedents</span>
            </button>

            <button
              type="button"
              disabled={sending}
              onClick={() => {
                setDraft(
                  "Please build a formal legal petition/document draft for this case (or fill the template below):\n\nIN THE COURT OF [Designation]\nCASE NO.: [Number]\nIN THE MATTER OF: [Petitioner] vs. [Respondent]\n\n1. Synopsis & Chronological List of Dates\n2. Substantive Grounds for Relief\n3. Specific Prayer Clause\n4. Verification & Supporting Affidavit"
                );
                textareaRef.current?.focus();
              }}
              className="inline-flex items-center gap-1.5 rounded-full border border-amber-400 bg-amber-50 px-2.5 py-1 text-[11.5px] font-semibold text-amber-900 transition-colors hover:bg-amber-100 disabled:opacity-50"
            >
              <Edit3 className="h-3 w-3 text-amber-700" />
              <span>Draft Petition / Template</span>
            </button>

            <button
              type="button"
              disabled={sending}
              onClick={() =>
                void send(
                  "Analyze the legal issues, statutory provisions, and judicial jurisdiction applicable to this matter."
                )
              }
              className="inline-flex items-center gap-1.5 rounded-full border border-line bg-paper px-2.5 py-1 text-[11.5px] font-medium text-ink transition-colors hover:bg-ivory disabled:opacity-50"
            >
              <BookOpen className="h-3 w-3 text-brass" />
              <span>Legal Issues &amp; Jurisdiction</span>
            </button>
          </div>

          {sendError && <ErrorState error={sendError} compact className="mb-3" />}

          {/* Attached Files & Images Preview Box */}
          {(attachedFiles.length > 0 || attachedImages.length > 0) && (
            <div className="mb-2 flex flex-wrap items-center gap-2 rounded border border-amber-200 bg-amber-50/70 p-2">
              {attachedFiles.map((f, i) => (
                <span
                  key={i}
                  className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-2 py-1 text-[11.5px] font-medium text-stone-800"
                >
                  <Paperclip className="h-3 w-3 text-stone-500" />
                  <span className="max-w-[140px] truncate">{f.name}</span>
                  <span className="text-[10px] text-muted">({Math.round(f.size / 1024)} KB)</span>
                  <button
                    type="button"
                    onClick={() => removeFile(i)}
                    className="text-stone-400 hover:text-danger transition-colors"
                    aria-label={`Remove ${f.name}`}
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
              {attachedImages.map((img, i) => (
                <div key={i} className="relative flex items-center gap-1 rounded border border-line bg-paper p-1">
                  <img src={img.previewUrl} alt={img.file.name} className="h-10 w-10 object-cover rounded" />
                  <span className="max-w-[100px] truncate text-[11px] text-stone-700">{img.file.name}</span>
                  <button
                    type="button"
                    onClick={() => removeImage(i)}
                    className="p-0.5 text-stone-400 hover:text-danger transition-colors"
                    aria-label={`Remove image ${img.file.name}`}
                  >
                    <X className="h-3 w-3" />
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Input Form */}
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void send(draft);
            }}
            className="border border-line bg-paper shadow-paper"
          >
            <label htmlFor="chat-draft" className="sr-only">
              Ask a question about this case
            </label>
            <textarea
              ref={textareaRef}
              id="chat-draft"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={onKeyDown}
              rows={3}
              disabled={blocked || sending}
              placeholder={
                blocked
                  ? "The case intelligence service is currently not connected."
                  : language === "hi"
                  ? "केस के साक्ष्यों, कानूनी धाराओं, या याचिका प्रारूपण के बारे में पूछें…"
                  : "Ask about case documents, draft a petition template, or attach files from your computer…"
              }
              className={cn(
                "w-full resize-none bg-transparent px-4 py-3 text-[14.5px] sm:text-[15px] leading-relaxed text-ink outline-none placeholder:font-serif placeholder:italic placeholder:text-muted/70 disabled:cursor-not-allowed min-h-[96px] max-h-[200px] overflow-y-auto",
                language === "hi" && "placeholder:font-devanagari placeholder:not-italic",
              )}
            />

            {/* Bottom Bar: Attachments, Modes & Actions */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft px-3 py-2 bg-paper">
              <div className="flex flex-wrap items-center gap-1.5">
                {/* File Attachment Button */}
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  title="Attach documents (.pdf, .doc, .docx, .txt)"
                  className="inline-flex items-center gap-1 rounded-md border border-line bg-ivory/50 px-2.5 py-1 text-[11.5px] font-medium text-courtroom transition-colors hover:bg-ivory active:scale-95"
                >
                  <Paperclip className="h-3.5 w-3.5 text-muted" />
                  <span className="hidden sm:inline">Add File</span>
                </button>

                {/* Image Upload Button */}
                <button
                  type="button"
                  onClick={() => imageInputRef.current?.click()}
                  title="Attach scanned document photos or exhibits"
                  className="inline-flex items-center gap-1 rounded-md border border-line bg-ivory/50 px-2.5 py-1 text-[11.5px] font-medium text-courtroom transition-colors hover:bg-ivory active:scale-95"
                >
                  <ImageIcon className="h-3.5 w-3.5 text-muted" />
                  <span className="hidden sm:inline">Add Image</span>
                </button>

                {/* Voice Input Button */}
                <button
                  type="button"
                  onClick={toggleVoiceInput}
                  title={isListening ? "Stop voice dictation" : "Start voice dictation (English/Hindi)"}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11.5px] font-semibold transition-all active:scale-95",
                    isListening
                      ? "animate-pulse border border-danger bg-danger-soft text-danger"
                      : "border border-line bg-ivory/50 text-courtroom hover:bg-ivory"
                  )}
                >
                  {isListening ? (
                    <>
                      <MicOff className="h-3.5 w-3.5 text-danger animate-bounce" />
                      <span>Listening...</span>
                    </>
                  ) : (
                    <>
                      <Mic className="h-3.5 w-3.5 text-muted" />
                      <span className="hidden sm:inline">Voice</span>
                    </>
                  )}
                </button>

                <span className="mx-1 h-3.5 w-px bg-line" />

                {/* Scope Mode Buttons */}
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => setMode("all")}
                    title="Search case files, judicial precedents and statutory graph"
                    className={cn(
                      "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold transition-colors",
                      mode === "all"
                        ? "bg-courtroom text-white shadow-2xs"
                        : "border border-line bg-paper text-muted hover:border-courtroom hover:text-ink"
                    )}
                  >
                    <Scale className="h-3 w-3" />
                    <span>{language === "hi" ? "सभी" : "All"}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setMode("rag")}
                    title="Search case documents only (RAG)"
                    className={cn(
                      "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold transition-colors",
                      mode === "rag"
                        ? "bg-courtroom text-white shadow-2xs"
                        : "border border-line bg-paper text-muted hover:border-courtroom hover:text-ink"
                    )}
                  >
                    <BookOpen className="h-3 w-3" />
                    <span>{language === "hi" ? "दस्तावेज़" : "Docs"}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setMode("graph")}
                    title="Search statutory graph and crosswalks"
                    className={cn(
                      "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold transition-colors",
                      mode === "graph"
                        ? "bg-courtroom text-white shadow-2xs"
                        : "border border-line bg-paper text-muted hover:border-courtroom hover:text-ink"
                    )}
                  >
                    <Network className="h-3 w-3" />
                    <span>{language === "hi" ? "ग्राफ़" : "Graph"}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setMode("web")}
                    title="Live Web precedent lookup"
                    className={cn(
                      "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold transition-colors",
                      mode === "web"
                        ? "bg-courtroom text-white shadow-2xs"
                        : "border border-line bg-paper text-muted hover:border-courtroom hover:text-ink"
                    )}
                  >
                    <Globe className="h-3 w-3" />
                    <span>{language === "hi" ? "वेब" : "Web"}</span>
                  </button>
                </div>
              </div>

              {sending ? (
                <button
                  type="button"
                  onClick={stopGenerating}
                  className="inline-flex items-center gap-1.5 rounded border border-danger/40 bg-danger-soft px-3 py-1.5 text-[11.5px] font-semibold text-danger transition-colors hover:bg-danger/20 active:scale-95"
                >
                  <X className="h-3.5 w-3.5" />
                  <span>{language === "hi" ? "रोकें" : "Stop"}</span>
                </button>
              ) : (
                <Button
                  type="submit"
                  size="sm"
                  loading={sending}
                  disabled={
                    blocked ||
                    (!draft.trim() && attachedFiles.length === 0 && attachedImages.length === 0) ||
                    overLimit
                  }
                  leadingIcon={<Send className="h-3.5 w-3.5" aria-hidden />}
                >
                  {language === "hi" ? "अधिवक्ता से पूछें" : "Ask Counsel"}
                </Button>
              )}
            </div>
          </form>
        </div>
      </div>

      {/* Right sidebar: evidence and citations (hidden in full width mode) */}
      {!fullWidthMode && (
        <aside className="hidden lg:col-span-4 lg:block">
          <div className="lg:sticky lg:top-24">
            <div className="flex items-center justify-between mb-1">
              <SectionTitle
                title={language === "hi" ? "उद्धृत स्रोत" : "Cited Sources"}
                description={language === "hi"
                  ? `साक्ष्य व नज़ीरें (${displayedSources.length}) — प्राप्त दस्तावेज़ से सत्यापित।`
                  : `Evidence & precedents (${displayedSources.length}). Traceable to a retrieved document — not a check of legal accuracy.`}
              />
              {sources.length > 0 && latestSources.length > 0 && (
                <div className="flex items-center rounded border border-line bg-paper p-0.5 text-[10.5px]">
                  <button
                    type="button"
                    onClick={() => setSidebarScope("latest")}
                    className={cn(
                      "rounded px-2 py-0.5 font-medium transition-colors cursor-pointer",
                      sidebarScope === "latest" ? "bg-amber-100 font-semibold text-amber-900" : "text-muted hover:text-ink"
                    )}
                  >
                    Current
                  </button>
                  <button
                    type="button"
                    onClick={() => setSidebarScope("all")}
                    className={cn(
                      "rounded px-2 py-0.5 font-medium transition-colors cursor-pointer",
                      sidebarScope === "all" ? "bg-amber-100 font-semibold text-amber-900" : "text-muted hover:text-ink"
                    )}
                  >
                    All ({sources.length})
                  </button>
                </div>
              )}
            </div>
            {displayedSources.length === 0 ? (
              <p className="mt-3 text-[13px] leading-relaxed text-muted">
                No sources are available yet. Retrieved documents and authorities will appear here; answers without displayed citations are not source-verified.
              </p>
            ) : (
              <div className="mt-4 space-y-3 max-h-[calc(100vh-180px)] overflow-y-auto pr-1">
                {displayedSources.map((citation) => (
                  <SourceCard key={citation.id} citation={citation} caseId={detail.id} compact />
                ))}
              </div>
            )}
          </div>
        </aside>
      )}
    </div>
  );
}
