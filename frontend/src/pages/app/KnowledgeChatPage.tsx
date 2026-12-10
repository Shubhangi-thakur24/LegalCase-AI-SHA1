import { FormEvent, useEffect, useRef, useState } from "react";
import { ArrowUp, BookOpen, BrainCircuit, Plus, Square, UserRound } from "lucide-react";
import { request } from "@/api/client";
import { SafeMarkdown } from "@/components/chat/safeMarkdown";
import { WorkingIndicator } from "@/components/ui/States";
import type { Citation } from "@/api/types";

type Scope = "public_library" | "platform_knowledge" | "my_documents";
type Source = { id: string; title: string; documentType: string; court?: string | null; section?: string | null; url?: string | null; excerpt: string };
type Message = { role: "user" | "assistant"; content: string; citations?: Source[] };
type Conversation = { id: string; title: string; scope: Scope; updatedAt: string };

const scopeNames: Record<Scope, string> = {
  public_library: "Public Legal Library",
  platform_knowledge: "Platform Knowledge Base",
  my_documents: "My uploaded documents",
};

export default function KnowledgeChatPage() {
  const [scope, setScope] = useState<Scope>("public_library");
  const [conversationId, setConversationId] = useState<string>();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sourceView, setSourceView] = useState<{ title: string; text: string } | null>(null);
  const [showLatest, setShowLatest] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const feed = useRef<HTMLDivElement | null>(null);

  const loadHistory = async () => {
    try { setConversations(await request<Conversation[]>("/knowledge-chat/conversations")); }
    catch { /* The chat remains available when history cannot load. */ }
  };
  useEffect(() => { void loadHistory(); }, []);
  const updateFeedPosition = () => {
    const element = feed.current;
    if (element) {
      setShowLatest(element.scrollHeight - element.scrollTop - element.clientHeight > 96);
    }
  };
  useEffect(() => {
    const element = feed.current;
    if (element) setShowLatest(element.scrollHeight - element.scrollTop - element.clientHeight > 96);
  }, [messages]);

  const newConversation = () => { abort.current?.abort(); setConversationId(undefined); setMessages([]); setInput(""); setError(""); };
  const openConversation = async (id: string) => {
    setError("");
    try {
      const data = await request<{ id: string; scope: Scope; messages: Message[] }>(`/knowledge-chat/conversations/${id}`);
      setConversationId(data.id); setScope(data.scope); setMessages(data.messages);
    } catch { setError("Could not load that conversation."); }
  };
  const stop = () => abort.current?.abort();
  const openSource = async (source: Source) => {
    if (!source.url?.startsWith("/library/uploads/")) return;
    try {
      const data = await request<{ title: string; fullText: string }>(source.url);
      setSourceView({ title: data.title, text: data.fullText });
    } catch { setError("This uploaded source is no longer available to your account."); }
  };

  const send = async (event?: FormEvent, suggested?: string) => {
    event?.preventDefault();
    const query = (suggested ?? input).trim();
    if (!query || busy) return;
    const controller = new AbortController(); abort.current = controller;
    setBusy(true); setError(""); setInput(""); setMessages((items) => [...items, { role: "user", content: query }]);
    try {
      const result = await request<{ conversationId: string; answer: string; citations: Source[] }>("/knowledge-chat/ask", {
        method: "POST", body: { query, scope, conversation_id: conversationId }, signal: controller.signal,
      });
      setConversationId(result.conversationId);
      setMessages((items) => [...items, { role: "assistant", content: result.answer, citations: result.citations }]);
      void loadHistory();
    } catch (err) {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "The answer could not be generated.");
    } finally { setBusy(false); abort.current = null; }
  };

  return <main className="mx-auto flex min-h-[calc(100dvh-4rem)] max-w-7xl gap-6 px-4 py-6 pb-[calc(1.5rem+env(safe-area-inset-bottom))] text-ink sm:px-6">
    <aside className="hidden w-64 shrink-0 flex-col border-r border-line pr-5 md:flex">
      <button onClick={newConversation} className="mb-5 inline-flex items-center justify-center gap-2 rounded-lg border border-line bg-paper px-3 py-2 text-sm font-medium hover:bg-paper-strong"><Plus size={16}/> New conversation</button>
      <p className="mb-2 text-[11px] font-semibold uppercase tracking-[.16em] text-muted">Recent conversations</p>
      <div className="space-y-1 overflow-y-auto">{conversations.map((item) => <button key={item.id} onClick={() => void openConversation(item.id)} className={`w-full truncate rounded-md px-3 py-2 text-left text-sm hover:bg-paper-strong ${conversationId === item.id ? "bg-paper-strong text-ink" : "text-muted"}`}>{item.title}</button>)}</div>
    </aside>
    <details className="absolute right-4 top-[5.5rem] z-20 md:hidden"><summary className="cursor-pointer list-none rounded-lg border border-line bg-paper px-3 py-2 text-sm">History</summary><div className="mt-2 max-h-72 w-64 overflow-y-auto rounded-lg border border-line bg-paper p-2 shadow-lg">{conversations.length ? conversations.map((item) => <button key={item.id} onClick={() => void openConversation(item.id)} className="block w-full truncate rounded px-3 py-2 text-left text-sm hover:bg-paper-strong">{item.title}</button>) : <p className="px-3 py-2 text-sm text-muted">No saved conversations yet.</p>}</div></details>
    <section className="flex min-w-0 flex-1 flex-col">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div className="flex items-center gap-3"><div className="rounded-lg border border-line bg-paper p-2 text-navy"><BrainCircuit size={19}/></div><div><p className="text-xs uppercase tracking-[.16em] text-muted">Independent legal research</p><h1 className="font-serif text-2xl font-semibold">Knowledge Assistant</h1></div></div>
        <div className="flex items-center gap-2"><label className="sr-only" htmlFor="knowledge-scope">Search scope</label><select id="knowledge-scope" value={scope} disabled={!!conversationId || busy} onChange={(e) => setScope(e.target.value as Scope)} className="max-w-[205px] rounded-lg border border-line bg-paper px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-navy/30">{Object.entries(scopeNames).map(([key, name]) => <option key={key} value={key}>{name}</option>)}</select><button onClick={newConversation} className="rounded-lg border border-line bg-paper p-2 hover:bg-paper-strong" aria-label="New conversation"><Plus size={17}/></button></div>
      </header>
      <div ref={feed} onScroll={updateFeedPosition} className="flex-1 space-y-6 overflow-y-auto py-6">
        {!messages.length && <div className="mx-auto max-w-2xl py-12 text-center"><BookOpen className="mx-auto mb-4 text-muted" size={28}/><h2 className="font-serif text-3xl">Ask across legal knowledge</h2><p className="mt-3 text-sm leading-6 text-muted">Search indexed materials without opening a case. Answers use only retrieved excerpts and show the source documents used.</p><div className="mt-7 flex flex-wrap justify-center gap-2">{["What principles govern natural justice?", "Find judgments on anticipatory bail", "Explain Article 21 using the library"].map((q) => <button key={q} disabled={busy} onClick={() => void send(undefined, q)} className="rounded-full border border-line bg-paper px-4 py-2 text-sm hover:bg-paper-strong">{q}</button>)}</div></div>}
        {messages.map((message, i) => <article key={`${i}-${message.role}`} className={`flex gap-3 ${message.role === "user" ? "justify-end" : ""}`}><div className={`max-w-3xl ${message.role === "user" ? "order-1 rounded-2xl rounded-tr-sm bg-navy px-4 py-3 text-sm text-white" : "flex-1"}`}>{message.role === "assistant" ? <><div className="mb-2 flex items-center gap-2 text-sm font-semibold"><BrainCircuit size={16} className="text-navy"/> Knowledge Assistant</div><SafeMarkdown markdown={message.content} citations={(message.citations || []).map((source): Citation => ({ id: source.id, label: source.id, documentName: source.title, url: source.url?.startsWith("http") ? source.url : null, excerpt: source.excerpt }))}/>{message.citations?.length ? <div className="mt-5"><p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">Retrieved sources</p><div className="grid gap-2 sm:grid-cols-2">{message.citations.map((source) => source.url?.startsWith("/library/uploads/") ? <button key={source.id} onClick={() => void openSource(source)} className="rounded-lg border border-line bg-paper p-3 text-left hover:bg-paper-strong"><SourceCard source={source}/></button> : <a key={source.id} href={source.url || undefined} target={source.url?.startsWith("http") ? "_blank" : undefined} rel="noreferrer" className="rounded-lg border border-line bg-paper p-3 hover:bg-paper-strong"><SourceCard source={source}/></a>)}</div></div> : null}</> : message.content}</div>{message.role === "user" && <div className="mt-1 text-muted"><UserRound size={18}/></div>}</article>)}
        {busy && <div className="flex flex-wrap items-center gap-3 text-sm text-muted"><WorkingIndicator label="Retrieving sources and preparing an answer" size="xs"/><button onClick={stop} className="inline-flex items-center gap-1 rounded border border-line px-2 py-1 text-xs"><Square size={11}/> Stop</button></div>}
        {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">{error}<button onClick={() => { const questions = messages.filter((m) => m.role === "user"); void send(undefined, questions[questions.length - 1]?.content); }} className="ml-3 underline">Retry</button></div>}
        {showLatest && <button type="button" onClick={() => { if (feed.current) feed.current.scrollTo({ top: feed.current.scrollHeight, behavior: "smooth" }); setShowLatest(false); }} className="sticky bottom-2 ml-auto flex items-center gap-1 rounded-full border border-line bg-paper px-3 py-1.5 text-xs font-semibold text-ink shadow-paper"><span aria-hidden>↓</span>Latest</button>}
      </div>
      <form onSubmit={send} className="sticky bottom-0 border border-line bg-paper p-3 pb-[calc(0.75rem+env(safe-area-inset-bottom))] shadow-sm"><label htmlFor="knowledge-question" className="sr-only">Ask about indexed legal knowledge</label><textarea id="knowledge-question" value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); } }} placeholder={`Ask anything in ${scopeNames[scope]}…`} rows={2} className="w-full resize-none bg-transparent px-2 py-1 text-sm outline-none placeholder:text-muted"/><div className="flex items-center justify-between border-t border-line pt-2"><span className="text-xs text-muted">Enter to send · Shift + Enter for a new line</span><button type="submit" disabled={!input.trim() || busy} aria-label="Send question" className="rounded-lg bg-navy p-2 text-white disabled:opacity-40"><ArrowUp size={17}/></button></div></form>
    </section>
    {sourceView && <div role="dialog" aria-modal="true" aria-label={sourceView.title} className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-3 sm:p-4" onClick={() => setSourceView(null)}><section className="lc-dialog max-h-[85dvh] w-full max-w-3xl overflow-y-auto overscroll-contain rounded-xl border border-line bg-paper p-4 sm:p-6" onClick={(e) => e.stopPropagation()}><div className="mb-4 flex items-start justify-between gap-4"><h2 className="min-w-0 break-words font-serif text-xl sm:text-2xl">{sourceView.title}</h2><button onClick={() => setSourceView(null)} className="min-h-11 shrink-0 rounded border border-line px-3 py-1 text-sm">Close</button></div><pre className="whitespace-pre-wrap break-words font-sans text-sm leading-7">{sourceView.text}</pre></section></div>}
  </main>;
}

function SourceCard({ source }: { source: Source }) {
  return <><span className="font-mono text-xs text-muted">[{source.id}]</span><span className="ml-2 text-sm font-medium">{source.title}</span><p className="mt-1 text-xs text-muted">{[source.documentType, source.court, source.section].filter(Boolean).join(" · ")}</p><p className="mt-2 line-clamp-3 text-xs leading-5 text-muted">{source.excerpt}</p></>;
}
