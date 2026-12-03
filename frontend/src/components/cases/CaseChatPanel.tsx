import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
    BookOpen,
    Bot,
    FileText,
    Loader2,
    Send,
    ShieldCheck,
    Sparkles,
    Square,
    User as UserIcon,
} from 'lucide-react';
import {
    LegalDocumentReaderDrawer,
    ReadableLegalAuthority,
} from '../research/LegalDocumentReaderDrawer';
import { apiUrl } from '@/utils/apiUrl';

export interface AgentStepPayload {
    step: 'planning' | 'retrieving_case_documents' | 'generating_realtime_answer' | string;
    language: 'en' | 'hi' | 'mixed' | string;
    tools?: string[];
}

export interface ChatCitation {
    id?: string;
    sourceRef?: string;
    source_ref?: string;
    documentId?: string;
    filename?: string;
    label?: string;
    pageNumber?: number;
    quote?: string;
    kind?: 'evidence' | 'ecourts' | 'web' | 'graph' | string;
    caseName?: string;
    case_name?: string;
    court?: string;
    judgment_date?: string;
    sourceUrl?: string;
    source_url?: string;
    verified?: boolean;
}

export interface ChatMessage {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    language?: 'en' | 'hi' | 'mixed' | string;
    citations?: ChatCitation[];
    recommendedArticles?: ReadableLegalAuthority[];
    suggestedQueries?: string[];
    latencyMs?: number;
    isStreaming?: boolean;
}

interface CaseChatPanelProps {
    caseId: string;
    caseTitle?: string;
    authToken?: string;
    initialHistory?: ChatMessage[];
    onDocumentSaved?: (documentId: string, filename: string) => void;
}

const STEP_LABELS: Record<string, { en: string; hi: string }> = {
    planning: {
        en: 'Planning agent tools & bilingual legal terms...',
        hi: 'एजेंट टूल और द्विभाषी कानूनी शब्दावली की योजना बना रहा है...',
    },
    retrieving_case_documents: {
        en: 'Retrieving Hindi/English case records & eCourts data...',
        hi: 'हिंदी/अंग्रेज़ी केस दस्तावेज़ और eCourts रिकॉर्ड खोजे जा रहे हैं...',
    },
    generating_realtime_answer: {
        en: 'Drafting real-time grounded legal analysis...',
        hi: 'वास्तविक समय में प्रमाणित कानूनी विश्लेषण तैयार हो रहा है...',
    },
};

const TOOL_LABELS: Record<string, string> = {
    case_documents: 'Case Docs',
    ecourts_api: 'eCourts India',
    web_search: 'Official Legal Web',
};

export const CaseChatPanel: React.FC<CaseChatPanelProps> = ({
    caseId,
    caseTitle,
    authToken,
    initialHistory = [],
    onDocumentSaved,
}) => {
    const [messages, setMessages] = useState<ChatMessage[]>(initialHistory);
    const [input, setInput] = useState('');
    const [mode, setMode] = useState<'all' | 'rag' | 'web'>('all');
    const [languagePref, setLanguagePref] = useState<'auto' | 'en' | 'hi'>('auto');

    const [isStreaming, setIsStreaming] = useState(false);
    const [currentStep, setCurrentStep] = useState<AgentStepPayload | null>(null);
    const [activeAuthority, setActiveAuthority] = useState<ReadableLegalAuthority | null>(null);

    const abortRef = useRef<AbortController | null>(null);
    const bottomRef = useRef<HTMLDivElement | null>(null);

    useEffect(() => {
        bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }, [messages, currentStep]);

    const stopGeneration = useCallback(() => {
        abortRef.current?.abort();
        abortRef.current = null;
        setIsStreaming(false);
        setCurrentStep(null);
        setMessages((prev) =>
            prev.map((m) => (m.isStreaming ? { ...m, isStreaming: false } : m))
        );
    }, []);

    const citationToAuthority = (cit: ChatCitation): ReadableLegalAuthority => {
        const title =
            cit.label ||
            cit.filename ||
            cit.caseName ||
            cit.case_name ||
            'Case Evidence Record';
        return {
            title,
            court: cit.court || null,
            judgment_date: cit.judgment_date || null,
            excerpt: cit.quote || '',
            full_text: cit.quote || '',
            source:
                cit.kind === 'ecourts'
                    ? 'eCourts India Record'
                    : cit.kind === 'web'
                        ? 'Official Portal Record'
                        : `Case Document${cit.pageNumber ? ` (Page ${cit.pageNumber})` : ''}`,
            official_reference_url: cit.sourceUrl || cit.source_url || null,
        };
    };

    const handleInlineRefClick = useCallback(
        (refTag: string, msg: ChatMessage) => {
            const cleanRef = refTag.replace(/[\[\]]/g, '').trim().toUpperCase();

            if (cleanRef === 'STATUTE' && msg.recommendedArticles?.length) {
                setActiveAuthority(msg.recommendedArticles[0]);
                return;
            }

            const matched = (msg.citations || []).find((c) => {
                const ref = (c.sourceRef || c.source_ref || c.id || '').toUpperCase();
                return ref === cleanRef;
            });

            if (matched) {
                setActiveAuthority(citationToAuthority(matched));
            }
        },
        []
    );

    const handleSendMessage = async (e?: React.FormEvent) => {
        e?.preventDefault();
        const trimmed = input.trim();
        if (!trimmed || isStreaming) return;

        abortRef.current?.abort();
        const controller = new AbortController();
        abortRef.current = controller;

        const detectedHindi = /[\u0900-\u097F]/.test(trimmed);
        const activeLang =
            languagePref === 'auto' ? (detectedHindi ? 'hi' : 'en') : languagePref;

        const userMsg: ChatMessage = {
            id: `user-${Date.now()}`,
            role: 'user',
            content: trimmed,
            language: activeLang,
        };

        const assistantId = `assistant-${Date.now() + 1}`;
        const placeholderAssistant: ChatMessage = {
            id: assistantId,
            role: 'assistant',
            content: '',
            language: activeLang,
            citations: [],
            recommendedArticles: [],
            isStreaming: true,
        };

        const historyPayload = messages.slice(-6).map((m) => ({
            role: m.role,
            content: m.content,
        }));

        setMessages((prev) => [...prev, userMsg, placeholderAssistant]);
        setInput('');
        setIsStreaming(true);
        setCurrentStep({ step: 'planning', language: activeLang });

        try {
            const response = await fetch(apiUrl(`/api/v1/cases/${caseId}/chat/stream`), {
                method: 'POST',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json',
                    Accept: 'text/event-stream',
                    ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
                },
                body: JSON.stringify({
                    query: trimmed,
                    mode,
                    language: languagePref === 'auto' ? null : languagePref,
                    top_k: 5,
                    history: historyPayload,
                }),
                signal: controller.signal,
            });

            if (!response.ok || !response.body) {
                const errData = await response.json().catch(() => ({}));
                throw new Error(errData.detail || `Chat request failed (${response.status})`);
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder('utf-8');
            let buffer = '';
            let completed = false;

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const blocks = buffer.split('\n\n');
                buffer = blocks.pop() || '';

                for (const block of blocks) {
                    const lines = block.split('\n');
                    let eventName = 'message';
                    const dataParts: string[] = [];

                    for (const line of lines) {
                        if (line.startsWith('event:')) {
                            eventName = line.slice(6).trim();
                        } else if (line.startsWith('data:')) {
                            dataParts.push(line.slice(5).trim());
                        }
                    }

                    if (!dataParts.length) continue;
                    const payload = JSON.parse(dataParts.join('\n'));

                    if (eventName === 'agent_step') {
                        setCurrentStep(payload);
                        if (payload.language) {
                            setMessages((prev) =>
                                prev.map((m) =>
                                    m.id === assistantId ? { ...m, language: payload.language } : m
                                )
                            );
                        }
                    } else if (eventName === 'citations') {
                        setMessages((prev) =>
                            prev.map((m) =>
                                m.id === assistantId
                                    ? { ...m, citations: Array.isArray(payload) ? payload : [] }
                                    : m
                            )
                        );
                    } else if (eventName === 'recommendations') {
                        setMessages((prev) =>
                            prev.map((m) =>
                                m.id === assistantId
                                    ? {
                                        ...m,
                                        recommendedArticles: Array.isArray(payload) ? payload : [],
                                    }
                                    : m
                            )
                        );
                    } else if (eventName === 'token') {
                        const delta = String(payload.delta || '');
                        setMessages((prev) =>
                            prev.map((m) =>
                                m.id === assistantId ? { ...m, content: m.content + delta } : m
                            )
                        );
                    } else if (eventName === 'done') {
                        completed = true;
                        setMessages((prev) =>
                            prev.map((m) =>
                                m.id === assistantId
                                    ? {
                                        ...m,
                                        isStreaming: false,
                                        latencyMs: payload.metrics?.total_latency_ms ?? payload.metadata?.total_latency_ms,
                                        suggestedQueries: Array.isArray(payload.suggested_queries)
                                            ? payload.suggested_queries
                                            : Array.isArray(payload.metadata?.suggested_queries)
                                                ? payload.metadata.suggested_queries
                                                : m.suggestedQueries,
                                        recommendedArticles:
                                            Array.isArray(payload.recommended_articles) &&
                                                payload.recommended_articles.length > 0
                                                ? payload.recommended_articles
                                                : m.recommendedArticles,
                                    }
                                    : m
                            )
                        );
                        setCurrentStep(null);
                        setIsStreaming(false);
                    } else if (eventName === 'error') {
                        throw new Error(payload.detail || payload.message || 'Streaming error occurred.');
                    }
                }
            }
            if (!completed) throw new Error('The chat stream ended before the response was complete.');
        } catch (err: any) {
            if (err?.name !== 'AbortError') {
                setMessages((prev) =>
                    prev.map((m) =>
                        m.id === assistantId
                            ? {
                                ...m,
                                isStreaming: false,
                                content: m.content
                                    ? `${m.content}\n\nResponse interrupted before completion. Please retry.`
                                    : `Unable to generate grounded response: ${err?.message || 'Service unavailable'}`,
                            }
                            : m
                    )
                );
            }
        } finally {
            setIsStreaming(false);
            setCurrentStep(null);
        }
    };

    const renderStructuredContent = (msg: ChatMessage) => {
        const lines = msg.content.split('\n');

        const renderInline = (text: string) => {
            const tokens = text.split(/(\[(?:S\d+|EC-\d+|W\d+|STATUTE)\]|\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|\[[^\]]+\]\(https?:\/\/[^)]+\))/g);
            return tokens.map((tok, i) => {
                if (/^\[(?:S\d+|EC-\d+|W\d+|STATUTE)\]$/.test(tok)) {
                    return (
                        <button
                            key={i}
                            type="button"
                            onClick={() => handleInlineRefClick(tok, msg)}
                            title="Inspect source in In-App Reader"
                            className="mx-0.5 inline-flex items-center rounded bg-paper-strong px-1.5 py-0.5 font-mono text-[11px] font-semibold text-navy ring-1 ring-inset ring-line transition hover:bg-paper-strong"
                        >
                            {tok}
                        </button>
                    );
                }
                if (tok.startsWith('**') && tok.endsWith('**')) {
                    return (
                        <strong key={i} className="font-semibold text-ink">
                            {tok.slice(2, -2)}
                        </strong>
                    );
                }
                if (tok.startsWith('`') && tok.endsWith('`')) {
                    return <code key={i} className="rounded bg-paper-strong px-1.5 py-0.5 font-mono text-[0.9em] text-ink">{tok.slice(1, -1)}</code>;
                }
                if (tok.startsWith('*') && tok.endsWith('*')) {
                    return <em key={i}>{tok.slice(1, -1)}</em>;
                }
                const link = tok.match(/^\[([^\]]+)\]\((https?:\/\/[^)]+)\)$/);
                if (link) {
                    return <a key={i} href={link[2]} target="_blank" rel="noreferrer" className="text-navy underline underline-offset-2">{link[1]}</a>;
                }
                return <React.Fragment key={i}>{tok}</React.Fragment>;
            });
        };

        const blocks: React.ReactNode[] = [];
        let codeLines: string[] | null = null;
        lines.forEach((line, idx) => {
            if (line.trim().startsWith('```')) {
                if (codeLines) {
                    blocks.push(<pre key={`code-${idx}`} className="my-3 overflow-x-auto rounded-lg bg-ink px-4 py-3 font-mono text-xs leading-6 text-paper"><code>{codeLines.join('\n')}</code></pre>);
                    codeLines = null;
                } else codeLines = [];
                return;
            }
            if (codeLines) { codeLines.push(line); return; }
            const trimmed = line.trim();
            if (!trimmed) { blocks.push(<div key={idx} className="h-2" />); return; }

            if (trimmed.startsWith('### ')) {
                blocks.push(
                    <h4
                        key={idx}
                        className="mt-4 mb-1.5 border-b border-line pb-1 text-sm font-bold text-ink first:mt-0"
                    >
                        {trimmed.slice(4)}
                    </h4>
                );
                return;
            }

            if (trimmed.startsWith('> ')) {
                blocks.push(
                    <blockquote
                        key={idx}
                        className="my-2.5 border-l-4 border-navy bg-paper-strong/50 py-1.5 pl-3.5 pr-2.5 text-xs italic text-ink"
                    >
                        {renderInline(trimmed.slice(2))}
                    </blockquote>
                );
                return;
            }

            if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
                blocks.push(
                    <div key={idx} className="my-1 flex items-start gap-2 text-sm text-ink">
                        <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-navy" />
                        <div className="flex-1">{renderInline(trimmed.slice(2))}</div>
                    </div>
                );
                return;
            }

            blocks.push(
                <p key={idx} className="my-1.5 text-sm text-ink">
                    {renderInline(trimmed)}
                </p>
            );
        });
        const trailingCode = codeLines as string[] | null;
        if (trailingCode) blocks.push(<pre key="code-open" className="my-3 overflow-x-auto rounded-lg bg-ink px-4 py-3 font-mono text-xs leading-6 text-paper"><code>{trailingCode.join('\n')}</code></pre>);
        return blocks;
    };

    const stepBannerText = useMemo(() => {
        if (!currentStep) return '';
        const langKey = currentStep.language === 'hi' ? 'hi' : 'en';
        const label = STEP_LABELS[currentStep.step];
        return label ? label[langKey] : `Agent step: ${currentStep.step}`;
    }, [currentStep]);

    return (
        <div className="flex h-full flex-col rounded-xl border border-line bg-paper shadow-xs">
            {/* Top Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-paper-strong px-5 py-3">
                <div className="flex items-center gap-2">
                    <Bot className="h-4 w-4 text-navy" />
                    <span className="text-sm font-bold text-ink">
                        {caseTitle ? `${caseTitle} — Legal AI Counsel` : 'Case Legal AI Counsel'}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-inset ring-emerald-200">
                        <ShieldCheck className="h-3 w-3" />
                        Evidence Grounded
                    </span>
                </div>

                <div className="flex items-center gap-2">
                    <select
                        value={mode}
                        onChange={(e) => setMode(e.target.value as 'all' | 'rag' | 'web')}
                        aria-label="Retrieval scope"
                        className="rounded-lg border border-line bg-paper px-2.5 py-1 text-xs font-medium text-muted focus:border-navy focus:outline-none"
                    >
                        <option value="all">Case Docs + eCourts + Official Web</option>
                        <option value="rag">Uploaded Case Docs Only</option>
                        <option value="web">eCourts & Official Statutes Only</option>
                    </select>

                    <select
                        value={languagePref}
                        onChange={(e) => setLanguagePref(e.target.value as 'auto' | 'en' | 'hi')}
                        aria-label="Language"
                        className="rounded-lg border border-line bg-paper px-2.5 py-1 text-xs font-medium text-muted focus:border-navy focus:outline-none"
                    >
                        <option value="auto">Auto (EN / हिंदी)</option>
                        <option value="en">English</option>
                        <option value="hi">हिंदी</option>
                    </select>
                </div>
            </div>

            {/* Messages Feed */}
            <div className="flex-1 space-y-5 overflow-y-auto p-5">
                {messages.length === 0 && (
                    <div className="flex h-full flex-col items-center justify-center text-center text-muted">
                        <Sparkles className="mb-2 h-7 w-7 text-navy" />
                        <p className="text-sm font-semibold text-ink">
                            Ask about uploaded pleadings, FIRs, agreements, CNR status, or IPC/BNS provisions
                        </p>
                        <p className="mt-1 max-w-md text-xs text-muted">
                            Supports English and हिंदी (Devanagari). All citations and statutes open directly in the In-App Reader.
                        </p>
                    </div>
                )}

                {messages.map((msg) => {
                    const isHindiMsg =
                        msg.language === 'hi' || /[\u0900-\u097F]/.test(msg.content);

                    if (msg.role === 'user') {
                        return (
                            <div key={msg.id} className="flex justify-end gap-2.5">
                                <div
                                    lang={isHindiMsg ? 'hi' : 'en'}
                                    className="max-w-2xl rounded-2xl rounded-tr-xs bg-navy px-4 py-2.5 text-sm text-white shadow-xs"
                                >
                                    {msg.content}
                                </div>
                                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-paper-strong text-muted">
                                    <UserIcon className="h-4 w-4" />
                                </div>
                            </div>
                        );
                    }

                    return (
                        <div key={msg.id} className="flex items-start gap-3">
                            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-paper-strong text-navy">
                                <Bot className="h-4 w-4" />
                            </div>

                            <div className="min-w-0 flex-1 space-y-3">
                                <div
                                    lang={isHindiMsg ? 'hi' : 'en'}
                                    className={`rounded-2xl rounded-tl-xs border border-line bg-paper-strong/70 px-5 py-4 ${isHindiMsg ? 'leading-relaxed' : 'leading-normal'
                                        }`}
                                >
                                    {msg.content ? (
                                        renderStructuredContent(msg)
                                    ) : (
                                        <span className="text-xs italic text-muted">
                                            Gathering verified evidence...
                                        </span>
                                    )}

                                    {msg.latencyMs && !msg.isStreaming && (
                                        <div className="mt-3 border-t border-line/70 pt-2 text-right font-mono text-[10px] text-muted">
                                            Generated in {(msg.latencyMs / 1000).toFixed(2)}s
                                        </div>
                                    )}
                                </div>

                                {/* Cited Evidence & eCourts Badges */}
                                {msg.citations && msg.citations.length > 0 && (
                                    <div className="flex flex-wrap items-center gap-1.5">
                                        {msg.citations.map((cit, idx) => {
                                            const ref = cit.sourceRef || cit.source_ref || cit.id || `S${idx + 1}`;
                                            const label = cit.label || cit.filename || 'Source';
                                            return (
                                                <button
                                                    key={`${ref}-${idx}`}
                                                    type="button"
                                                    onClick={() => setActiveAuthority(citationToAuthority(cit))}
                                                    className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-paper px-2.5 py-1 text-xs text-muted shadow-2xs transition hover:border-navy hover:bg-paper-strong/50"
                                                >
                                                    <FileText className="h-3 w-3 text-navy" />
                                                    <span className="font-mono text-[11px] font-bold text-navy">
                                                        [{ref}]
                                                    </span>
                                                    <span className="max-w-[200px] truncate">{label}</span>
                                                </button>
                                            );
                                        })}
                                    </div>
                                )}

                                {/* Recommended Bare Acts & Provisions Cards (Opens In-App Reader) */}
                                {msg.recommendedArticles && msg.recommendedArticles.length > 0 && (
                                    <div className="rounded-xl border border-line bg-paper-strong/40 p-3.5">
                                        <div className="mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-ink">
                                            <BookOpen className="h-3.5 w-3.5 text-navy" />
                                            <span>
                                                {isHindiMsg
                                                    ? 'पढ़ने योग्य संबंधित धाराएँ व प्रावधान (इन-ऐप रीडर)'
                                                    : 'Recommended Provisions & Statutes to Read'}
                                            </span>
                                        </div>

                                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                                            {msg.recommendedArticles.map((art, i) => (
                                                <button
                                                    key={i}
                                                    type="button"
                                                    onClick={() => setActiveAuthority(art)}
                                                    className="flex flex-col justify-between rounded-lg border border-line bg-paper p-2.5 text-left transition hover:border-navy hover:shadow-xs"
                                                >
                                                    <div>
                                                        <div className="flex items-start justify-between gap-2">
                                                            <span className="text-xs font-bold text-ink">
                                                                {art.title}
                                                            </span>
                                                            <span className="shrink-0 rounded bg-paper-strong px-1.5 py-0.5 text-[10px] font-semibold text-navy">
                                                                Read
                                                            </span>
                                                        </div>
                                                        {art.excerpt && (
                                                            <p className="mt-1 line-clamp-2 text-[11px] text-muted">
                                                                {art.excerpt}
                                                            </p>
                                                        )}
                                                    </div>
                                                    {art.official_reference_url && (
                                                        <span className="mt-1.5 truncate font-mono text-[10px] text-emerald-700">
                                                            Ref: {art.official_reference_url}
                                                        </span>
                                                    )}
                                                </button>
                                            ))}
                                        </div>
                                    </div>
                                )}
                                {/* Suggested Document-Linked Follow-up Queries */}
                                {!msg.isStreaming && msg.suggestedQueries && msg.suggestedQueries.length > 0 && (
                                    <div className="flex flex-wrap items-center gap-1.5 pt-1">
                                        {msg.suggestedQueries.map((sug, idx) => (
                                            <button
                                                key={idx}
                                                type="button"
                                                onClick={() => setInput(sug)}
                                                className="rounded-full border border-amber-300 bg-amber-50/80 px-2.5 py-1 text-left text-[11px] font-medium text-amber-950 transition hover:border-amber-400 hover:bg-amber-100"
                                            >
                                                {sug}
                                            </button>
                                        ))}
                                    </div>
                                )}
                            </div>
                        </div>
                    );
                })}

                {/* Live Agent Step Indicator */}
                {isStreaming && currentStep && (
                    <div className="ml-11 flex flex-wrap items-center gap-2 rounded-lg border border-line bg-paper-strong px-3.5 py-2 text-xs text-ink">
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-navy" />
                        <span lang={currentStep.language === 'hi' ? 'hi' : 'en'} className="font-medium">
                            {stepBannerText}
                        </span>
                        {currentStep.tools && currentStep.tools.length > 0 && (
                            <div className="ml-auto flex flex-wrap items-center gap-1">
                                {currentStep.tools.map((tool) => (
                                    <span
                                        key={tool}
                                        className="rounded bg-paper px-2 py-0.5 text-[10px] font-semibold text-navy ring-1 ring-inset ring-line"
                                    >
                                        {TOOL_LABELS[tool] || tool}
                                    </span>
                                ))}
                            </div>
                        )}
                    </div>
                )}

                <div ref={bottomRef} />
            </div>

            {/* Input Composer */}
            <form
                onSubmit={handleSendMessage}
                className="border-t border-line bg-paper p-3.5"
            >
                <div className="flex items-center gap-2">
                    <input
                        type="text"
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        placeholder="Ask in English or हिंदी (e.g., एफआईआर किस थाने में दर्ज है? / Check CNR status)..."
                        className="flex-1 rounded-xl border border-line px-4 py-2.5 text-sm text-ink placeholder:text-muted focus:border-navy focus:outline-none focus:ring-2 focus:ring-navy/20"
                    />

                    {isStreaming ? (
                        <button
                            type="button"
                            onClick={stopGeneration}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-rose-700"
                        >
                            <Square className="h-3.5 w-3.5 fill-current" />
                            Stop
                        </button>
                    ) : (
                        <button
                            type="submit"
                            disabled={!input.trim()}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-navy px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-navy/90 disabled:cursor-not-allowed disabled:opacity-50"
                        >
                            <Send className="h-3.5 w-3.5" />
                            Send
                        </button>
                    )}
                </div>
            </form>

            {/* Shared In-App Document Reader Drawer */}
            <LegalDocumentReaderDrawer
                caseId={caseId}
                authority={activeAuthority}
                onClose={() => setActiveAuthority(null)}
                onSavedToCase={(doc) => onDocumentSaved?.(doc.id, doc.filename ?? doc.name)}
            />
        </div>
    );
};
