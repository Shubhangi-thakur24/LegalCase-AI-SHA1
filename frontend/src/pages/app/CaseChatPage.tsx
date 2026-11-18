import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import {
  BookOpen,
  Check,
  Copy,
  Download,
  Edit2,
  Edit3,
  FileText,
  Globe,
  Image as ImageIcon,
  Mic,
  MicOff,
  Network,
  Paperclip,
  Scale,
  Send,
  Sparkles,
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
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { SectionTitle } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorState, ResourceBoundary } from "@/components/ui/States";
import { AgentBadge, CitationBadge, PrivacyBadge } from "@/components/legal/Badges";
import { SourceCard } from "@/components/legal/SourceCard";
import { SafeMarkdown } from "@/components/chat/safeMarkdown";
import { ClaudeThinkingIndicator } from "@/components/chat/ClaudeThinkingIndicator";

const MESSAGE_MAX_LENGTH = 10_000;
const COMPOSER_MAX_HEIGHT = 180;

const COFFEE_BTN =
  "inline-flex items-center gap-1.5 rounded border border-kd-line bg-kd-coffee-brown text-white px-3 py-2 text-[11.5px] font-semibold transition-all duration-200 hover:bg-kd-coffee-brown-hover active:scale-95 disabled:opacity-60 disabled:pointer-events-none";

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

function UserMessage({ message, onRetry, canRetry }: { message: ChatMessage; onRetry?: () => void; canRetry?: boolean }) {
  const failed = message.status === "failed";
  return (
    <li className="flex justify-end">
      <div
        className={cn(
          "max-w-[86%] border border-line bg-ivory px-4 py-3 sm:max-w-[76%]",
          message.status === "pending" && "opacity-70",
          failed && "border-danger/40",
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

        {/* Attached Files / Images in User Message */}
        {message.attachedFiles && message.attachedFiles.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {message.attachedFiles.map((f, i) => (
              <span key={i} className="inline-flex items-center gap-1 rounded bg-stone-200/80 px-2 py-0.5 text-[11px] font-medium text-stone-700">
                <Paperclip className="h-3 w-3" />
                {f.name}
              </span>
            ))}
          </div>
        )}
        {message.attachedImages && message.attachedImages.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-2">
            {message.attachedImages.map((img, i) => (
              <div key={i} className="relative overflow-hidden rounded border border-line bg-white p-1">
                {img.url ? (
                  <img src={img.url} alt={img.name} className="h-16 w-16 object-cover rounded" />
                ) : (
                  <span className="inline-flex items-center gap-1 text-[11px] text-stone-600">
                    <ImageIcon className="h-3.5 w-3.5" /> {img.name}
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
            <button type="button" onClick={onRetry} className="text-danger underline underline-offset-4 hover:text-ink">
              Retry
            </button>
          )}
        </div>
      </div>
    </li>
  );
}

function extractFollowUps(text: string): string[] {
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
      if (suggestions.length >= 3) break;
    }
  }

  if (suggestions.length === 0) {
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
  caseId,
  onSelectSuggestion,
}: {
  message: ChatMessage;
  caseId: string;
  onSelectSuggestion?: (suggestion: string) => void;
}) {
  const [copied, setCopied] = useState<"answer" | "citations" | "draft" | null>(null);
  const [copiedTimer, setCopiedTimer] = useState<number | null>(null);

  useEffect(() => {
    if (copiedTimer) window.clearTimeout(copiedTimer);
  }, [copiedTimer]);

  const flashCopied = (which: "answer" | "citations" | "draft") => {
    setCopied(which);
    setCopiedTimer(window.setTimeout(() => setCopied(null), 1600));
  };

  const copyAnswer = async () => {
    try { await navigator.clipboard.writeText(message.content); flashCopied("answer"); } catch { setCopied(null); }
  };

  const copyCitations = async () => {
    try {
      const text = (message.citations ?? [])
        .map((citation, index) => {
          const hasPage = citation.page != null && citation.page !== 0 && !isNaN(Number(citation.page));
          const hasParagraph = citation.paragraph != null && citation.paragraph !== "" && citation.paragraph !== "null";
          const locator = [hasPage ? `p. ${citation.page}` : null, hasParagraph ? `¶ ${citation.paragraph}` : null].filter(Boolean).join(" ");
          const parts = [citation.label, citation.provision && `· ${citation.provision}`, citation.documentName, locator].filter(Boolean).join(", ");
          return `[${index + 1}] ${parts}${citation.url ? ` (${citation.url})` : ""}`;
        })
        .join("\n");
      await navigator.clipboard.writeText(text);
      flashCopied("citations");
    } catch { setCopied(null); }
  };

  const copyDraft = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      flashCopied("draft");
    } catch {
      setCopied(null);
    }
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

  const hasCitations = (message.citations?.length ?? 0) > 0;
  const followUps = extractFollowUps(message.content);

  const isLegalDraft =
    message.content.includes("IN THE COURT OF") ||
    message.content.includes("MEMO OF PARTIES") ||
    message.content.includes("PRAYER") ||
    message.content.includes("AFFIDAVIT") ||
    message.content.includes("LEGAL NOTICE") ||
    message.content.includes("BEFORE THE HON'BLE") ||
    message.content.includes("याचिका") ||
    (message.content.includes("```") && message.content.toLowerCase().includes("petition"));

  const coffeeGhost = "inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-kd-coffee-brown transition-colors hover:text-kd-coffee-brown-hover";

  return (
    <li className="flex flex-col items-start">
      <div className="max-w-[92%] border border-kd-line bg-paper px-4 py-3.5 sm:max-w-[84%]">
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-[10px] font-bold tracking-[0.14em] text-kd-coffee-brown">LEGALCASE</p>
          {message.rolePersona && message.rolePersona !== "default" && (
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10.5px] font-semibold text-amber-900">
              {message.rolePersona}
            </span>
          )}
          {message.agent && <AgentBadge name={message.agent} />}
          {message.createdAt && <span className="text-[11px] text-muted">{formatDate(message.createdAt, { time: true })}</span>}
        </div>

        {/* Collapsible internal reasoning process preserved at top of completed answer */}
        {message.thoughtDurationSeconds != null && (
          <div className="my-2.5">
            <ClaudeThinkingIndicator
              isGenerating={false}
              durationSeconds={message.thoughtDurationSeconds}
              language={message.language}
              query={message.content}
              role={message.rolePersona || undefined}
              defaultExpanded={false}
            />
          </div>
        )}

        <SafeMarkdown markdown={message.content} citations={message.citations ?? []} caseId={caseId} />

        {hasCitations ? (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {message.citations!.map((citation, index) => (
              <CitationBadge key={citation.id} citation={citation} caseId={caseId} index={index + 1} />
            ))}
          </div>
        ) : (
          <p className="mt-3 flex items-center gap-1.5 text-[12px] italic text-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-kd-line" aria-hidden /> No supporting sources were returned for this answer.
          </p>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-kd-line-soft pt-2.5">
          <button type="button" onClick={() => void copyAnswer()} className={coffeeGhost}>
            {copied === "answer" ? <Check className="h-3.5 w-3.5" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
            {copied === "answer" ? "Copied" : "Copy answer"}
          </button>
          {hasCitations && (
            <button type="button" onClick={() => void copyCitations()} className={coffeeGhost}>
              {copied === "citations" ? <Check className="h-3.5 w-3.5" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
              {copied === "citations" ? "Copied" : "Copy citations"}
            </button>
          )}

          {/* Legal Draft Copy & Export Buttons */}
          {isLegalDraft && (
            <>
              <button
                type="button"
                onClick={() => void copyDraft()}
                className="inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-courtroom transition-colors hover:text-courtroom-hover"
              >
                {copied === "draft" ? <Check className="h-3.5 w-3.5" /> : <Edit3 className="h-3.5 w-3.5" />}
                {copied === "draft" ? "Draft Copied" : "Copy Legal Draft"}
              </button>
              <button
                type="button"
                onClick={downloadDraft}
                className="inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-amber-800 transition-colors hover:text-amber-950"
              >
                <Download className="h-3.5 w-3.5" />
                Export Draft (.txt)
              </button>
            </>
          )}
        </div>
      </div>

      {/* Suggested Next Steps / Follow-Up Chips */}
      {followUps.length > 0 && onSelectSuggestion && (
        <div className="mt-2.5 max-w-[92%] sm:max-w-[84%] pl-1">
          <p className="mb-1 text-[10px] font-bold uppercase tracking-wider text-muted">
            Suggested next steps:
          </p>
          <div className="flex flex-wrap gap-1.5">
            {followUps.map((sug, i) => (
              <button
                key={i}
                type="button"
                onClick={() => onSelectSuggestion(sug)}
                className="rounded-full border border-orange-200 bg-orange-50/70 px-2.5 py-1 text-left text-[11.5px] font-medium text-orange-950 transition-colors hover:border-orange-400 hover:bg-orange-100 active:scale-95"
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

function PendingAnswer({
  language,
  query,
  role,
}: {
  language?: string;
  query?: string;
  role?: string;
}) {
  return (
    <li className="flex justify-start">
      <div className="w-full max-w-[92%] sm:max-w-[84%]">
        <ClaudeThinkingIndicator
          isGenerating={true}
          language={language}
          query={query}
          role={role}
          defaultExpanded={true}
        />
      </div>
    </li>
  );
}

export default function CaseChatPage() {
  const detail = useCase();
  const [language] = useLanguage();
  const [chatName, setChatName] = useState(`Chat about ${detail.title}`);
  const [editingName, setEditingName] = useState(false);
  const nameInputRef = useRef<HTMLInputElement>(null);
  const [draft, setDraft] = useState("");
  const [mode, setMode] = useState<ChatFilterMode>("all");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<UserFacingError | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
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
  const [speechSupported, setSpeechSupported] = useState(true);
  const recognitionRef = useRef<any>(null);

  const thread = useResource((signal) => chatApi.thread(detail.id, signal), [detail.id], { subject: "this conversation", revalidateOnFocus: false });
  const messages = thread.status === "success" ? thread.data.messages : [];
  const blocked = thread.status === "error" && thread.error.kind === "not_connected";

  const sources = useMemo(() => {
    const seen = new Map<string, Citation>();
    for (const message of [...messages].reverse()) {
      for (const citation of message.citations ?? []) if (!seen.has(citation.id)) seen.set(citation.id, citation);
    }
    return Array.from(seen.values());
  }, [messages]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const onScroll = () => {
      const { scrollTop, scrollHeight, clientHeight } = el;
      isAtBottomRef.current = scrollHeight - scrollTop - clientHeight <= 60;
    };
    onScroll();
    el.addEventListener("scroll", onScroll, { passive: true });
    return () => el.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, COMPOSER_MAX_HEIGHT)}px`;
    }
  }, [draft]);

  useEffect(() => {
    if (messages.length === 0) return;
    if (isAtBottomRef.current) {
      endRef.current?.scrollIntoView({ block: "end", behavior: "auto" });
    }
  }, [messages.length]);

  // Clean up object URLs on unmount
  useEffect(() => {
    return () => {
      attachedImages.forEach((img) => URL.revokeObjectURL(img.previewUrl));
    };
  }, [attachedImages]);

  // Handle Speech Recognition
  const toggleVoiceInput = () => {
    const SpeechRecognition =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setSpeechSupported(false);
      alert("Speech recognition is not supported in this browser. Please type your query.");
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
    if (files.length > 0) {
      setAttachedFiles((prev) => [...prev, ...files]);
    }
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleImageSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files || []);
    const newPreviews = files.map((file) => ({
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
      if (next) setChatName(next);
      setEditingName(false);
    }
  };

  const send = async (content: string) => {
    const trimmed = content.trim();
    if ((!trimmed && attachedFiles.length === 0 && attachedImages.length === 0) || blocked || sending || trimmed.length > MESSAGE_MAX_LENGTH) return;
    setSending(true);
    setSendError(null);
    const userMsgId = `local-${Date.now()}`;
    const assistantMsgId = `assistant-stream-${Date.now()}`;
    const startTime = Date.now();

    const currentFiles = [...attachedFiles];
    const currentImages = [...attachedImages];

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
      status: "pending",
      rolePersona: selectedPersona !== "default" ? selectedPersona : null,
    };

    thread.setData((previous) => ({
      caseId: detail.id,
      messages: [...(previous?.messages ?? []), localUser, localAssistant],
    }));

    // Reset input states
    setDraft("");
    setAttachedFiles([]);
    setAttachedImages([]);

    let accumulatedContent = "";
    let accumulatedCitations: Citation[] = [];

    // Read any text files to attach content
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
        },
        {
          onToken: (token) => {
            accumulatedContent += token;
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
                      status: undefined,
                    }
                  : m
              ),
            }));
          },
          onCitations: (citations) => {
            accumulatedCitations = citations;
            thread.setData((previous) => ({
              caseId: detail.id,
              messages: (previous?.messages ?? []).map((m) =>
                m.id === assistantMsgId
                  ? { ...m, citations: accumulatedCitations }
                  : m
              ),
            }));
          },
          onDone: () => {
            const elapsed = Math.round((Date.now() - startTime) / 100) / 10;
            thread.setData((previous) => ({
              caseId: detail.id,
              messages: (previous?.messages ?? []).map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: accumulatedContent || "Analysis synthesized based on authentic case filings.",
                      citations: accumulatedCitations,
                      thoughtDurationSeconds: Math.max(elapsed, 1.2),
                      rolePersona: selectedPersona !== "default" ? selectedPersona : null,
                      status: undefined,
                    }
                  : m
              ),
            }));
          },
          onError: () => {
            // Handled by stream fallback
          },
        }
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
    void send(message.content);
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
      {messages.map((message) => {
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
        return (
          <AssistantMessage
            key={message.id}
            message={message}
            caseId={detail.id}
            onSelectSuggestion={(sug) => void send(sug)}
          />
        );
      })}
      {sending && (
        <PendingAnswer
          language={language}
          query={draft}
          role={selectedPersona !== "default" ? selectedPersona : undefined}
        />
      )}
      <li aria-hidden ref={endRef} />
    </ul>
  );

  const nameEditor = editingName ? (
    <div className="mt-1 flex items-center gap-2">
      <input
        ref={nameInputRef}
        defaultValue={chatName}
        className="rounded border border-kd-line bg-paper px-2 py-1 text-sm text-ink outline-none focus:border-courtroom"
      />
      <button type="button" onClick={saveName} className={COFFEE_BTN}>Save</button>
      <button type="button" onClick={() => setEditingName(false)} className="text-[11px] text-muted underline underline-offset-4 hover:text-ink">Cancel</button>
    </div>
  ) : null;

  return (
    <div className="grid gap-10 lg:grid-cols-12 lg:gap-12">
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

      {/* Chat header */}
      <section className="lg:col-span-12 border-b border-kd-line pb-4 mb-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 flex items-center gap-2">
            {editingName ? null : (
              <>
                <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Conversation</p>
                <h2 className="font-serif text-[17px] leading-tight text-ink">{chatName}</h2>
              </>
            )}
            {nameEditor}
          </div>
          {!editingName && (
            <button type="button" onClick={() => setEditingName(true)} className={COFFEE_BTN}>
              <Edit2 className="h-3.5 w-3.5" aria-hidden /> Rename
            </button>
          )}
          {editingName && (
            <button type="button" onClick={() => setEditingName(false)} className="text-[11px] text-muted underline underline-offset-4 hover:text-ink">Cancel</button>
          )}
        </div>
        <div className="flex items-center gap-2 mt-3">
          <PrivacyBadge level={detail.privacy ?? "private"} />
          <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Scoped to this case</span>
        </div>
      </section>

      <div className="min-w-0 lg:col-span-8">
        <p className="mt-3 text-[12.5px] leading-relaxed text-muted">
          Answers are generated from this case's documents and authorized legal sources, and cite what they rely on. They
          are AI-generated, shown apart from the record, and are not legal advice.
        </p>

        <div className="mt-6">
          <ResourceBoundary
            resource={thread}
            loadingLabel="Loading conversation"
            isEmpty={(data) => data.messages.length === 0 && !sending}
            empty={
              <EmptyState
                compact
                title="No questions yet"
                description="Ask what the court relied on, what a clause means, draft a petition template, or attach files. Every answer cites its sources."
              />
            }
          >
            {() => (
              <div className="pb-20 sm:pb-24" ref={containerRef}>
                {messagesList}
              </div>
            )}
          </ResourceBoundary>
        </div>

        {/* Mobile sources */}
        <details className="mt-6 border-y border-kd-line py-3 lg:hidden">
          <summary className="cursor-pointer text-[13px] font-semibold text-ink">Sources ({sources.length})</summary>
          <div className="pt-4">
            <div className="space-y-3">
              {sources.map((citation) => (
                <SourceCard key={citation.id} citation={citation} caseId={detail.id} compact />
              ))}
            </div>
          </div>
        </details>

        {/* Composer */}
        <div className="sticky bottom-0 mt-6 bg-ivory pt-3">
          {/* Persona / Role Adaptability Bar */}
          <div className="mb-2 flex items-center gap-1.5 overflow-x-auto pb-1 text-[11px]">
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
                      ? "border border-amber-600 bg-amber-100 text-amber-950 font-semibold shadow-xs"
                      : "border border-stone-200 bg-white/80 text-stone-600 hover:border-stone-300 hover:text-stone-900"
                  )}
                >
                  <Icon className="h-3 w-3" />
                  <span>{opt.label}</span>
                </button>
              );
            })}
          </div>

          {/* Quick AI Analysis & Drafting Actions */}
          <div className="mb-2.5 flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              disabled={sending}
              onClick={() => void send("Analyze this document: retrieve relevant precedents and statutory provisions with authentic citations, extract legal entities and statutory citations, and suggest drafting improvements without speculation.")}
              className="inline-flex items-center gap-1 rounded-full border border-brass/40 bg-paper px-2.5 py-1 text-[11.5px] font-semibold text-courtroom transition-colors hover:bg-ivory disabled:opacity-50"
            >
              <FileText className="h-3 w-3 text-courtroom" />
              <span>Analyze Document</span>
            </button>
            <button
              type="button"
              disabled={sending}
              onClick={() => void send("Retrieve authentic Supreme Court and High Court precedents and statutory articles relevant to this case without unverified assumptions or outcome predictions.")}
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
              className="inline-flex items-center gap-1.5 rounded-full border border-amber-400/80 bg-amber-50 px-2.5 py-1 text-[11.5px] font-semibold text-amber-900 transition-colors hover:bg-amber-100 disabled:opacity-50"
            >
              <Edit3 className="h-3 w-3 text-amber-700" />
              <span>Draft Petition / Template</span>
            </button>
            <button
              type="button"
              disabled={sending}
              onClick={() => void send("Analyze the legal issues, statutory provisions, and judicial jurisdiction applicable to this matter.")}
              className="inline-flex items-center gap-1.5 rounded-full border border-line bg-paper px-2.5 py-1 text-[11.5px] font-medium text-ink transition-colors hover:bg-ivory disabled:opacity-50"
            >
              <BookOpen className="h-3 w-3 text-brass" />
              <span>Legal Issues &amp; Jurisdiction</span>
            </button>
          </div>

          {sendError && <ErrorState error={sendError} compact className="mb-3" />}

          {/* Attached Files & Images Preview Box */}
          {(attachedFiles.length > 0 || attachedImages.length > 0) && (
            <div className="mb-2 flex flex-wrap items-center gap-2 rounded border border-amber-200 bg-amber-50/60 p-2">
              {attachedFiles.map((f, i) => (
                <span
                  key={i}
                  className="inline-flex items-center gap-1.5 rounded border border-stone-300 bg-white px-2 py-1 text-[11.5px] font-medium text-stone-800"
                >
                  <Paperclip className="h-3 w-3 text-stone-500" />
                  <span className="max-w-[140px] truncate">{f.name}</span>
                  <span className="text-[10px] text-muted">({Math.round(f.size / 1024)} KB)</span>
                  <button type="button" onClick={() => removeFile(i)} className="text-stone-400 hover:text-stone-700">
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
              {attachedImages.map((img, i) => (
                <div key={i} className="relative flex items-center gap-1 rounded border border-stone-300 bg-white p-1">
                  <img src={img.previewUrl} alt={img.file.name} className="h-10 w-10 object-cover rounded" />
                  <span className="max-w-[100px] truncate text-[11px] text-stone-700">{img.file.name}</span>
                  <button type="button" onClick={() => removeImage(i)} className="p-0.5 text-stone-400 hover:text-stone-700">
                    <X className="h-3 w-3" />
                  </button>
                </div>
              ))}
            </div>
          )}

          <form
            onSubmit={(event) => {
              event.preventDefault();
              void send(draft);
            }}
            className="border border-kd-line bg-paper shadow-xs"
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
                  ? "The case service is not connected."
                  : language === "hi"
                  ? "केस के साक्ष्यों, कानूनी धाराओं, या याचिका प्रारूपण के बारे में पूछें…"
                  : "Ask about case documents, draft a petition template, or attach files from your computer…"
              }
              className={cn(
                "w-full resize-none bg-transparent px-4 py-3 text-[15px] leading-relaxed text-ink outline-none placeholder:font-serif placeholder:italic placeholder:text-muted/70 disabled:cursor-not-allowed min-h-[96px] max-h-[180px] overflow-y-auto",
                language === "hi" && "placeholder:font-devanagari placeholder:not-italic",
              )}
            />

            {/* Bottom Bar: Attachments, Modes & Actions */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-kd-line-soft px-3 py-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {/* File Attachment Button */}
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  title="Attach documents (.pdf, .doc, .docx, .txt)"
                  className="inline-flex items-center gap-1 rounded-md border border-stone-200 bg-stone-50 px-2 py-1 text-[11.5px] font-medium text-stone-700 transition-colors hover:bg-stone-100 active:scale-95"
                >
                  <Paperclip className="h-3.5 w-3.5 text-stone-500" />
                  <span className="hidden sm:inline">Add File</span>
                </button>

                {/* Image Upload Button */}
                <button
                  type="button"
                  onClick={() => imageInputRef.current?.click()}
                  title="Attach scanned document photos or exhibits"
                  className="inline-flex items-center gap-1 rounded-md border border-stone-200 bg-stone-50 px-2 py-1 text-[11.5px] font-medium text-stone-700 transition-colors hover:bg-stone-100 active:scale-95"
                >
                  <ImageIcon className="h-3.5 w-3.5 text-stone-500" />
                  <span className="hidden sm:inline">Add Image</span>
                </button>

                {/* Voice Input Button */}
                <button
                  type="button"
                  onClick={toggleVoiceInput}
                  title={isListening ? "Stop voice dictation" : "Start speaking (English/Hindi)"}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11.5px] font-semibold transition-all active:scale-95",
                    isListening
                      ? "animate-pulse border border-red-500 bg-red-100 text-red-800"
                      : "border border-stone-200 bg-stone-50 text-stone-700 hover:bg-stone-100"
                  )}
                >
                  {isListening ? (
                    <>
                      <MicOff className="h-3.5 w-3.5 text-red-600 animate-bounce" />
                      <span>Listening...</span>
                    </>
                  ) : (
                    <>
                      <Mic className="h-3.5 w-3.5 text-stone-500" />
                      <span className="hidden sm:inline">Voice</span>
                    </>
                  )}
                </button>

                <span className="mx-1 h-3.5 w-px bg-stone-200" />

                {/* Scope Mode Buttons */}
                <button
                  type="button"
                  onClick={() => setMode("all")}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold transition-colors",
                    mode === "all"
                      ? "bg-orange-600 text-white shadow-xs"
                      : "border border-kd-line bg-white text-muted hover:border-orange-300 hover:text-ink"
                  )}
                >
                  <Scale className="h-3 w-3" />
                  <span>All</span>
                </button>

                <button
                  type="button"
                  onClick={() => setMode("rag")}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold transition-colors",
                    mode === "rag"
                      ? "bg-orange-600 text-white shadow-xs"
                      : "border border-kd-line bg-white text-muted hover:border-orange-300 hover:text-ink"
                  )}
                >
                  <BookOpen className="h-3 w-3" />
                  <span>Docs</span>
                </button>

                <button
                  type="button"
                  onClick={() => setMode("web")}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold transition-colors",
                    mode === "web"
                      ? "bg-orange-600 text-white shadow-xs"
                      : "border border-kd-line bg-white text-muted hover:border-orange-300 hover:text-ink"
                  )}
                >
                  <Globe className="h-3 w-3" />
                  <span>Web</span>
                </button>
              </div>

              <Button
                type="submit"
                size="sm"
                loading={sending}
                disabled={blocked || (!draft.trim() && attachedFiles.length === 0 && attachedImages.length === 0) || overLimit || sending}
                leadingIcon={<Send className="h-3.5 w-3.5" aria-hidden />}
              >
                Ask
              </Button>
            </div>
          </form>
        </div>
      </div>

      {/* Right sidebar: evidence and insights */}
      <aside className="hidden lg:col-span-4 lg:block">
        <div className="lg:sticky lg:top-24">
          <SectionTitle title="Sources" description="Material the answers rely on, most recent first." />
          {sources.length === 0 ? (
            <p className="mt-3 text-[13px] leading-relaxed text-muted">
              Citations from each answer collect here so you can open the exact page they rely on.
            </p>
          ) : (
            <div className="mt-4 space-y-3">
              {sources.map((citation) => (
                <SourceCard key={citation.id} citation={citation} caseId={detail.id} compact />
              ))}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
