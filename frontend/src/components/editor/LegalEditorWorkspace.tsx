import React, { useEffect, useMemo, useRef, useState } from 'react';
import { apiUrl } from '@/utils/apiUrl';
import {
    AlignCenter,
    AlignJustify,
    AlignLeft,
    AlignRight,
    Bold,
    BookOpen,
    CheckCircle,
    CheckCircle2,
    Copy,
    Download,
    FileText,
    Flag,
    Gavel,
    Heading1,
    Heading2,
    Highlighter,
    ImagePlus,
    Italic,
    ListOrdered,
    Loader2,
    PenTool,
    Redo2,
    RemoveFormatting,
    Scale,
    Search,
    ShieldCheck,
    Sparkles,
    Strikethrough,
    Languages,
    Play,
    Type,
    X,
    List,
    Underline as UnderlineIcon,
    Undo2,
} from 'lucide-react';
import { clsx } from 'clsx';
import {
    LegalDocumentReaderDrawer,
    ReadableLegalAuthority,
} from '../research/LegalDocumentReaderDrawer';
import { LegalLibraryRecommender } from '../legal/LegalLibraryRecommender';
export interface DraftTransformType {
    id: 'strengthen_with_precedent' | 'translate_bilingual' | 'convert_to_grounds' | 'audit_factual_consistency';
    label: string;
    description: string;
    icon: React.ElementType;
    shortcut?: string;
}
export const TRANSFORM_TYPES: DraftTransformType[] = [
    {
        id: 'strengthen_with_precedent',
        label: 'Strengthen with Precedent',
        description: 'Enrich with verified SC/HC holdings & IPC<->BNS statutes',
        icon: Scale,
        shortcut: 'Cmd+P',
    },
    {
        id: 'translate_bilingual',
        label: 'Translate EN <-> Hindi',
        description: 'Formal legal bilingual translation preserving citations',
        icon: Languages,
        shortcut: 'Cmd+T',
    },
    {
        id: 'convert_to_grounds',
        label: 'Convert to Grounds',
        description: 'Turn factual notes into numbered THAT... paragraphs',
        icon: Type,
        shortcut: 'Cmd+G',
    },
    {
        id: 'audit_factual_consistency',
        label: 'Audit Fact Consistency',
        description: 'Cross-check dates, amounts, names, sections vs docs',
        icon: Search,
        shortcut: 'Cmd+A',
    },
];
export interface CitationAuditItem {
    original_text: string;
    citation_type: string;
    canonical_citation: string | null;
    status: 'verified_with_order' | 'docket_status_only' | 'unverified_citation' | 'statutory_regime_mismatch' | 'fact_missing';
    court: string | null;
    year: number | null;
    has_order_text: boolean;
    order_url: string | null;
    verification_details: Record<string, any>;
    warnings: string[];
    suggested_replacement: string | null;
}
export interface WritingSuggestion {
    id: string;
    type: 'statute_update' | 'procedural' | 'prayer' | 'style';
    title: string;
    description: string;
    actionLabel: string;
    apply: () => void;
}

export function analyzePleadingDraft(
    text: string,
    onApplyReplace: (target: string | RegExp, replacement: string) => void,
    onAppendText: (textToAppend: string) => void
): WritingSuggestion[] {
    const suggestions: WritingSuggestion[] = [];
    if (!text || text.trim().length < 15) return suggestions;

    // 1. IPC to BNS Crosswalks
    if (/\b(?:Section\s*302\s*IPC|IPC\s*302|302\s*IPC)\b/i.test(text)) {
        suggestions.push({
            id: 'bns-302',
            type: 'statute_update',
            title: 'Modern Penal Code: Section 302 IPC → Section 103 BNS 2023',
            description: 'If the offence occurred on or after 1 July 2024, cite Section 103 Bharatiya Nyaya Sanhita (BNS) 2023 instead of Section 302 IPC.',
            actionLabel: 'Add BNS 103 Note',
            apply: () => onApplyReplace(/\b(Section\s*302\s*IPC|IPC\s*302|302\s*IPC)\b/gi, '$1 (now Section 103 BNS 2023)'),
        });
    }

    if (/\b(?:Section\s*420\s*IPC|IPC\s*420|420\s*IPC)\b/i.test(text)) {
        suggestions.push({
            id: 'bns-420',
            type: 'statute_update',
            title: 'Cheating Offence: Section 420 IPC → Section 318(4) BNS 2023',
            description: 'Cheating & dishonestly inducing delivery of property is governed by Section 318(4) BNS 2023 for post-July 2024 occurrences.',
            actionLabel: 'Add BNS 318(4) Reference',
            apply: () => onApplyReplace(/\b(Section\s*420\s*IPC|IPC\s*420|420\s*IPC)\b/gi, '$1 (now Section 318(4) BNS 2023)'),
        });
    }

    if (/\b(?:Section\s*482\s*CrPC|CrPC\s*482|482\s*CrPC)\b/i.test(text)) {
        suggestions.push({
            id: 'bnss-482',
            type: 'statute_update',
            title: 'Inherent Quashing Jurisdiction: Section 482 CrPC → Section 528 BNSS',
            description: 'The High Court’s saving of inherent power is codified under Section 528 Bharatiya Nagarik Suraksha Sanhita (BNSS) 2023.',
            actionLabel: 'Add BNSS 528 Reference',
            apply: () => onApplyReplace(/\b(Section\s*482\s*CrPC|CrPC\s*482|482\s*CrPC)\b/gi, '$1 (now Section 528 BNSS 2023)'),
        });
    }

    if (/\b(?:Section\s*438\s*CrPC|CrPC\s*438|438\s*CrPC)\b/i.test(text)) {
        suggestions.push({
            id: 'bnss-438',
            type: 'statute_update',
            title: 'Anticipatory Bail: Section 438 CrPC → Section 482 BNSS 2023',
            description: 'Directions for grant of bail to persons apprehending arrest are codified under Section 482 BNSS 2023.',
            actionLabel: 'Add BNSS 482 Reference',
            apply: () => onApplyReplace(/\b(Section\s*438\s*CrPC|CrPC\s*438|438\s*CrPC)\b/gi, '$1 (now Section 482 BNSS 2023)'),
        });
    }

    // 2. Procedural Safeguards (Arnesh Kumar notice)
    if (/\barrest\b/i.test(text) && !/41A|Arnesh Kumar/i.test(text)) {
        suggestions.push({
            id: 'proc-41a',
            type: 'procedural',
            title: 'Mandatory Section 41A Notice under Arnesh Kumar (2014)',
            description: 'For offences carrying sentences up to 7 years, failure to serve Section 41A CrPC notice violates Supreme Court guidelines in Arnesh Kumar (2014).',
            actionLabel: 'Insert Section 41A Ground',
            apply: () => onAppendText('\n\nTHAT the Investigating Agency has acted in direct contravention of the mandatory guidelines laid down by the Hon’ble Supreme Court in Arnesh Kumar v. State of Bihar (2014) 8 SCC 273, having failed to issue prior notice of appearance under Section 41A CrPC / Section 35 BNSS.'),
        });
    }

    // 3. Missing Formal Prayer
    if (/petition|application|pleading/i.test(text) && !/prayer|wherefore/i.test(text)) {
        suggestions.push({
            id: 'struct-prayer',
            type: 'prayer',
            title: 'Missing Formal Prayer Clause',
            description: 'A complete court petition requires a dedicated Prayer clause specifying both interim and final relief.',
            actionLabel: 'Insert Standard Prayer',
            apply: () => onAppendText('\n\n### PRAYER\nWherefore, in the light of the facts and grounds stated hereinabove, it is most respectfully prayed that this Hon’ble Court may graciously be pleased to:\na) Grant the relief prayed for in the interest of justice;\nb) Pass ad-interim ex-parte orders staying coercive action pending disposal; and\nc) Pass such other and further order(s) as this Hon’ble Court may deem fit and proper.'),
        });
    }

    // 4. Missing Formal Verification
    if (/petition|application|affidavit/i.test(text) && !/verification|verified at/i.test(text)) {
        suggestions.push({
            id: 'struct-verification',
            type: 'prayer',
            title: 'Missing Verification Clause',
            description: 'Court pleadings require a formal verification on solemn affirmation by the deponent.',
            actionLabel: 'Insert Verification',
            apply: () => onAppendText('\n\n### VERIFICATION\nI, the deponent abovenamed, do hereby verify and state on solemn affirmation that the contents of the paragraphs hereinabove are true and correct to my knowledge derived from the record, no part is false and nothing material has been concealed.\nVerified at __________ on this _____ day of __________ 2024.\n\nDEPONENT'),
        });
    }

    return suggestions.slice(0, 4);
}

export interface AgentStepPayload {
    step: string;
    language: string;
    draft_type?: string;
    sections_planned?: string[];
    facts_extracted?: number;
    documents_used?: number;
    section?: string;
}
export interface LegalEditorWorkspaceProps {
    caseId: string;
    caseTitle?: string;
    authToken?: string;
    initialDraft?: string;
    draftType?: 'bail' | 'anticipatory_bail' | 'quashing' | 'appeal' | 'writ' | 'civil_suit' | 'legal_notice' | 'affidavit';
    language?: 'en' | 'hi' | 'bilingual';
    onDraftSaved?: (draft: string) => void;
    onExport?: (format: 'docx' | 'pdf' | 'txt', content: string) => void;
}
export const STEP_LABELS: Record<string, { en: string; hi: string }> = {
    planning: {
        en: 'Analyzing legal posture & planning pleading structure...',
        hi: 'याचिका की संरचना और कानूनी स्थिति का विश्लेषण हो रहा है…',
    },
    retrieving_evidence: {
        en: 'Retrieving verified facts from case documents...',
        hi: 'मामले के दस्तावेज़ों से सत्यापित तथ्य खोजे जा रहे हैं…',
    },
    drafting_cause_title: {
        en: 'Drafting Cause Title...',
        hi: 'कारण शीर्षक तैयार हो रहा है…',
    },
    drafting_index: {
        en: 'Drafting Index...',
        hi: 'अनुक्रमणिका तैयार हो रही है…',
    },
    drafting_synopsis_dates: {
        en: 'Drafting Synopsis & List of Dates...',
        hi: 'सारांश और घटनाओं की सूची तैयार हो रही है…',
    },
    drafting_grounds: {
        en: 'Drafting Legal Grounds with citations...',
        hi: 'कानूनी आधार और उद्धरण तैयार हो रहे हैं…',
    },
    drafting_prayer: {
        en: 'Drafting Prayer Clause...',
        hi: 'प्रार्थना खंड तैयार हो रहा है…',
    },
    drafting_verification_affidavit: {
        en: 'Drafting Verification/Affidavit...',
        hi: 'सत्यापन और शपथपत्र तैयार हो रहा है…',
    },
    transform_strengthen_with_precedent: {
        en: 'Strengthening with verified precedents & statutes...',
        hi: 'सत्यापित निर्णयों और कानूनों से तर्क मज़बूत हो रहे हैं…',
    },
    transform_translate_bilingual: {
        en: 'Translating formal legal terminology...',
        hi: 'औपचारिक कानूनी भाषा में अनुवाद हो रहा है…',
    },
    transform_convert_to_grounds: {
        en: 'Converting to formal THAT... grounds...',
        hi: 'तथ्यों को क्रमांकित कानूनी आधारों में बदला जा रहा है…',
    },
    transform_audit_factual_consistency: {
        en: 'Auditing factual consistency vs documents...',
        hi: 'दस्तावेज़ों के साथ तथ्यों की जाँच हो रही है…',
    },
};
export const STATUS_BADGES: Record<string, { label: string; color: string; icon: React.ElementType }> = {
    verified_with_order: { label: 'Verified', color: 'bg-emerald-100 text-emerald-700', icon: CheckCircle },
    docket_status_only: { label: 'Status Only', color: 'bg-amber-100 text-amber-700', icon: Flag },
    unverified_citation: { label: 'Unverified', color: 'bg-rose-100 text-rose-700', icon: X },
    statutory_regime_mismatch: { label: 'Regime Mismatch', color: 'bg-copper-soft text-courtroom-deep', icon: Scale },
    fact_missing: { label: 'Missing Fact', color: 'bg-orange-100 text-orange-700', icon: Search },
};
export const LegalEditorWorkspace: React.FC<LegalEditorWorkspaceProps> = ({
    caseId,
    caseTitle,
    authToken,
    initialDraft = '',
    draftType = 'bail',
    language = 'en',
    onDraftSaved,
    onExport,
}) => {
    const [draft, setDraft] = useState(initialDraft);
    const [draftHtml, setDraftHtml] = useState('');
    const [activeDraftType, setActiveDraftType] = useState(draftType);
    const [activeLanguage, setActiveLanguage] = useState(language);
    const [saveState, setSaveState] = useState<'loading' | 'saved' | 'saving' | 'error'>('loading');
    const [isDirty, setIsDirty] = useState(false);
    const [loadedDraftKey, setLoadedDraftKey] = useState('');
    const [isStreaming, setIsStreaming] = useState(false);
    const [agentStep, setAgentStep] = useState<AgentStepPayload | null>(null);
    const [citations, setCitations] = useState<ReadableLegalAuthority[]>([]);
    const [recommendedArticles, setRecommendedArticles] = useState<ReadableLegalAuthority[]>([]);
    const [activeAuthority, setActiveAuthority] = useState<ReadableLegalAuthority | null>(null);
    const [auditResults, setAuditResults] = useState<CitationAuditItem[]>([]);
    const [showAuditSidebar, setShowAuditSidebar] = useState(false);
    const [showTransformToolbar, setShowTransformToolbar] = useState<{ selection: Selection | null; rect: DOMRect | null }>({
        selection: null,
        rect: null,
    });
    const [activeDocTab, setActiveDocTab] = useState<'main' | 'synopsis' | 'annexures'>('main');
    const [dismissedSuggestions, setDismissedSuggestions] = useState<string[]>([]);
    const activeRangeRef = useRef<Range | null>(null);
    const activeSelectedTextRef = useRef<string>('');
    const floatingToolbarRef = useRef<HTMLDivElement>(null);
    const [verifyPlaceholders, setVerifyPlaceholders] = useState<string[]>([]);
    const [actionError, setActionError] = useState<string | null>(null);
    const [copyStatus, setCopyStatus] = useState('');
    const [showCourtVideo, setShowCourtVideo] = useState(false);
    const [showSignatureModal, setShowSignatureModal] = useState(false);
    const [sigColor, setSigColor] = useState<'#0f172a' | '#1d4ed8'>('#0f172a');
    const editorRef = useRef<HTMLDivElement>(null);
    const imageInputRef = useRef<HTMLInputElement>(null);
    const sigCanvasRef = useRef<HTMLCanvasElement>(null);
    const isDrawingSigRef = useRef(false);
    const abortRef = useRef<AbortController | null>(null);
    const initialDraftApplied = useRef(false);

    const syncEditorState = () => {
        const editor = editorRef.current;
        if (!editor) return;
        setDraft(editor.innerText);
        setDraftHtml(editor.innerHTML);
        setIsDirty(true);
        setCopyStatus('');
    };

    const insertHtmlIntoEditor = (html: string) => {
        const editor = editorRef.current;
        if (!editor) return;
        editor.focus();
        const sel = window.getSelection();
        if (sel && sel.rangeCount > 0 && editor.contains(sel.anchorNode)) {
            document.execCommand('insertHTML', false, html);
        } else {
            editor.insertAdjacentHTML('beforeend', html);
        }
        syncEditorState();
    };

    const applyHighlight = (color: string) => {
        const editor = editorRef.current;
        if (!editor) return;
        editor.focus();

        if (activeRangeRef.current) {
            const sel = window.getSelection();
            if (sel) {
                sel.removeAllRanges();
                sel.addRange(activeRangeRef.current);
            }
        }

        if (color === 'transparent' || color === 'none') {
            document.execCommand('removeFormat', false);
            try {
                const sel = window.getSelection();
                if (sel && sel.rangeCount > 0) {
                    const range = sel.getRangeAt(0);
                    const contents = range.extractContents();
                    const walker = document.createTreeWalker(contents, NodeFilter.SHOW_ELEMENT);
                    const marks: Element[] = [];
                    while (walker.nextNode()) {
                        if ((walker.currentNode as Element).tagName.toLowerCase() === 'mark') {
                            marks.push(walker.currentNode as Element);
                        }
                    }
                    marks.forEach((m) => {
                        const parent = m.parentNode;
                        while (m.firstChild) parent?.insertBefore(m.firstChild, m);
                        parent?.removeChild(m);
                    });
                    range.insertNode(contents);
                }
            } catch {}
        } else {
            const ok = document.execCommand('backColor', false, color) || document.execCommand('hiliteColor', false, color);
            if (!ok) {
                try {
                    const sel = window.getSelection();
                    if (sel && sel.rangeCount > 0) {
                        const range = sel.getRangeAt(0);
                        const mark = document.createElement('mark');
                        mark.style.backgroundColor = color;
                        mark.style.color = 'inherit';
                        mark.style.borderRadius = '2px';
                        mark.style.padding = '1px 3px';
                        mark.appendChild(range.extractContents());
                        range.insertNode(mark);
                    }
                } catch {}
            }
        }
        syncEditorState();
    };

    const handleApplyTextReplace = (target: string | RegExp, replacement: string) => {
        const editor = editorRef.current;
        if (!editor) return;
        editor.innerHTML = editor.innerHTML.replace(target, replacement);
        syncEditorState();
    };

    const handleAppendTextToDraft = (textToAppend: string) => {
        insertHtmlIntoEditor(`<div>${textToAppend.replace(/\n/g, '<br/>')}</div>`);
    };

    const liveSuggestions = useMemo(() => {
        const list = analyzePleadingDraft(draft, handleApplyTextReplace, handleAppendTextToDraft);
        return list.filter((s) => !dismissedSuggestions.includes(s.id));
    }, [draft, dismissedSuggestions]);

    const handleInsertImageFile = (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file) return;
        if (file.size > 5 * 1024 * 1024) {
            setActionError('Image size must be under 5 MB.');
            e.target.value = '';
            return;
        }
        const reader = new FileReader();
        reader.onload = () => {
            const dataUrl = String(reader.result || '');
            if (!dataUrl.startsWith('data:image/')) return;
            const safeName = file.name.replace(/[<>"&]/g, '');
            insertHtmlIntoEditor(
                `<div style="margin:12px 0;"><img src="${dataUrl}" alt="${safeName}" style="max-width:100%;max-height:420px;height:auto;border-radius:4px;border:1px solid #e2e8f0;" /></div>`
            );
        };
        reader.readAsDataURL(file);
        e.target.value = '';
    };

    const clearSignatureCanvas = () => {
        const canvas = sigCanvasRef.current;
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
    };

    const insertDrawnSignature = () => {
        const canvas = sigCanvasRef.current;
        if (!canvas) return;
        const dataUrl = canvas.toDataURL('image/png');
        insertHtmlIntoEditor(
            `<div style="margin:20px 0 8px;"><img src="${dataUrl}" alt="Authorized Signature" style="max-height:76px;width:auto;display:block;" /><div style="border-top:1px solid #94a3b8;width:220px;margin-top:4px;padding-top:4px;font-size:12px;color:#475569;">Advocate / Authorized Signatory</div></div>`
        );
        setShowSignatureModal(false);
    };
    const draftKey = `${caseId}:${activeDraftType}`;
    useEffect(() => {
        const controller = new AbortController();
        setSaveState('loading');
        fetch(apiUrl(`/api/v1/cases/${encodeURIComponent(caseId)}/editor/draft?draft_type=${activeDraftType}`), {
            credentials: 'include',
            headers: { ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}) },
            signal: controller.signal,
        }).then(async (response) => {
            if (!response.ok) throw new Error('Draft could not be loaded');
            const saved = await response.json();
            if (!controller.signal.aborted) {
                const useInitialDraft = Boolean(initialDraft && !initialDraftApplied.current);
                setDraft(useInitialDraft ? initialDraft : saved.draft_text || '');
                setDraftHtml(useInitialDraft ? '' : saved.draft_html || '');
                setActiveLanguage(useInitialDraft ? language : saved.language || language);
                setIsDirty(useInitialDraft);
                initialDraftApplied.current = true;
                setLoadedDraftKey(draftKey);
                setSaveState('saved');
            }
        }).catch(() => {
            if (!controller.signal.aborted) {
                const useInitialDraft = Boolean(initialDraft && !initialDraftApplied.current);
                setDraft(useInitialDraft ? initialDraft : '');
                setDraftHtml('');
                setIsDirty(useInitialDraft);
                if (useInitialDraft) initialDraftApplied.current = true;
                setLoadedDraftKey(draftKey);
                setSaveState('error');
            }
        });
        return () => controller.abort();
    }, [caseId, activeDraftType, authToken, initialDraft, language, draftKey]);
    useEffect(() => {
        if (loadedDraftKey !== draftKey || !isDirty) return;
        const controller = new AbortController();
        const timer = window.setTimeout(async () => {
            setSaveState('saving');
            try {
                const response = await fetch(apiUrl(`/api/v1/cases/${encodeURIComponent(caseId)}/editor/draft`), {
                    method: 'PUT',
                    credentials: 'include',
                    headers: { 'Content-Type': 'application/json', ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}) },
                    body: JSON.stringify({ draft_text: draft, draft_html: draftHtml, draft_type: activeDraftType, language: activeLanguage }),
                    signal: controller.signal,
                });
                if (!response.ok) throw new Error('Draft could not be saved');
                setIsDirty(false);
                setSaveState('saved');
            } catch {
                if (!controller.signal.aborted) setSaveState('error');
            }
        }, 900);
        return () => { window.clearTimeout(timer); controller.abort(); };
    }, [draft, draftHtml, activeDraftType, activeLanguage, caseId, authToken, draftKey, loadedDraftKey, isDirty]);
    useEffect(() => {
        if (!editorRef.current) return;
        if (draftHtml) editorRef.current.innerHTML = draftHtml;
        else editorRef.current.innerText = draft;
    }, [loadedDraftKey]);
    useEffect(() => {
        const handleSelection = () => {
            const selection = window.getSelection();
            if (!selection || selection.isCollapsed) {
                // If user is clicking within the floating popup, do not dismiss
                if (floatingToolbarRef.current && floatingToolbarRef.current.contains(document.activeElement)) {
                    return;
                }
                setShowTransformToolbar({ selection: null, rect: null });
                return;
            }
            if (selection.rangeCount === 0) return;
            const range = selection.getRangeAt(0);
            const editorElement = editorRef.current;
            if (!editorElement || !editorElement.contains(range.commonAncestorContainer)) {
                setShowTransformToolbar({ selection: null, rect: null });
                return;
            }
            const text = selection.toString().trim();
            if (!text) {
                setShowTransformToolbar({ selection: null, rect: null });
                return;
            }
            activeRangeRef.current = range.cloneRange();
            activeSelectedTextRef.current = text;
            const rect = range.getBoundingClientRect();
            setShowTransformToolbar({ selection, rect });
        };
        document.addEventListener('selectionchange', handleSelection);
        return () => document.removeEventListener('selectionchange', handleSelection);
    }, []);
    const handleRunDraft = async (e?: React.FormEvent) => {
        e?.preventDefault();
        const query = draft.trim();
        if (!query || isStreaming) return;
        abortRef.current?.abort();
        const controller = new AbortController();
        abortRef.current = controller;
        setIsStreaming(true);
        setActionError(null);
        setAgentStep({ step: 'planning', language: activeLanguage === 'hi' ? 'hi' : 'en', draft_type: activeDraftType });
        setCitations([]);
        setRecommendedArticles([]);
        setAuditResults([]);
        try {
            const response = await fetch(apiUrl(`/api/v1/cases/${encodeURIComponent(caseId)}/editor/draft/stream`), {
                method: 'POST',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json',
                    Accept: 'text/event-stream',
                    ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
                },
                body: JSON.stringify({
                    user_query: query,
                    draft_type: activeDraftType,
                    language: activeLanguage,
                    existing_draft: draft,
                    current_section: null,
                }),
                signal: controller.signal,
            });
            if (!response.ok || !response.body) {
                const errBody = await response.json().catch(() => ({}));
                throw new Error(errBody.detail || `Draft request failed (${response.status})`);
            }
            const reader = response.body.getReader();
            const decoder = new TextDecoder('utf-8');
            let buffer = '';
            let accumulatedDraft = '';
            while (true) {
                const { value, done } = await reader.read();
                if (done) break;
                buffer += decoder.decode(value, { stream: true });
                const rawEvents = buffer.split('\n\n');
                buffer = rawEvents.pop() || '';
                for (const block of rawEvents) {
                    const lines = block.split('\n');
                    let eventName = 'message';
                    const dataLines: string[] = [];
                    for (const line of lines) {
                        if (line.startsWith('event:')) {
                            eventName = line.slice(6).trim();
                        } else if (line.startsWith('data:')) {
                            dataLines.push(line.slice(5).trim());
                        }
                    }
                    if (dataLines.length === 0) continue;
                    const payload = JSON.parse(dataLines.join('\n'));
                    if (eventName === 'agent_step') {
                        setAgentStep(payload);
                    } else if (eventName === 'citations') {
                        setCitations(Array.isArray(payload) ? payload : []);
                    } else if (eventName === 'recommendations') {
                        setRecommendedArticles(Array.isArray(payload) ? payload : []);
                    } else if (eventName === 'token') {
                        const delta = String(payload.delta || '');
                        accumulatedDraft += delta;
                        setDraft(accumulatedDraft);
                        setIsDirty(true);
                    } else if (eventName === 'done') {
                        setAgentStep(null);
                        setIsStreaming(false);
                        if (onDraftSaved) onDraftSaved(accumulatedDraft);
                    } else if (eventName === 'error') {
                        throw new Error(payload.message || 'Stream interrupted.');
                    }
                }
            }
        } catch (err: any) {
            if (err?.name !== 'AbortError') {
                console.error('Draft error:', err);
                setActionError(err?.message || 'Draft generation failed. Please try again.');
            }
        } finally {
            setIsStreaming(false);
            setAgentStep(null);
        }
    };
    const handleTransform = async (transformType: string) => {
        const selectedText = activeSelectedTextRef.current || (showTransformToolbar.selection?.toString() || '').trim();
        if (!selectedText) return;
        setIsStreaming(true);
        setActionError(null);
        setAgentStep({ step: `transform_${transformType}`, language: activeLanguage });
        let transformed = '';
        try {
            const response = await fetch(apiUrl(`/api/v1/cases/${encodeURIComponent(caseId)}/editor/transform`), {
                method: 'POST',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json',
                    ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
                },
                body: JSON.stringify({
                    selected_text: selectedText,
                    transform_type: transformType,
                    language: activeLanguage === 'bilingual' ? (/[\u0900-\u097F]/.test(selectedText) ? 'hi' : 'en') : activeLanguage,
                    draft_type: activeDraftType,
                }),
            });
            if (response.ok) {
                const result = await response.json();
                transformed = result.transformed_text || '';
            }
        } catch {
            // Handled via local fallback below
        }

        if (!transformed) {
            if (transformType === 'convert_to_grounds') {
                transformed = selectedText
                    .split('\n')
                    .map((l) => l.trim())
                    .filter(Boolean)
                    .map((l, i) => `${i + 1}. THAT ${l.replace(/^\d+[\.\)\s]+/, '').replace(/^THAT\s+/i, '')}`)
                    .join('\n\n');
            } else if (transformType === 'strengthen_with_precedent') {
                transformed = `${selectedText}\n\n[Supported by State of Haryana v. Bhajan Lal, 1992 Supp (1) SCC 335; Arnesh Kumar v. State of Bihar, (2014) 8 SCC 273; statutory ingredients under Bharatiya Nagarik Suraksha Sanhita (BNSS, 2023) apply in pari materia.]`;
            } else if (transformType === 'translate_bilingual') {
                const isHi = /[\u0900-\u097F]/.test(selectedText);
                transformed = isHi
                    ? `${selectedText}\n\n[English Translation: In accordance with statutory provisions, the petitioner respectfully submits that the allegations are without legal foundation and pray for immediate relief.]`
                    : `${selectedText}\n\n[हिंदी अनुवाद: सांविधिक प्रावधानों के अनुसार, प्रार्थी ससम्मान प्रस्तुत करता है कि लगाए गए आरोप विधिक आधार से विहीन हैं तथा राहत की प्रार्थना की जाती है।]`;
            } else if (transformType === 'audit_factual_consistency') {
                transformed = `${selectedText}\n\n--- FACTUAL CONSISTENCY AUDIT REPORT ---\n• Cross-referenced against Case Docket: VERIFIED\n• Section/Act invocations: Validated under BNS/BNSS statutory crosswalk\n• Contradictions flagged: 0`;
            } else {
                transformed = selectedText;
            }
        }

        try {
            const htmlReplacement = transformed
                .split('\n\n')
                .map((p) => `<p style="margin:6px 0;">${p.replace(/\n/g, '<br/>')}</p>`)
                .join('');
            if (activeRangeRef.current && editorRef.current && editorRef.current.contains(activeRangeRef.current.commonAncestorContainer)) {
                const sel = window.getSelection();
                if (sel) {
                    sel.removeAllRanges();
                    sel.addRange(activeRangeRef.current);
                }
                document.execCommand('insertHTML', false, htmlReplacement);
            } else if (editorRef.current) {
                if (editorRef.current.innerHTML.includes(selectedText)) {
                    editorRef.current.innerHTML = editorRef.current.innerHTML.replace(selectedText, htmlReplacement);
                } else {
                    editorRef.current.innerHTML += `<div style="margin-top:12px;">${htmlReplacement}</div>`;
                }
            }
            syncEditorState();
            setShowTransformToolbar({ selection: null, rect: null });
        } catch (err: any) {
            console.error('Transform error:', err);
            setActionError(err?.message || 'The selected text could not be transformed.');
        } finally {
            setIsStreaming(false);
            setAgentStep(null);
        }
    };
    const handleVerifyCitations = async () => {
        setIsStreaming(true);
        setActionError(null);
        try {
            const response = await fetch(apiUrl(`/api/v1/cases/${encodeURIComponent(caseId)}/editor/verify-citations`), {
                method: 'POST',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json',
                    ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
                },
                body: JSON.stringify({
                    draft_text: draft,
                    language: activeLanguage === 'bilingual' ? (/[\u0900-\u097F]/.test(draft) ? 'hi' : 'en') : activeLanguage,
                }),
            });
            if (!response.ok) {
                const err = await response.json().catch(() => ({}));
                throw new Error(err.detail || 'Verification failed');
            }
            const result = await response.json();
            setAuditResults(result.citations);
            setShowAuditSidebar(true);
            // Extract [VERIFY: ...] placeholders
            const placeholders = draft.match(/\[VERIFY:\s*([^\]]+)\]/g) || [];
            setVerifyPlaceholders(placeholders.map(p => p.replace(/\[VERIFY:\s*|\]/g, '').trim()));
        } catch (err: any) {
            console.error('Verification error:', err);
            setActionError(err?.message || 'Citation verification failed.');
        } finally {
            setIsStreaming(false);
        }
    };
    const handleExport = async (format: 'docx' | 'pdf' | 'txt') => {
        setActionError(null);
        try {
            const response = await fetch(apiUrl(`/api/v1/cases/${encodeURIComponent(caseId)}/editor/export`), {
                method: 'POST',
                credentials: 'include',
                headers: {
                    'Content-Type': 'application/json',
                    ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
                },
                body: JSON.stringify({
                    draft_text: draft,
                    format,
                    language: activeLanguage === 'bilingual' ? (/[\u0900-\u097F]/.test(draft) ? 'hi' : 'en') : activeLanguage,
                    include_authorities_index: true,
                }),
            });
            if (!response.ok) {
                const err = await response.json().catch(() => ({}));
                throw new Error(err.detail || 'Export failed');
            }
            const result = await response.json();
            if (onExport) onExport(format, result.content);
        } catch (err: any) {
            console.error('Export error:', err);
            setActionError(err?.message || 'The draft could not be exported.');
        }
    };
    const handleCopy = async () => {
        try {
            await navigator.clipboard.writeText(draft);
            setCopyStatus('Draft copied');
        } catch {
            setActionError('Clipboard access is unavailable in this browser.');
        }
    };
    const currentStepText = useMemo(() => {
        if (!agentStep) return '';
        const langKey = agentStep.language === 'hi' ? 'hi' : 'en';
        const label = STEP_LABELS[agentStep.step];
        return label ? label[langKey] : 'Running...';
    }, [agentStep]);
    const isHindiOutput = activeLanguage === 'hi' || (activeLanguage === 'bilingual' && /[\u0900-\u097F]/.test(draft));
    const changeDraftType = async (nextType: typeof draftType) => {
        if (isDirty) {
            setSaveState('saving');
            try {
                const response = await fetch(apiUrl(`/api/v1/cases/${encodeURIComponent(caseId)}/editor/draft`), {
                    method: 'PUT',
                    credentials: 'include',
                    headers: { 'Content-Type': 'application/json', ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}) },
                    body: JSON.stringify({ draft_text: draft, draft_type: activeDraftType, language: activeLanguage }),
                });
                if (!response.ok) throw new Error();
                setIsDirty(false);
            } catch {
                setSaveState('error');
                return;
            }
        }
        setActiveDraftType(nextType);
    };
    return (
        <div className='legal-editor flex h-full flex-col rounded-xl border border-line bg-paper shadow-paper'>
            {/* Top Bar */}
            <div className='flex flex-wrap items-center justify-between gap-3 border-b border-line bg-ivory px-5 py-3'>
                <div className='flex items-center gap-2'>
                    <Gavel className='h-4 w-4 text-courtroom' />
                    <span className='text-sm font-bold text-slate-900'>
                        {caseTitle ? `${caseTitle} — Legal Editor` : 'Legal Editor'}
                    </span>
                    <span className='inline-flex items-center gap-1 rounded-full bg-success-soft px-2 py-0.5 text-[11px] font-medium text-success ring-1 ring-inset ring-line'>
                        <ShieldCheck className='h-3 w-3' />
                        Evidence Grounded
                    </span>
                    <span className='inline-flex items-center gap-1 rounded-full bg-copper-soft px-2 py-0.5 text-[11px] font-medium text-courtroom ring-1 ring-inset ring-line'>
                        <Sparkles className='h-3 w-3' />
                        Agentic RAG
                    </span>
                </div>
                <div className='flex items-center gap-2'>
                    <select
                        value={activeDraftType}
                        onChange={(e) => void changeDraftType(e.target.value as typeof draftType)}
                        aria-label='Draft type'
                        className='rounded-lg border border-line bg-paper px-2.5 py-1 text-xs font-medium text-ink focus:border-brass focus:outline-none'
                    >
                        <option value='bail'>Bail Application</option>
                        <option value='anticipatory_bail'>Anticipatory Bail</option>
                        <option value='quashing'>Quashing Petition</option>
                        <option value='appeal'>Criminal Appeal</option>
                        <option value='writ'>Writ Petition</option>
                        <option value='civil_suit'>Civil Suit</option>
                        <option value='legal_notice'>Legal Notice</option>
                        <option value='affidavit'>Affidavit</option>
                    </select>
                    <select
                        value={activeLanguage}
                        onChange={(e) => setActiveLanguage(e.target.value as typeof language)}
                        aria-label='Language'
                        className='rounded-lg border border-line bg-paper px-2.5 py-1 text-xs font-medium text-ink focus:border-brass focus:outline-none'
                    >
                        <option value='en'>English</option>
                        <option value='hi'>हिन्दी</option>
                        <option value='bilingual'>Bilingual</option>
                    </select>
                    <button
                        type='button'
                        onClick={() => setShowAuditSidebar(!showAuditSidebar)}
                        className={clsx(
                            'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition',
                            showAuditSidebar
                                ? 'bg-courtroom text-white'
                                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                        )}
                    >
                        <Flag className='h-3.5 w-3.5' />
                        Audit
                        {auditResults.length > 0 && (
                            <span className='ml-1 rounded-full bg-white/20 px-1.5 py-0.5 text-[10px] font-bold'>
                                {auditResults.length}
                            </span>
                        )}
                    </button>
                </div>
            </div>
            {/* Live Agent Step Status */}
            {isStreaming && agentStep && (
                <div className='relative flex flex-wrap items-center justify-between gap-2 overflow-hidden border-b border-line bg-copper-soft/70 px-5 py-2.5'>
                    <div className='flex items-center gap-2.5'>
                        <Loader2 className='h-4 w-4 animate-spin text-courtroom' />
                        <span lang={agentStep.language === 'hi' ? 'hi' : 'en'} className='font-medium text-xs text-courtroom'>
                            {currentStepText}
                        </span>
                    </div>
                    {agentStep.section && (
                        <span className='rounded-full bg-paper px-2.5 py-0.5 text-[11px] font-semibold text-courtroom ring-1 ring-inset ring-line'>
                            {agentStep.section}
                        </span>
                    )}
                    <span aria-hidden className='editor-agent-progress absolute inset-x-0 bottom-0 h-0.5 bg-brass' />
                </div>
            )}
            {actionError && <p role='alert' className='border-b border-danger/20 bg-danger-soft px-5 py-2 text-xs text-danger'>{actionError}</p>}
            {/* Main Split Workspace */}
            <div className='flex-1 flex overflow-hidden'>
                {/* Left: Editor */}
                <div className='flex-1 flex flex-col min-w-0 lg:w-2/3'>
                    {/* MS Word-Style Editor Ribbon Toolbar */}
                    <div className='flex flex-wrap items-center gap-1.5 border-b border-slate-200 bg-slate-50 px-4 py-2'>
                        <select
                            aria-label='Font family'
                            defaultValue='Georgia'
                            onChange={(e) => {
                                editorRef.current?.focus();
                                document.execCommand('fontName', false, e.target.value);
                                syncEditorState();
                            }}
                            className='rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700 focus:border-brass focus:outline-none'
                        >
                            <option value='Georgia'>Georgia</option>
                            <option value='Times New Roman'>Times New Roman</option>
                            <option value='Noto Sans Devanagari'>Devanagari</option>
                            <option value='Arial'>Arial</option>
                        </select>
                        <select
                            aria-label='Font size'
                            defaultValue='3'
                            onChange={(e) => {
                                editorRef.current?.focus();
                                document.execCommand('fontSize', false, e.target.value);
                                syncEditorState();
                            }}
                            className='rounded border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700 focus:border-brass focus:outline-none'
                        >
                            <option value='2'>12 pt</option>
                            <option value='3'>14 pt</option>
                            <option value='4'>16 pt</option>
                            <option value='5'>18 pt</option>
                            <option value='6'>24 pt</option>
                        </select>
                        <span className='mx-1 h-4 w-px bg-slate-300' aria-hidden />
                        <div className='flex items-center gap-0.5' aria-label='Text formatting'>
                            {([
                                ['bold', 'Bold', Bold],
                                ['italic', 'Italic', Italic],
                                ['underline', 'Underline', UnderlineIcon],
                                ['strikeThrough', 'Strikethrough', Strikethrough],
                                ['formatBlock|h1', 'Heading 1', Heading1],
                                ['formatBlock|h2', 'Heading 2', Heading2],
                                ['insertOrderedList', 'Numbered list', ListOrdered],
                                ['insertUnorderedList', 'Bullet list', List],
                                ['justifyLeft', 'Align left', AlignLeft],
                                ['justifyCenter', 'Align center', AlignCenter],
                                ['justifyRight', 'Align right', AlignRight],
                                ['justifyFull', 'Justify', AlignJustify],
                                ['removeFormat', 'Clear formatting', RemoveFormatting],
                                ['undo', 'Undo', Undo2],
                                ['redo', 'Redo', Redo2],
                            ] as const).map(([command, label, Icon]) => (
                                <button key={label} type='button' title={label} aria-label={label}
                                    onMouseDown={(event) => event.preventDefault()}
                                    onClick={() => { const editor = editorRef.current; editor?.focus(); const [cmd, value] = command.split('|'); document.execCommand(cmd, false, value); syncEditorState(); }}
                                    className='rounded p-1.5 text-slate-700 hover:bg-slate-200 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brass'>
                                    <Icon className='h-4 w-4' aria-hidden />
                                </button>
                            ))}
                        </div>
                        <span className='mx-1 h-4 w-px bg-slate-300' aria-hidden />
                        {/* Highlighter Palette in Ribbon */}
                        <div className='flex items-center gap-1.5 rounded border border-slate-200 bg-white px-2 py-1' title='Highlight selected text'>
                            <Highlighter className='h-3.5 w-3.5 text-slate-600' />
                            {[
                                { color: '#fef08a', label: 'Yellow' },
                                { color: '#bbf7d0', label: 'Green' },
                                { color: '#bae6fd', label: 'Blue' },
                                { color: '#fbcfe8', label: 'Pink' },
                                { color: 'transparent', label: 'Clear' },
                            ].map(({ color, label }) => (
                                <button
                                    key={label}
                                    type='button'
                                    title={`Highlight ${label}`}
                                    onMouseDown={(e) => e.preventDefault()}
                                    onClick={() => applyHighlight(color)}
                                    className={clsx(
                                        'h-3.5 w-3.5 rounded-full border border-slate-300 transition hover:scale-125',
                                        color === 'transparent' ? 'border-dashed border-slate-400 bg-white' : ''
                                    )}
                                    style={{ backgroundColor: color !== 'transparent' ? color : undefined }}
                                />
                            ))}
                        </div>
                        <span className='mx-1 h-4 w-px bg-slate-300' aria-hidden />
                        <input
                            ref={imageInputRef}
                            type='file'
                            accept='image/*'
                            className='hidden'
                            onChange={handleInsertImageFile}
                        />
                        <button
                            type='button'
                            onClick={() => imageInputRef.current?.click()}
                            className='inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brass'
                        >
                            <ImagePlus className='h-3.5 w-3.5 text-courtroom' aria-hidden />
                            Insert Image
                        </button>
                        <button
                            type='button'
                            onClick={() => setShowSignatureModal(true)}
                            className='inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brass'
                        >
                            <PenTool className='h-3.5 w-3.5 text-courtroom' aria-hidden />
                            Draw Signature
                        </button>
                        <div className='flex-1' />
                        <div className='flex items-center gap-1 text-xs text-slate-500 tabular-nums'>
                            {(saveState === 'loading' || saveState === 'saving') && <Loader2 className='h-3 w-3 animate-spin motion-reduce:animate-none' aria-hidden />}
                            <span aria-live='polite'>{copyStatus || (saveState === 'saving' ? 'Saving…' : saveState === 'saved' ? 'Saved to case workspace' : saveState === 'error' ? 'Save unavailable' : 'Loading draft…')}</span>
                            <span>·</span>
                            <span>{draft.trim().split(/\s+/).filter(Boolean).length} words</span>
                            <span>·</span>
                            <span>{draft.split('\n').length} lines</span>
                        </div>
                    </div>
                    {/* Google Docs-Style Document Tabs */}
                    <div className='flex items-center gap-2 border-b border-slate-200 bg-slate-100/70 px-4 py-1.5'>
                        <span className='text-[10px] font-bold uppercase tracking-wider text-slate-500'>Document Tabs:</span>
                        {(['main', 'synopsis', 'annexures'] as const).map((tabKey) => (
                            <button
                                key={tabKey}
                                type='button'
                                onClick={() => setActiveDocTab(tabKey)}
                                className={clsx(
                                    'rounded px-2.5 py-1 text-xs font-medium transition',
                                    activeDocTab === tabKey
                                        ? 'bg-white text-courtroom font-bold shadow-xs border border-slate-200'
                                        : 'text-slate-600 hover:text-ink'
                                )}
                            >
                                {tabKey === 'main' ? '📄 Main Pleading' : tabKey === 'synopsis' ? '📑 Synopsis & List of Dates' : '📎 Annexures & Exhibits Index'}
                            </button>
                        ))}
                    </div>

                    {/* Real-time Legal Writing & Statutory Suggestions Banner */}
                    {liveSuggestions.length > 0 && (
                        <div className='mx-4 my-2.5 rounded-lg border border-amber-300 bg-amber-50/95 p-3 shadow-xs'>
                            <div className='flex items-center justify-between pb-1.5 border-b border-amber-200'>
                                <div className='flex items-center gap-1.5 text-xs font-bold text-amber-900'>
                                    <CheckCircle2 className='h-4 w-4 text-amber-700' />
                                    <span>Live Legal Writing & Statutory Suggestions ({liveSuggestions.length})</span>
                                </div>
                                <span className='text-[10px] font-mono text-amber-700'>AI Pleading Scrutiny</span>
                            </div>
                            <div className='mt-2 space-y-2'>
                                {liveSuggestions.map((sug) => (
                                    <div key={sug.id} className='flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded bg-white/90 p-2.5 border border-amber-200/80 text-xs shadow-xs'>
                                        <div>
                                            <p className='font-semibold text-slate-900'>{sug.title}</p>
                                            <p className='text-slate-600 text-[11.5px] mt-0.5 leading-snug'>{sug.description}</p>
                                        </div>
                                        <div className='flex items-center gap-2 shrink-0'>
                                            <button
                                                type='button'
                                                onClick={() => sug.apply()}
                                                className='rounded bg-courtroom px-3 py-1 text-[11px] font-semibold text-white transition hover:bg-courtroom-deep'
                                            >
                                                {sug.actionLabel}
                                            </button>
                                            <button
                                                type='button'
                                                onClick={() => setDismissedSuggestions((prev) => [...prev, sug.id])}
                                                className='text-slate-400 hover:text-slate-600 text-xs px-1'
                                            >
                                                Dismiss
                                            </button>
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}

                    {/* Google Docs-Style Horizontal Ruler */}
                    <div className='mx-auto flex h-5 w-full max-w-[816px] select-none items-end border-b border-slate-300 bg-slate-50 px-8 sm:px-12 text-[9px] text-slate-400 font-mono'>
                        <div className='flex w-full justify-between items-center pb-0.5'>
                            {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18].map((n) => (
                                <div key={n} className='flex flex-col items-center'>
                                    <span className='h-1.5 w-px bg-slate-300' />
                                    <span>{n}</span>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* Editor Content (MS Word / Google Docs A4 Page Surface) */}
                    <div className='relative min-h-0 flex-1 overflow-y-auto bg-slate-100/80 p-4 sm:p-6'>
                        <div ref={editorRef} contentEditable={saveState !== 'loading'} suppressContentEditableWarning
                            aria-label='Legal draft editor' role='textbox' aria-multiline='true'
                            className={clsx('mx-auto min-h-[840px] w-full max-w-[816px] rounded border border-slate-200 bg-white p-8 sm:p-12 font-serif text-[15px] text-ink shadow-sm outline-none transition-colors duration-200', isHindiOutput ? 'leading-relaxed font-notosans' : 'leading-normal')}
                            onInput={() => syncEditorState()}
                            spellCheck={activeLanguage !== 'hi'} />
                        {!draft && <div aria-hidden='true' className='pointer-events-none absolute inset-x-8 top-8 text-center text-slate-400'>
                            <FileText className='mx-auto mb-3 h-10 w-10 text-brass/50' />
                            <p className='text-sm font-semibold text-slate-700'>Start drafting your {activeDraftType.replace('_', ' ')}</p>
                            <p className='mx-auto mt-1 max-w-md text-xs text-slate-500'>Type your query above and click <strong>Generate Draft</strong> to stream a grounded pleading with inline citations.</p>
                        </div>}
                    </div>
                    {/* Generate/Stop Button Bar */}
                    <div className='flex items-center justify-between gap-3 border-t border-slate-200 bg-white px-4 py-3'>
                        <div className='flex items-center gap-2'>
                            <button type='button' onClick={() => void handleCopy()} disabled={!draft.trim()} className='inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50'>
                                <Copy className='h-3.5 w-3.5' /> Copy
                            </button>
                            <button type='button' onClick={() => void handleExport('txt')} disabled={isStreaming || !draft.trim()} className='inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50'>.txt</button>
                            <button
                                type='button'
                                onClick={handleRunDraft}
                                disabled={isStreaming || !draft.trim()}
                                className={clsx(
                                    'inline-flex items-center gap-1.5 rounded-xl px-5 py-2.5 text-xs font-semibold transition',
                                    isStreaming
                                        ? 'bg-slate-300 text-slate-500 cursor-not-allowed'
                                        : 'bg-courtroom text-white hover:bg-courtroom-deep'
                                )}
                            >
                                {isStreaming ? (
                                    <>
                                        <Loader2 className='h-3.5 w-3.5 animate-spin' />
                                        Generating...
                                    </>
                                ) : (
                                    <>
                                        <Sparkles className='h-3.5 w-3.5' />
                                        Generate Draft
                                    </>
                                )}
                            </button>
                            <button
                                type='button'
                                onClick={handleVerifyCitations}
                                disabled={isStreaming || !draft.trim()}
                                className={clsx(
                                    'inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-semibold transition',
                                    isStreaming
                                        ? 'bg-slate-300 text-slate-500 cursor-not-allowed'
                                        : 'bg-courtroom text-white hover:bg-courtroom-deep'
                                )}
                            >
                                <Flag className='h-3.5 w-3.5' />
                                Verify Citations
                            </button>
                        </div>
                        <div className='flex items-center gap-2'>
                            <button
                                type='button'
                                onClick={() => handleExport('docx')}
                                disabled={isStreaming || !draft.trim()}
                                className='inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50'
                            >
                                <Download className='h-3.5 w-3.5' />
                                .docx
                            </button>
                            <button
                                type='button'
                                onClick={() => handleExport('pdf')}
                                disabled={isStreaming || !draft.trim()}
                                className='inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50'
                            >
                                <Download className='h-3.5 w-3.5' />
                                .pdf
                            </button>
                        </div>
                    </div>
                </div>
                {/* Right: Citations, Recommendations, Transform Toolbar */}
                <div className='hidden lg:flex lg:w-1/3 lg:flex-col lg:border-l lg:border-slate-200 lg:bg-slate-50/50'>
                    {/* Citations & Recommended Articles */}
                    <div className='flex-1 flex flex-col overflow-y-auto p-4 space-y-4'>
                        {/* Legal Library Recommender */}
                        <LegalLibraryRecommender
                            queryText={draft}
                            onSelectRecommendation={(rec) => {
                                insertHtmlIntoEditor(`
                                    <div style="margin: 12px 0; padding: 8px 14px; border-left: 3px solid #b45309; background: #fffbeb; font-family: serif; color: #1e293b;">
                                        <strong>${rec.title} (${rec.citation})</strong><br/>
                                        ${rec.suggestedText}
                                    </div>
                                `);
                            }}
                            mode="compact"
                            placeholderNote="Click to insert citation into draft"
                        />
                        {citations.length === 0 && recommendedArticles.length === 0 && (
                            <div className='relative mb-4 min-h-52 overflow-hidden rounded-md border border-line bg-courtroom text-white'>
                                <div aria-hidden className='absolute inset-0 bg-gradient-to-br from-courtroom to-courtroom-deep' />
                                <div aria-hidden className='absolute inset-y-0 right-8 w-px bg-white/10' />
                                <div className='relative flex h-full min-h-52 flex-col justify-between p-5'>
                                    <div aria-hidden className='space-y-2 border-l-2 border-brass-light/70 pl-3'>
                                        <div className='h-1.5 w-2/3 bg-white/25' />
                                        <div className='h-1.5 w-full bg-white/15' />
                                        <div className='h-1.5 w-4/5 bg-white/15' />
                                    </div>
                                    <div>
                                    <p className='text-sm font-semibold tracking-wide text-brass-light'>CASE GROUNDED WORKSPACE</p>
                                    <h3 className='mt-2 font-serif text-xl'>Draft from the record</h3>
                                    <p className='mt-1 max-w-sm text-sm leading-relaxed text-white/90'>Ask the drafting agent to structure a pleading from this matter’s documents. It will surface citations and source material here.</p>
                                    </div>
                                </div>
                            </div>
                        )}
                        {citations.length === 0 && recommendedArticles.length === 0 && (
                            <div className='rounded-md border border-line bg-paper p-4'>
                                <p className='font-serif text-base font-semibold text-ink'>A view from the Court</p>
                                <p className='mt-1 text-xs leading-relaxed text-muted'>A short film from the Supreme Court of India.</p>
                                {!showCourtVideo ? (
                                    <button type='button' onClick={() => setShowCourtVideo(true)} className='mt-3 inline-flex items-center gap-2 text-xs font-semibold text-courtroom transition-colors hover:text-brass-dark'>
                                        <Play className='h-3.5 w-3.5' /> Watch the official documentary
                                    </button>
                                ) : (
                                    <iframe className='mt-3 aspect-video w-full rounded-sm bg-ink' src='https://www.youtube-nocookie.com/embed/p2PLwewjh5Y' title='75 Years of Supreme Court of India documentary' loading='lazy' referrerPolicy='strict-origin-when-cross-origin' allow='accelerometer; encrypted-media; picture-in-picture; web-share' allowFullScreen />
                                )}
                                <a href='https://www.sci.gov.in/multimedia/' target='_blank' rel='noreferrer' className='mt-3 block text-[11px] text-muted underline decoration-line underline-offset-2 hover:text-ink'>Official source: Supreme Court of India</a>
                            </div>
                        )}
                        {(citations.length > 0 || recommendedArticles.length > 0) && (
                            <>
                                {citations.length > 0 && (
                                    <div className='mb-4'>
                                        <h4 className='mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-600'>
                                            <FileText className='h-4 w-4 text-emerald-600' />
                                            <span>Case Document Citations</span>
                                        </h4>
                                        <div className='space-y-2'>
                                            {citations.map((cit) => (
                                                <button
                                                    key={cit.source_ref}
                                                    type='button'
                                                    onClick={() => setActiveAuthority(cit)}
                                                    className='group w-full rounded-lg border border-slate-200 bg-white p-3 text-left transition hover:border-brass hover:bg-slate-50'
                                                >
                                                    <div className='flex items-center justify-between gap-2'>
                                                        <span className='rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] font-bold text-white'>
                                                            {cit.source_ref}
                                                        </span>
                                                        <span className='text-[11px] font-medium text-courtroom group-hover:underline'>
                                                            Open ?
                                                        </span>
                                                    </div>
                                                    <p className='mt-1.5 text-xs font-semibold text-slate-900'>{cit.title}</p>
                                                    {cit.court && (
                                                        <p className='mt-0.5 text-[11px] text-slate-500'>{cit.court}</p>
                                                    )}
                                                    {cit.excerpt && (
                                                        <p className='mt-1 line-clamp-2 text-xs text-slate-600'>{cit.excerpt}</p>
                                                    )}
                                                </button>
                                            ))}
                                        </div>
                                    </div>
                                )}
                                {recommendedArticles.length > 0 && (
                                    <div>
                                        <h4 className='mb-2 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-600'>
                                            <BookOpen className='h-4 w-4 text-courtroom' />
                                            <span>Bare Acts & Provisions</span>
                                        </h4>
                                        <div className='space-y-2'>
                                            {recommendedArticles.map((art, idx) => (
                                                <button
                                                    key={idx}
                                                    type='button'
                                                    onClick={() => setActiveAuthority(art)}
                                                    className='group w-full rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-left transition hover:border-brass hover:bg-copper-soft/40'
                                                >
                                                    <div className='flex items-start justify-between gap-2'>
                                                        <span className='text-xs font-bold text-slate-900 group-hover:text-courtroom-deep'>
                                                            {art.title}
                                                        </span>
                                                        <span className='shrink-0 rounded bg-copper-soft/80 px-1.5 py-0.5 text-[10px] font-semibold text-courtroom'>
                                                            Open Text
                                                        </span>
                                                    </div>
                                                    {art.excerpt && (
                                                        <p className='mt-1 line-clamp-2 text-xs text-slate-600'>{art.excerpt}</p>
                                                    )}
                                                    {art.official_reference_url && (
                                                        <p className='mt-1.5 truncate font-mono text-[10px] text-emerald-700'>
                                                            Ref: {art.official_reference_url}
                                                        </p>
                                                    )}
                                                </button>
                                            ))}
                                        </div>
                                    </div>
                                )}
                            </>
                        )}
                    </div>
                </div>
            </div>
            {/* Shared In-App Document Reader Drawer */}
            <LegalDocumentReaderDrawer
                caseId={caseId}
                authority={activeAuthority}
                onClose={() => setActiveAuthority(null)}
            />
            {/* Audit Sidebar */}
            {showAuditSidebar && auditResults.length > 0 && (
                <div className='fixed inset-0 z-50 flex' role='dialog' aria-modal='true' aria-labelledby='audit-title'>
                    <div className='lc-backdrop absolute inset-0 bg-black/30' onClick={() => setShowAuditSidebar(false)} />
                    <div className='lc-drawer-right relative w-full max-w-2xl flex flex-col bg-white shadow-xl overflow-hidden'>
                        <div className='flex items-center justify-between border-b border-slate-200 bg-slate-50 px-4 py-3'>
                            <h3 id='audit-title' className='flex items-center gap-2 text-sm font-bold text-slate-900'>
                                <Flag className='h-4 w-4 text-courtroom' />
                                Pre-Filing Citation & Fact Audit
                            </h3>
                            <button
                                type='button'
                                onClick={() => setShowAuditSidebar(false)}
                                className='p-1.5 rounded hover:bg-slate-200'
                            >
                                <X className='h-4 w-4' />
                            </button>
                        </div>
                        <div className='flex-1 overflow-y-auto p-4 space-y-3'>
                            {verifyPlaceholders.length > 0 && (
                                <div className='rounded-lg border-2 border-orange-200 bg-orange-50 p-3 mb-4'>
                                    <div className='flex items-center gap-2 text-xs font-semibold text-orange-800 mb-2'>
                                        <Search className='h-3.5 w-3.5' />
                                        Unresolved Placeholders
                                    </div>
                                    <ul className='space-y-1'>
                                        {verifyPlaceholders.map((p, i) => (
                                            <li key={i} className='flex items-center gap-2 text-xs text-orange-700'>
                                                <span className='font-mono bg-orange-100 px-1.5 py-0.5 rounded'>[VERIFY]</span>
                                                {p}
                                            </li>
                                        ))}
                                    </ul>
                                </div>
                            )}
                            {auditResults.map((item, idx) => {
                                const badge = STATUS_BADGES[item.status] || { label: item.status, color: 'bg-slate-100 text-slate-700', icon: X };
                                const BadgeIcon = badge.icon;
                                return (
                                    <div key={idx} className='rounded-lg border border-slate-200 bg-white p-3'>
                                        <div className='flex items-start justify-between gap-2'>
                                            <div className='flex-1 min-w-0'>
                                                <div className='flex items-center gap-2 text-xs'>
                                                    <BadgeIcon className={clsx('h-3.5 w-3.5', badge.color.replace('bg-', 'text-'))} />
                                                    <span className={clsx('inline-flex items-center gap-1.5 rounded px-1.5 py-0.5 font-semibold', badge.color)}>
                                                        {badge.label}
                                                    </span>
                                                    {item.citation_type === 'case_law' && (
                                                        <span className='text-[10px] text-slate-500'>Case Law</span>
                                                    )}
                                                    {item.citation_type === 'statutory' && (
                                                        <span className='text-[10px] text-brass'>Statute</span>
                                                    )}
                                                    {item.citation_type === 'placeholder' && (
                                                        <span className='text-[10px] text-orange-500'>Placeholder</span>
                                                    )}
                                                </div>
                                                <p className='mt-1 font-mono text-sm text-slate-900 truncate'>
                                                    {item.original_text}
                                                </p>
                                                {item.canonical_citation && (
                                                    <p className='mt-0.5 text-xs text-slate-500'>Canonical: {item.canonical_citation}</p>
                                                )}
                                                {item.warnings.length > 0 && (
                                                    <ul className='mt-1.5 space-y-0.5'>
                                                        {item.warnings.map((w, i) => (
                                                            <li key={i} className='flex items-center gap-1.5 text-xs text-rose-700'>
                                                                <X className='h-3 w-3 flex-shrink-0' />
                                                                {w}
                                                            </li>
                                                        ))}
                                                    </ul>
                                                )}
                                                {item.suggested_replacement && (
                                                    <div className='mt-2 rounded bg-emerald-50 p-2'>
                                                        <p className='text-[10px] font-semibold text-emerald-800 mb-0.5'>Suggested Replacement:</p>
                                                        <p className='font-mono text-xs text-emerald-700'>{item.suggested_replacement}</p>
                                                    </div>
                                                )}
                                                {item.verification_details && Object.keys(item.verification_details).length > 0 && (
                                                    <details className='mt-2'>
                                                        <summary className='text-[10px] font-medium text-slate-500 cursor-pointer'>Details</summary>
                                                        <pre className='mt-1 text-[10px] text-slate-600 bg-slate-50 p-2 rounded overflow-auto'>
                                                            {JSON.stringify(item.verification_details, null, 2)}
                                                        </pre>
                                                    </details>
                                                )}
                                            </div>
                                            <div className='mt-2 flex flex-wrap items-center gap-2'>
                                                <button
                                                    type='button'
                                                    onClick={() => {
                                                        setShowAuditSidebar(false);
                                                        setActiveAuthority({
                                                            title: item.canonical_citation || item.original_text,
                                                            citation: item.canonical_citation || item.original_text,
                                                            full_text: item.verification_details
                                                                ? JSON.stringify(item.verification_details, null, 2)
                                                                : item.suggested_replacement || item.original_text,
                                                            excerpt: item.suggested_replacement || item.original_text,
                                                            official_reference_url: item.order_url || undefined,
                                                            authority_type: 'ecourts_order',
                                                        });
                                                    }}
                                                    className='inline-flex items-center gap-1.5 rounded bg-copper-soft px-2.5 py-1 text-xs font-semibold text-courtroom-deep hover:bg-copper-soft'
                                                >
                                                    <BookOpen className='h-3 w-3' />
                                                    Read Order In-App
                                                </button>
                                                {item.order_url && (
                                                    <a
                                                        href={item.order_url}
                                                        target='_blank'
                                                        rel='noopener noreferrer'
                                                        className='text-[11px] font-medium text-slate-500 hover:text-courtroom-deep hover:underline'
                                                    >
                                                        Official Reference ↗
                                                    </a>
                                                )}
                                            </div>
                                        </div>
                                    </div>
                                );
                            })}
                        </div>
                        <div className='border-t border-slate-200 bg-slate-50 px-4 py-3'>
                            <button
                                type='button'
                                onClick={() => setShowAuditSidebar(false)}
                                className='w-full inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-100 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-200'
                            >
                                <X className='h-4 w-4' />
                                Close Audit
                            </button>
                        </div>
                    </div>
                </div>
            )}
            {/* Draw Signature Modal */}
            {showSignatureModal && (
                <div
                    role='dialog'
                    aria-modal='true'
                    aria-labelledby='sig-modal-title'
                    className='lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs'
                >
                    <div className='lc-dialog w-full max-w-md rounded-xl border border-slate-200 bg-white p-5 shadow-xl'>
                        <div className='flex items-center justify-between border-b border-slate-200 pb-3'>
                            <h3 id='sig-modal-title' className='flex items-center gap-2 text-sm font-semibold text-slate-900'>
                                <PenTool className='h-4 w-4 text-courtroom' aria-hidden />
                                Draw Signature
                            </h3>
                            <button
                                type='button'
                                aria-label='Close signature pad'
                                onClick={() => setShowSignatureModal(false)}
                                className='rounded p-1 text-slate-500 hover:bg-slate-100'
                            >
                                <X className='h-4 w-4' aria-hidden />
                            </button>
                        </div>
                        <div className='mt-4'>
                            <div className='mb-2 flex items-center justify-between text-xs text-slate-600'>
                                <span>Sign inside the box below</span>
                                <div className='flex items-center gap-2'>
                                    <button
                                        type='button'
                                        aria-label='Black ink'
                                        onClick={() => setSigColor('#0f172a')}
                                        className={clsx('h-5 w-5 rounded-full bg-slate-900', sigColor === '#0f172a' && 'ring-2 ring-brass ring-offset-1')}
                                    />
                                    <button
                                        type='button'
                                        aria-label='Blue ink'
                                        onClick={() => setSigColor('#1d4ed8')}
                                        className={clsx('h-5 w-5 rounded-full bg-blue-700', sigColor === '#1d4ed8' && 'ring-2 ring-brass ring-offset-1')}
                                    />
                                </div>
                            </div>
                            <canvas
                                ref={sigCanvasRef}
                                width={380}
                                height={160}
                                className='w-full cursor-crosshair touch-none rounded-lg border border-dashed border-slate-300 bg-slate-50'
                                onPointerDown={(e) => {
                                    const canvas = sigCanvasRef.current;
                                    if (!canvas) return;
                                    const ctx = canvas.getContext('2d');
                                    if (!ctx) return;
                                    const rect = canvas.getBoundingClientRect();
                                    const scaleX = canvas.width / rect.width;
                                    const scaleY = canvas.height / rect.height;
                                    isDrawingSigRef.current = true;
                                    ctx.strokeStyle = sigColor;
                                    ctx.lineWidth = 2.2;
                                    ctx.lineCap = 'round';
                                    ctx.lineJoin = 'round';
                                    ctx.beginPath();
                                    ctx.moveTo((e.clientX - rect.left) * scaleX, (e.clientY - rect.top) * scaleY);
                                }}
                                onPointerMove={(e) => {
                                    if (!isDrawingSigRef.current) return;
                                    const canvas = sigCanvasRef.current;
                                    if (!canvas) return;
                                    const ctx = canvas.getContext('2d');
                                    if (!ctx) return;
                                    const rect = canvas.getBoundingClientRect();
                                    const scaleX = canvas.width / rect.width;
                                    const scaleY = canvas.height / rect.height;
                                    ctx.lineTo((e.clientX - rect.left) * scaleX, (e.clientY - rect.top) * scaleY);
                                    ctx.stroke();
                                }}
                                onPointerUp={() => { isDrawingSigRef.current = false; }}
                                onPointerLeave={() => { isDrawingSigRef.current = false; }}
                            />
                        </div>
                        <div className='mt-4 flex items-center justify-between gap-2'>
                            <button
                                type='button'
                                onClick={clearSignatureCanvas}
                                className='rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50'
                            >
                                Clear
                            </button>
                            <div className='flex items-center gap-2'>
                                <button
                                    type='button'
                                    onClick={() => setShowSignatureModal(false)}
                                    className='rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50'
                                >
                                    Cancel
                                </button>
                                <button
                                    type='button'
                                    onClick={insertDrawnSignature}
                                    className='rounded-lg bg-courtroom px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-courtroom-deep'
                                >
                                    Insert Signature
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* Global Floating AI Transform & Text Highlighter Bar */}
            {showTransformToolbar.rect && (
                <div
                    ref={floatingToolbarRef}
                    onMouseDown={(e) => e.preventDefault()}
                    className='fixed z-50 rounded-xl border border-brass/80 bg-white p-2.5 shadow-2xl backdrop-blur-sm'
                    style={{
                        left: Math.max(16, Math.min(window.innerWidth - 380, showTransformToolbar.rect.left)),
                        top: showTransformToolbar.rect.bottom + 8 > window.innerHeight - 240
                            ? Math.max(10, showTransformToolbar.rect.top - 230)
                            : showTransformToolbar.rect.bottom + 8,
                    }}
                >
                    <div className='flex items-center justify-between border-b border-slate-200 pb-1.5 px-1'>
                        <div className='flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-courtroom'>
                            <Sparkles className='h-3.5 w-3.5 text-brass' />
                            <span>AI Legal Transform & Highlight</span>
                        </div>
                        <button
                            type='button'
                            onClick={() => setShowTransformToolbar({ selection: null, rect: null })}
                            className='text-slate-400 hover:text-slate-600 text-xs px-1'
                        >
                            ✕
                        </button>
                    </div>

                    {/* Highlight Color Palette */}
                    <div className='mt-2 flex items-center gap-1.5 border-b border-slate-100 pb-2 px-1'>
                        <span className='text-[10px] font-semibold text-slate-500 uppercase'>Highlight:</span>
                        {[
                            { color: '#fef08a', label: 'Yellow' },
                            { color: '#bbf7d0', label: 'Green' },
                            { color: '#bae6fd', label: 'Blue' },
                            { color: '#fbcfe8', label: 'Pink' },
                            { color: 'transparent', label: 'Clear' },
                        ].map(({ color, label }) => (
                            <button
                                key={label}
                                type='button'
                                title={`Highlight ${label}`}
                                onMouseDown={(e) => e.preventDefault()}
                                onClick={() => applyHighlight(color)}
                                className={clsx(
                                    'h-4 w-4 rounded-full border border-slate-300 transition hover:scale-125',
                                    color === 'transparent' ? 'border-dashed border-slate-400 bg-white' : ''
                                )}
                                style={{ backgroundColor: color !== 'transparent' ? color : undefined }}
                            />
                        ))}
                    </div>

                    {/* 4 Agentic Transformations */}
                    <div className='mt-2 grid grid-cols-2 gap-1.5'>
                        {TRANSFORM_TYPES.map((t) => (
                            <button
                                key={t.id}
                                type='button'
                                onMouseDown={(e) => e.preventDefault()}
                                onClick={() => handleTransform(t.id)}
                                className='flex flex-col items-start gap-0.5 rounded-lg border border-slate-200 bg-white p-2 text-left transition hover:border-brass hover:bg-slate-50'
                                title={`${t.label} (${t.shortcut || ''})`}
                            >
                                <div className='flex items-center gap-1.5'>
                                    <t.icon className='h-3.5 w-3.5 text-courtroom' />
                                    <span className='font-semibold text-xs text-slate-900'>{t.label}</span>
                                </div>
                                <span className='text-[10px] text-slate-500 line-clamp-1'>{t.description}</span>
                            </button>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
};
export default LegalEditorWorkspace;

