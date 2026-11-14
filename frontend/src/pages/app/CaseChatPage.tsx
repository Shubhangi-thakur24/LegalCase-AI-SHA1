import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Check, Copy, Edit2, Globe, RefreshCw, Send } from "lucide-react";
import { chatApi } from "@/api/chat";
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

const MESSAGE_MAX_LENGTH = 10_000;
const COMPOSER_MAX_HEIGHT = 180;

const COFFEE_BTN =
  "inline-flex items-center gap-1.5 rounded border border-kd-line bg-kd-coffee-brown text-white px-3 py-2 text-[11.5px] font-semibold transition-all duration-200 hover:bg-kd-coffee-brown-hover active:scale-95 disabled:opacity-60 disabled:pointer-events-none";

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
          {message.status === "pending" && <span className="ml-2 font-medium normal-case tracking-normal">· sending</span>}
          {failed && <span className="ml-2 font-medium normal-case tracking-normal text-danger">· not sent</span>}
        </p>
        <p className={cn("mt-1 whitespace-pre-wrap font-serif text-[16px] leading-relaxed text-ink", message.language === "hi" && "font-devanagari")}>
          {message.content}
        </p>
        {failed && canRetry && (
          <div className="mt-2.5 flex items-center gap-3">
            <button type="button" onClick={onRetry} className={COFFEE_BTN}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden /> Retry
            </button>
          </div>
        )}
      </div>
    </li>
  );
}

function AssistantMessage({ message, caseId, onRegenerate, canRegenerate }: { message: ChatMessage; caseId: string; onRegenerate?: () => void; canRegenerate?: boolean }) {
  const [copied, setCopied] = useState<"answer" | "citations" | null>(null);
  const [copiedTimer, setCopiedTimer] = useState<number | null>(null);

  useEffect(() => {
    if (copiedTimer) window.clearTimeout(copiedTimer);
  }, [copiedTimer]);

  const flashCopied = (which: "answer" | "citations") => {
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
          const locator = [citation.page != null ? `p. ${citation.page}` : null, citation.paragraph != null ? `¶ ${citation.paragraph}` : null].filter(Boolean).join(" ");
          const parts = [citation.label, citation.provision && `· ${citation.provision}`, citation.documentName, locator].filter(Boolean).join(", ");
          return `[${index + 1}] ${parts}${citation.url ? ` (${citation.url})` : ""}`;
        })
        .join("\n");
      await navigator.clipboard.writeText(text);
      flashCopied("citations");
    } catch { setCopied(null); }
  };

  const hasCitations = (message.citations?.length ?? 0) > 0;

  const coffeeGhost = "inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-kd-coffee-brown transition-colors hover:text-kd-coffee-brown-hover";

  return (
    <li className="flex justify-start">
      <div className="max-w-[92%] border border-kd-line bg-paper px-4 py-3.5 sm:max-w-[84%]">
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-[10px] font-bold tracking-[0.14em] text-kd-coffee-brown">LEGALCASE</p>
          {message.agent && <AgentBadge name={message.agent} />}
          {message.createdAt && <span className="text-[11px] text-muted">{formatDate(message.createdAt, { time: true })}</span>}
        </div>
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
          {canRegenerate && (
            <button type="button" onClick={onRegenerate} className={COFFEE_BTN}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden /> Regenerate
            </button>
          )}
        </div>
      </div>
    </li>
  );
}

function PendingAnswer() {
  return (
    <li className="flex justify-start">
      <div className="flex max-w-[80%] items-center gap-2 border border-kd-coffee-brown/25 bg-paper px-4 py-3">
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-kd-coffee-brown/40 motion-reduce:animate-none" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-kd-coffee-brown" />
        </span>
        <p className="text-[13px] italic text-muted">Waiting for the service to respond…</p>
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
  const [useWebSearch, setUseWebSearch] = useState(false);
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<UserFacingError | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const endRef = useRef<HTMLLIElement>(null);
  const isAtBottomRef = useRef(true);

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

  const saveName = () => {
    if (nameInputRef.current) {
      const next = nameInputRef.current.value.trim();
      if (next) setChatName(next);
      setEditingName(false);
    }
  };

  const send = async (content: string) => {
    const trimmed = content.trim();
    if (!trimmed || blocked || sending || trimmed.length > MESSAGE_MAX_LENGTH) return;
    setSending(true);
    setSendError(null);
    const local: ChatMessage = {
      id: `local-${Date.now()}`,
      role: "user",
      content: trimmed,
      language: language === "hi" ? "hi" : "en",
      createdAt: new Date().toISOString(),
      status: "pending",
    };
    thread.setData((previous) => ({ caseId: detail.id, messages: [...(previous?.messages ?? []), local] }));
    try {
      const replies = await chatApi.send(detail.id, { content: trimmed, language, useWebSearch });
      const assistantReplies = replies.filter((message) => message.role !== "user");
      thread.setData((previous) => ({
        caseId: detail.id,
        messages: [...(previous?.messages ?? []).filter((message) => message.id !== local.id), { ...local, status: undefined }, ...assistantReplies],
      }));
      setDraft("");
    } catch (error) {
      setSendError(describeError(error, "your question"));
      thread.setData((previous) => ({
        caseId: detail.id,
        messages: (previous?.messages ?? []).map((message) => (message.id === local.id ? { ...message, status: "failed" as const } : message)),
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
      {messages.map((message, index) => {
        if (message.role === "user") {
          return (
            <UserMessage key={message.id} message={message} canRetry={message.status === "failed" && !sending} onRetry={() => retry(message)} />
          );
        }
        const previousUser = [...messages.slice(0, index)].reverse().find((message) => message.role === "user");
        return (
          <AssistantMessage key={message.id} message={message} caseId={detail.id} canRegenerate={Boolean(previousUser) && !sending} onRegenerate={() => previousUser && void send(previousUser.content)} />
        );
      })}
      {sending && <PendingAnswer />}
      <li aria-hidden ref={endRef} />
    </ul>
  );

  const nameEditor = editingName ? (
    <div className="mt-1 flex items-center gap-2">
      <input
        ref={nameInputRef}
        defaultValue={chatName}
        maxLength={80}
        className="flex-1 rounded border border-kd-line bg-white px-3 py-2 text-[13px] text-ink outline-none focus-visible:border-kd-coffee-brown focus-visible:ring-1 focus-visible:ring-kd-coffee-brown"
        onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); saveName(); } }}
        onBlur={saveName}
        autoFocus
      />
      <button type="button" onClick={saveName} className={COFFEE_BTN}>Save</button>
      <button type="button" onClick={() => setEditingName(false)} className="text-[11px] text-muted underline underline-offset-4 hover:text-ink">Cancel</button>
    </div>
  ) : null;

  return (
    <div className="grid gap-10 lg:grid-cols-12 lg:gap-12">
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
                description="Ask what the court relied on, what a clause means, or where a fact appears, in English or Hindi. Every answer cites its sources."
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
          {sendError && <ErrorState error={sendError} compact className="mb-3" />}
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void send(draft);
            }}
            className="border border-kd-line bg-paper"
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
              placeholder={blocked ? "The case service is not connected." : language === "hi" ? "???? ????? ?? ??????????, ??????? ?? ?????????? ?? ???? ??? ?????…" : "Ask about this case's documents, evidence or provisions…"}
              className={cn(
                "w-full resize-none bg-transparent px-4 py-3 text-[15px] leading-relaxed text-ink outline-none placeholder:font-serif placeholder:italic placeholder:text-muted/70 disabled:cursor-not-allowed min-h-[96px] max-h-[180px] overflow-y-auto",
                language === "hi" && "placeholder:font-devanagari placeholder:not-italic",
              )}
            />
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-kd-line-soft px-4 py-2.5">
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => setUseWebSearch((prev) => !prev)}
                  aria-pressed={useWebSearch}
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-[11.5px] font-medium transition-colors",
                    useWebSearch
                      ? "border-navy bg-navy text-ivory shadow-xs"
                      : "border-line bg-ivory text-muted hover:border-brass hover:text-ink"
                  )}
                  title="Search live statutory precedents, High Court, and Supreme Court judgments on the web"
                >
                  <Globe className="h-3.5 w-3.5" aria-hidden />
                  <span>Web & Precedents</span>
                  {useWebSearch && <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />}
                </button>
                <p className="text-[11.5px] text-muted hidden sm:block">
                  {useWebSearch
                    ? "Searching Indian Kanoon, India Code & Web"
                    : `${draft.length} / ${MESSAGE_MAX_LENGTH} · Scoped to matter record`}
                </p>
              </div>

              <Button
                type="submit"
                size="sm"
                loading={sending}
                disabled={blocked || !draft.trim() || overLimit || sending}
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

