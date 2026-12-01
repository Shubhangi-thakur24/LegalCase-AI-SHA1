import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BookOpen, BookmarkPlus, Check, Copy, ExternalLink, FileText, FolderPlus, History, Scale, Search, Sparkles, X } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { casesApi } from "@/api/cases";
import { researchApi, type LiveLegalSearchResult } from "@/api/research";
import { addDocumentToCase, resolveLegalDocumentUrl, saveDocumentToLegalLibrary } from "@/api/library";
import { IntegratedLegalReaderModal, type ReaderInitialTab } from "@/components/research/IntegratedLegalReaderModal";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { searchApi, type SearchMode, type SearchResponse, type SearchResultSource } from "@/api/search";
import { useResource } from "@/hooks/useResource";
import { cn } from "@/utils/cn";
import { formatDate } from "@/utils/format";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { SelectField } from "@/components/ui/Fields";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { Pill, LanguageBadge } from "@/components/legal/Badges";

function renderInlineBold(text: string) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, idx) =>
    part.startsWith("**") && part.endsWith("**")
      ? <strong key={idx} className="font-semibold text-ink">{part.slice(2, -2)}</strong>
      : <span key={idx}>{part}</span>
  );
}

function FormattedLegalAnswer({
  title,
  subtitle,
  answer,
  evidenceFound,
}: {
  title: string;
  subtitle?: string;
  answer: string;
  evidenceFound?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  const blocks = answer.split(/\n{2,}/).map((b) => b.trim()).filter(Boolean);

  const copyAnswer = () => {
    void navigator.clipboard?.writeText(answer).then(() => {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    });
  };

  return (
    <section className="rounded-[4px] border border-brass/35 bg-gradient-to-br from-ivory via-paper to-ivory/70 p-5 sm:p-6 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-full border border-brass/35 bg-brass/10 text-brass">
            <Sparkles className="h-4 w-4" aria-hidden />
          </span>
          <div>
            <p className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-brass">{title}</p>
            {subtitle && <p className="text-[11.5px] text-muted">{subtitle}</p>}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {evidenceFound !== undefined && (
            <Pill tone={evidenceFound ? "brass" : "neutral"}>
              {evidenceFound ? "Evidence grounded" : "Limited evidence"}
            </Pill>
          )}
          <button
            type="button"
            onClick={copyAnswer}
            className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-2.5 py-1 text-[11.5px] font-medium text-ink/80 transition hover:border-brass/50 hover:text-ink"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-brass" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
            {copied ? "Copied" : "Copy"}
          </button>
        </div>
      </div>

      <div className="mt-4 space-y-3.5 font-serif text-[15.5px] leading-[1.75] text-ink/95">
        {blocks.map((block, index) => {
          const lines = block.split("\n").map((l) => l.trim()).filter(Boolean);
          const isList = lines.length > 0 && lines.every((l) => /^([-*•]|\d+[.)])\s+/.test(l));
          if (isList) {
            return (
              <ul key={index} className="space-y-2 pl-1">
                {lines.map((line, li) => (
                  <li key={li} className="flex items-start gap-2.5">
                    <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-brass" aria-hidden />
                    <span>{renderInlineBold(line.replace(/^([-*•]|\d+[.)])\s+/, ""))}</span>
                  </li>
                ))}
              </ul>
            );
          }
          if (lines.length === 1 && /^#{1,3}\s+/.test(lines[0])) {
            return (
              <h3 key={index} className="pt-1 font-sans text-[12px] font-semibold uppercase tracking-[0.14em] text-walnut">
                {lines[0].replace(/^#{1,3}\s+/, "")}
              </h3>
            );
          }
          return (
            <p key={index} className="whitespace-pre-line">
              {renderInlineBold(block)}
            </p>
          );
        })}
      </div>

      {evidenceFound === false && (
        <p className="mt-4 rounded border border-amber-200/80 bg-amber-50/70 px-3 py-2 text-[12px] italic text-amber-900">
          No supporting evidence was found for this question in the case&apos;s documents.
        </p>
      )}
    </section>
  );
}

interface CaseSummary {
  id: string;
  title: string;
}

const MODES: Array<{
  value: SearchMode;
  label: string;
  description: string;
  placeholder: string;
  icon: React.ElementType;
}> = [
  {
    value: "ai",
    label: "AI Search",
    description: "Concept-based retrieval with a grounded answer and citations.",
    placeholder: "Describe the legal issue, principle, or judgment you want to find\u2026",
    icon: Sparkles,
  },
  {
    value: "keyword",
    label: "Keyword Search",
    description: "Exact phrase and lexical match over indexed document text.",
    placeholder: "Search case names, legal phrases, keywords, or Boolean expressions\u2026",
    icon: Search,
  },
  {
    value: "advanced",
    label: "Advanced Legal Search",
    description: "Filter by case and document metadata: court, type, date, language.",
    placeholder: "Enter keywords, then refine with the metadata filters below\u2026",
    icon: Sparkles,
  },
  {
    value: "citation",
    label: "Citation Search",
    description: "Find documents by complete or partial citation (text-pattern match).",
    placeholder: 'Enter a citation such as "AIR 2017 SC 123"\u2026',
    icon: Sparkles,
  },
  {
    value: "act_section",
    label: "Act & Section Search",
    description: "Find statutory provisions referenced in indexed text.",
    placeholder: 'Enter a provision such as "Section 420 IPC"\u2026',
    icon: Sparkles,
  },
];

const POPULAR_LEGAL_RECOMMENDATIONS = [
  { title: "Section 482 CrPC / BNSS § 528 Inherent Powers", subtitle: "Quashing Guidelines & FIR Maintainability", category: "Statute", query: "Section 482 CrPC quashing FIR Bhajan Lal principles" },
  { title: "State of Haryana v. Bhajan Lal (1992)", subtitle: "Supreme Court 7 Categorical Exceptions", category: "Precedent", query: "Bhajan Lal guidelines quashing criminal proceedings" },
  { title: "Arnesh Kumar v. State of Bihar (2014)", subtitle: "Notice under Section 41A CrPC safeguards", category: "Precedent", query: "Arnesh Kumar arrest guidelines Section 41A notice" },
  { title: "Section 438 CrPC / BNSS § 482 Anticipatory Bail", subtitle: "Pre-arrest Bail Standards & Conditions", category: "Statute", query: "Anticipatory bail delay in lodging FIR maintainability" },
  { title: "Section 138 Negotiable Instruments Act", subtitle: "Dishonour of Cheques & 15-Day Demand Notice", category: "Statute", query: "Section 138 NI Act 15 days statutory demand notice" },
  { title: "Lalita Kumari v. Govt. of U.P. (2014)", subtitle: "Mandatory Registration of FIR for Cognizable Offenses", category: "Precedent", query: "Lalita Kumari mandatory registration FIR cognizable" },
  { title: "Section 63 Bharatiya Sakshya Adhiniyam (BSA 2023)", subtitle: "Electronic Records Admissibility Certificate (former 65B)", category: "New Law", query: "Section 63 BSA electronic records certificate former 65B" },
  { title: "Article 226 Constitution of India", subtitle: "High Court Prerogative Writ Jurisdiction", category: "Constitution", query: "Article 226 writ petition against arbitrary recovery" },
  { title: "D.K. Basu v. State of West Bengal (1997)", subtitle: "Arrest Memo & Custodial Protections", category: "Precedent", query: "D.K. Basu guidelines arrest memo and medical exam" },
  { title: "Bharatiya Nyaya Sanhita (BNS 2023) Crosswalk", subtitle: "IPC 420/302 to BNS 318/103 Concordance", category: "New Law", query: "IPC to BNS section conversion crosswalk table" },
];

function Highlight({ text, terms }: { text: string; terms: string[] }) {
  const matches = [...new Set(terms.filter(Boolean))].sort((a, b) => b.length - a.length);
  if (!matches.length) return <span>{text}</span>;
  const escape = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const parts = text.split(new RegExp("(" + matches.map(escape).join("|") + ")", "gi"));
  return <span>{parts.map((part, index) =>
    matches.some((term) => term.toLocaleLowerCase() === part.toLocaleLowerCase())
      ? <mark key={index}>{part}</mark>
      : part
  )}</span>;
}

export default function LegalResearchWorkspacePage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { activeCaseId, setActiveMatter } = useActiveMatter();
  const caseIdParam = params.get("caseId");
  const queryParam = params.get("q") ?? "";
  const [draftCaseId, setDraftCaseId] = useState(caseIdParam ?? activeCaseId ?? "");
  const [mode] = useState<SearchMode>((params.get("mode") as SearchMode) ?? "ai");
  const [draftQuery, setDraftQuery] = useState(queryParam);
  const [submittedQuery, setSubmittedQuery] = useState(queryParam.trim());
  const [language, setLanguage] = useState(params.get("language") ?? "en");
  const [page, setPage] = useState(Number(params.get("page")) || 1);
  const [isSearchFocused, setIsSearchFocused] = useState(false);
  const [recentSearches, setRecentSearches] = useState<Array<{ query: string; time: string; mode?: string }>>([]);
  const [sourceFilter, setSourceFilter] = useState<"all" | "supreme_court" | "high_court" | "bare_act" | "judgment">("all");
  const [readerDocId, setReaderDocId] = useState<string | null>(null);
  const [readerTab, setReaderTab] = useState<ReaderInitialTab>("document");
  const [resolvingUrl, setResolvingUrl] = useState<string | null>(null);
  const [savedDocIds, setSavedDocIds] = useState<Record<string, boolean>>({});
  const [addedCaseDocIds, setAddedCaseDocIds] = useState<Record<string, boolean>>({});
  const [addingCaseDocId, setAddingCaseDocId] = useState<string | null>(null);
  const [resolvedOverrides, setResolvedOverrides] = useState<Record<string, Partial<LiveLegalSearchResult>>>({});

  const [advancedFilters, setAdvancedFilters] = useState<Record<string, string>>({});

  useEffect(() => {
    setDraftQuery(queryParam);
    setSubmittedQuery(queryParam.trim());
  }, [queryParam]);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(`legal_research_history_${draftCaseId || "global"}`);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) setRecentSearches(parsed.slice(0, 6));
      }
    } catch {}
  }, [draftCaseId]);

  const saveRecentSearch = (q: string) => {
    const trimmed = q.trim();
    if (!trimmed) return;
    setRecentSearches((prev) => {
      const next = [
        { query: trimmed, time: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }), mode },
        ...prev.filter((p) => p.query !== trimmed),
      ].slice(0, 8);
      try {
        localStorage.setItem(`legal_research_history_${draftCaseId || "global"}`, JSON.stringify(next));
      } catch {}
      return next;
    });
  };

  useEffect(() => {
    const selectedCaseId = caseIdParam ?? activeCaseId ?? "";
    setDraftCaseId(selectedCaseId);
    if (caseIdParam) setActiveMatter(caseIdParam);
  }, [activeCaseId, caseIdParam, setActiveMatter]);

  const cases = useResource<{ items: CaseSummary[]; total: number; page: number; pageSize: number }>(
    (signal) => casesApi.list({ pageSize: 100, signal }),
    [],
    { subject: "your cases", revalidateOnFocus: false }
  );
  const caseList: CaseSummary[] = cases.status === "success" ? cases.data.items : [];

  const search = useResource<SearchResponse>(
    (signal) =>
      searchApi.search(draftCaseId, {
        mode,
        query: submittedQuery,
        language,
        top_k: 10,
        case_id: draftCaseId,
        filters: mode === "advanced" ? Object.fromEntries(
          Object.entries(advancedFilters).filter(([, v]) => v.trim())
        ) : undefined,
      }, signal),
    [draftCaseId, submittedQuery, mode, language, JSON.stringify(advancedFilters)],
    {
      enabled: !!draftCaseId && !!submittedQuery && submittedQuery === draftQuery.trim(),
      subject: "legal documents",
    }
  );
  const publicSearch = useResource(
    (signal) => researchApi.searchLive(submittedQuery, draftCaseId || undefined, signal),
    [submittedQuery, draftCaseId],
    {
      enabled: !!submittedQuery && submittedQuery === draftQuery.trim(),
      subject: "public legal sources",
      revalidateOnFocus: false,
    }
  );

  const ready = search.status === "success" || search.status === "error";
  const results: SearchResponse | null =
    search.status === "success" ? search.data : null;
  const error = search.status === "error" ? search.error : null;
  const resultsAnchorRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!submittedQuery) return;
    if (search.status === "success" || publicSearch.status === "success") {
      resultsAnchorRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [submittedQuery, search.status, publicSearch.status]);

  const canSearch = Boolean(draftQuery.trim() && search.status !== "loading" && publicSearch.status !== "loading");

  const runSearchQuery = (rawQuery: string) => {
    const query = rawQuery.trim();
    if (!query) return;
    setDraftQuery(query);
    setIsSearchFocused(false);
    saveRecentSearch(query);
    setPage(1);
    setSubmittedQuery(query);
    const next = new URLSearchParams(params);
    next.set("q", query);
    if (draftCaseId) {
      next.set("caseId", draftCaseId);
      next.set("mode", mode);
      next.set("language", language);
    } else {
      next.delete("caseId");
      next.delete("mode");
      next.delete("language");
    }
    next.delete("page");
    setParams(next);
  };

  const goToDocument = (documentId: string, caseIdValue: string) => {
    navigate(`/cases/${encodeURIComponent(caseIdValue)}/documents/${encodeURIComponent(documentId)}`);
  };

  const openDoc = (result: SearchResultSource) => {
    if (result.case_id && result.document_id) {
      goToDocument(result.document_id, result.case_id);
    }
  };

  const modeConfig = MODES.find((m) => m.value === mode)!;

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    runSearchQuery(draftQuery);
  };

  const highlightTerms = useMemo(
    () => (results?.results ?? []).flatMap((r) => r.match_terms ?? []),
    [results]
  );

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Legal research"
        title="Search legal documents"
        description="Search live legal sources and, when a case is selected, search its authorized documents. Results link back to their source."
        meta={
          <span className="text-[12px] text-muted">
            English · हिन्दी (Hindi) · Hinglish
          </span>
        }
      />

      {/* Case scope */}
      <section className={cn("mt-6 paper-sheet p-4 sm:p-5", !submittedQuery && "mx-auto max-w-3xl")}>
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="min-w-0 flex-1">
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">Search within this case</p>
            <SelectField
              id="research-case-select"
              name="research-case-select"
              labelHidden
              label="Case"
              value={draftCaseId}
              onChange={(event) => {
                const selected = event.target.value;
                setDraftCaseId(selected);
                setActiveMatter(selected || null);
                const next = new URLSearchParams(params);
                if (selected) next.set("caseId", selected);
                else next.delete("caseId");
                setParams(next);
              }}
              options={[
                { value: "", label: "\u2014 select a case \u2014" },
                ...caseList.map((c: CaseSummary) => ({ value: c.id, label: c.title })),
              ]}
              disabled={cases.status === "loading"}
            />
            {cases.status === "error" && (
              <p className="mt-2 text-[11.5px] text-red-700">Unable to load your cases.</p>
            )}
            {!draftCaseId && (
              <p className="mt-2 text-[11.5px] text-muted">
                Select a case to search within its authorized documents.
              </p>
            )}
          </div>
          <div className="flex items-end gap-2">
            <LanguageBadge language={language} />
            <select
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              className="border border-line bg-paper px-3 py-1.5 text-[12px] rounded"
            >
              <option value="en">English</option>
              <option value="hi">हिन्दी</option>
              <option value="mixed">Hinglish</option>
            </select>
          </div>
        </div>
      </section>

      <>
          {/* Search form — centered initially, sticky top once searching */}
          <form
            role="search"
            onSubmit={handleSubmit}
            className={cn(
              "transition-all duration-200",
              submittedQuery
                ? "sticky top-0 z-20 -mx-4 mt-4 border-y border-line bg-ivory/95 px-4 py-3 shadow-sm backdrop-blur-md sm:-mx-6 sm:px-6"
                : "mx-auto mt-6 max-w-3xl paper-sheet p-5 sm:p-6"
            )}
          >
            <div className="mt-3 flex items-center gap-3 border border-line bg-paper px-4 py-1 transition-colors focus-within:border-navy">
              <Search className="h-4 w-4 shrink-0 text-muted" aria-hidden />
              <input
                type="search"
                maxLength={4000}
                aria-label={modeConfig.label}
                value={draftQuery}
                onFocus={() => setIsSearchFocused(true)}
                onBlur={() => setTimeout(() => setIsSearchFocused(false), 200)}
                onChange={(event) => setDraftQuery(event.target.value)}
                placeholder={modeConfig.placeholder}
                className="h-12 w-full bg-transparent font-serif text-[17px] text-ink outline-none placeholder:italic placeholder:text-muted/70"
              />
              {draftQuery.trim() && (
                <button
                  type="button"
                  onClick={() => setDraftQuery("")}
                  className="p-1 text-muted hover:text-ink"
                  aria-label="Clear input"
                >
                  ×
                </button>
              )}
            </div>

            {/* Google-Style Dropdown: Recent Searches (Photo 4) & Recommendations (Photo 5) */}
            {isSearchFocused && (
              <div
                className="mt-1 overflow-hidden rounded-xl border border-line bg-white/95 p-1.5 text-ink shadow-2xl backdrop-blur-md"
                onMouseDown={(e) => e.preventDefault()}
              >
                {!draftQuery.trim() ? (
                  /* Photo 4 Style: Pure Recent Searches when search bar is empty */
                  <div>
                    <div className="flex items-center justify-between px-3 py-1.5 border-b border-line/60">
                      <div className="flex items-center gap-2 text-muted">
                        <History className="h-3.5 w-3.5 text-brass" />
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-ink/70">
                          Recent Searches
                        </span>
                      </div>
                      {recentSearches.length > 0 && (
                        <span className="text-[10px] text-muted">Click to re-run research</span>
                      )}
                    </div>

                    {recentSearches.length > 0 ? (
                      <div className="py-1 space-y-0.5">
                        {recentSearches.map((item, idx) => (
                          <button
                            key={idx}
                            type="button"
                            onClick={() => {
                              setDraftQuery(item.query);
                              setIsSearchFocused(false);
                              saveRecentSearch(item.query);
                              const next = new URLSearchParams(params);
                              next.set("caseId", draftCaseId);
                              next.set("q", item.query);
                              setParams(next);
                            }}
                            className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs text-ink transition hover:bg-ivory hover:text-navy"
                          >
                            <div className="flex items-center gap-3">
                              <History className="h-4 w-4 text-muted/70 shrink-0" />
                              <span className="font-serif font-medium">{item.query}</span>
                              {item.mode && (
                                <span className="rounded bg-line/60 px-1.5 py-0.2 text-[9px] uppercase text-muted">
                                  {item.mode}
                                </span>
                              )}
                            </div>
                            <span className="text-[10.5px] text-muted tabular-nums">{item.time}</span>
                          </button>
                        ))}
                      </div>
                    ) : (
                      <div className="py-3 px-2 text-center text-xs text-muted">
                        <p className="italic mb-2">No past searches in this case yet. Suggested topics:</p>
                        <div className="flex flex-wrap justify-center gap-1.5">
                          {POPULAR_LEGAL_RECOMMENDATIONS.slice(0, 4).map((r, i) => (
                            <button
                              key={i}
                              type="button"
                              onClick={() => runSearchQuery(r.query)}
                              className="rounded border border-line bg-ivory px-2.5 py-1 text-[11px] font-medium text-ink transition hover:border-brass hover:text-navy"
                            >
                              {r.title}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  /* Photo 5 Style: Live Autocomplete, Matching Recents & Legal Entity Recommendations */
                  <div className="space-y-0.5">
                    {/* Primary Direct Query */}
                    <button
                      type="button"
                      onClick={() => runSearchQuery(draftQuery)}
                      className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-xs font-semibold text-ink transition hover:bg-ivory"
                    >
                      <Search className="h-4 w-4 text-brass shrink-0" />
                      <span>{draftQuery}</span>
                      <span className="text-[10.5px] text-muted font-normal">— Legal Search</span>
                    </button>

                    {/* Matching Recent Searches */}
                    {recentSearches
                      .filter(
                        (s) =>
                          s.query.toLowerCase().includes(draftQuery.toLowerCase()) &&
                          s.query.toLowerCase() !== draftQuery.toLowerCase().trim()
                      )
                      .slice(0, 3)
                      .map((item, idx) => (
                        <button
                          key={`rec-${idx}`}
                          type="button"
                          onClick={() => runSearchQuery(item.query)}
                          className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs text-ink transition hover:bg-ivory"
                        >
                          <div className="flex items-center gap-3">
                            <History className="h-4 w-4 text-muted shrink-0" />
                            <span>{item.query}</span>
                          </div>
                          <span className="text-[10px] text-muted">Recent search</span>
                        </button>
                      ))}

                    {/* Recommended Statutes & Landmark Precedents */}
                    {POPULAR_LEGAL_RECOMMENDATIONS.filter(
                      (r) =>
                        r.title.toLowerCase().includes(draftQuery.toLowerCase()) ||
                        r.query.toLowerCase().includes(draftQuery.toLowerCase()) ||
                        r.subtitle.toLowerCase().includes(draftQuery.toLowerCase())
                    )
                      .slice(0, 5)
                      .map((r, idx) => (
                        <button
                          key={`lib-${idx}`}
                          type="button"
                          onClick={() => runSearchQuery(r.query)}
                          className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs transition hover:bg-ivory/80"
                        >
                          <div className="flex items-start gap-3">
                            <Scale className="h-4 w-4 text-courtroom shrink-0 mt-0.5" />
                            <div>
                              <div className="font-semibold text-ink">{r.title}</div>
                              <div className="text-[10.5px] text-muted">{r.subtitle}</div>
                            </div>
                          </div>
                          <span className="rounded bg-ivory border border-line px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider text-brass shrink-0 ml-2">
                            {r.category}
                          </span>
                        </button>
                      ))}
                  </div>
                )}
              </div>
            )}

            <div className="mt-3 flex items-center justify-between gap-3 flex-wrap">
              <p className="text-[11.5px] text-muted">
                {draftQuery.length} characters · {modeConfig.label}
              </p>
              <div className="flex items-center gap-2">
                {(search.status === "loading" || publicSearch.status === "loading") && (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setSubmittedQuery("");
                      const next = new URLSearchParams(params);
                      next.delete("q");
                      setParams(next);
                    }}
                  >
                    Cancel
                  </Button>
                )}
                <Button
                  type="submit"
                  size="sm"
                  disabled={!draftQuery.trim() || !canSearch}
                  loading={search.status === "loading" || publicSearch.status === "loading"}
                  leadingIcon={<Search className="h-3.5 w-3.5" aria-hidden />}
                >
                  Search
                </Button>
              </div>
            </div>
          </form>

          {/* Advanced filters (only for advanced mode) */}
          {mode === "advanced" && (
            <section className="mt-6 paper-sheet p-4 sm:p-5">
              <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-muted mb-3">Metadata filters</p>
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="col-span-3 sm:col-span-1">
                  <label className="text-[11.5px] text-muted block mb-1">Court</label>
                  <input
                    value={advancedFilters.court_name ?? ""}
                    onChange={(e) => setAdvancedFilters({ ...advancedFilters, court_name: e.target.value })}
                    placeholder="e.g. Supreme Court"
                    className="w-full border border-line bg-paper px-3 py-1.5 text-[13px] rounded"
                  />
                </div>
                <div className="col-span-3 sm:col-span-1">
                  <label className="text-[11.5px] text-muted block mb-1">Case type</label>
                  <input
                    value={advancedFilters.case_type ?? ""}
                    onChange={(e) => setAdvancedFilters({ ...advancedFilters, case_type: e.target.value })}
                    placeholder="e.g. Civil"
                    className="w-full border border-line bg-paper px-3 py-1.5 text-[13px] rounded"
                  />
                </div>
                <div className="col-span-3 sm:col-span-1">
                  <label className="text-[11.5px] text-muted block mb-1">Case number</label>
                  <input
                    value={advancedFilters.case_number ?? ""}
                    onChange={(e) => setAdvancedFilters({ ...advancedFilters, case_number: e.target.value })}
                    placeholder="e.g. 123/2023"
                    className="w-full border border-line bg-paper px-3 py-1.5 text-[13px] rounded"
                  />
                </div>
                <div className="col-span-3 sm:col-span-1">
                  <label className="text-[11.5px] text-muted block mb-1">Document type</label>
                  <input
                    value={advancedFilters.document_type ?? ""}
                    onChange={(e) => setAdvancedFilters({ ...advancedFilters, document_type: e.target.value })}
                    placeholder="e.g. Judgment"
                    className="w-full border border-line bg-paper px-3 py-1.5 text-[13px] rounded"
                  />
                </div>
                <div className="col-span-3 sm:col-span-1">
                  <label className="text-[11.5px] text-muted block mb-1">Language</label>
                  <input
                    value={advancedFilters.language ?? ""}
                    onChange={(e) => setAdvancedFilters({ ...advancedFilters, language: e.target.value })}
                    placeholder="en / hi"
                    className="w-full border border-line bg-paper px-3 py-1.5 text-[13px] rounded"
                  />
                </div>
                <div className="col-span-3 sm:col-span-1">
                  <label className="text-[11.5px] text-muted block mb-1">Filed from</label>
                  <input
                    type="date"
                    value={advancedFilters.filing_date_from ?? ""}
                    onChange={(e) => setAdvancedFilters({ ...advancedFilters, filing_date_from: e.target.value })}
                    className="w-full border border-line bg-paper px-3 py-1.5 text-[13px] rounded"
                  />
                </div>
                <div className="col-span-3 sm:col-span-1">
                  <label className="text-[11.5px] text-muted block mb-1">Filed to</label>
                  <input
                    type="date"
                    value={advancedFilters.filing_date_to ?? ""}
                    onChange={(e) => setAdvancedFilters({ ...advancedFilters, filing_date_to: e.target.value })}
                    className="w-full border border-line bg-paper px-3 py-1.5 text-[13px] rounded"
                  />
                </div>
              </div>
              <p className="mt-2 text-[11px] text-muted">
                Filters apply only to documents in the selected case.
              </p>
            </section>
          )}

          {/* Warnings / unsupported filters */}
          {ready && results && (results.warnings?.length ?? 0) > 0 && (
            <div className="mt-4 p-3 border border-amber-200 rounded bg-amber-50">
              <p className="text-[12px] text-amber-800">
                {(results.warnings ?? []).map((w, i) => (
                  <span key={String(i)}>{w}{i < (results.warnings?.length ?? 0) - 1 ? " " : ""}</span>
                ))}
              </p>
            </div>
          )}
          {ready && results && (results.unsupported_filters?.length ?? 0) > 0 && (
            <div className="mt-4 p-3 border border-line rounded bg-paper">
              <p className="text-[12px] text-muted">
                Ignored unsupported filters: {(results.unsupported_filters ?? []).join(", ")}.
              </p>
            </div>
          )}

          <div ref={resultsAnchorRef} className="scroll-mt-6" />
          {(submittedQuery || ready || publicSearch.status === "success") && (
            <div className="mt-6 flex items-center justify-between gap-3 border-b border-line pb-3">
              <p className="text-[11.5px] font-semibold uppercase tracking-[0.14em] text-muted">
                Research Results{submittedQuery ? ` · “${submittedQuery}”` : ""}
              </p>
              <button
                type="button"
                onClick={() => { setDraftQuery(""); setSubmittedQuery(""); }}
                className="inline-flex items-center gap-1 text-[12px] font-medium text-muted transition hover:text-ink"
              >
                <X className="h-3.5 w-3.5" aria-hidden />
                Clear results
              </button>
            </div>
          )}

          {/* AI answer panel */}
          {mode === "ai" && ready && results && results.retrieval && typeof results.retrieval.answer === "string" && (
            <div className="mt-6">
              <FormattedLegalAnswer
                title="AI Legal Analysis"
                subtitle="Synthesized from authorized case documents"
                answer={String(results.retrieval.answer)}
                evidenceFound={typeof results.retrieval.evidence_found === "boolean" ? results.retrieval.evidence_found : undefined}
              />
            </div>
          )}

          {/* Results */}
          <section className="mt-8">
            <ResourceBoundary
              resource={search as unknown as ReturnType<typeof useResource<SearchResponse>>}
              loadingLabel="Searching documents"
              idle={null}
              isEmpty={(data) => !data ? false : data.total === 0 && !error}
              empty={
                <EmptyState
                  title="No documents matched"
                  description={results ? `No results for “${draftQuery}” with the current mode and filters.` : ""}
                  action={
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => setDraftQuery("")}
                      disabled={!draftQuery.trim()}
                    >
                      Try another query
                    </Button>
                  }
                />
              }
            >
              {(data: SearchResponse | null) => {
                if (!data) return null;
                const items = data.results ?? [];
                return (
                  <>
                    <div className="flex items-center justify-between gap-3 mb-3">
                      <p className="text-[12px] text-muted">
                        {data.total} {data.total === 1 ? "document" : "documents"}
                        {` for “${draftQuery}”`}
                      </p>
                      <div className="flex items-center gap-2">
                        <label className="text-[11.5px] text-muted">Sort</label>
                        <select
                          value="relevance"
                          onChange={() => {}}
                          className="border border-line bg-paper px-3 py-1.5 text-[12px] rounded"
                          disabled
                        >
                          <option value="relevance">Relevance</option>
                          <option value="date">Decision date</option>
                          <option value="title">Title</option>
                        </select>
                      </div>
                    </div>
                    <ol className="divide-y divide-line space-y-5" aria-label="Search results">
                      {items.map((item: SearchResultSource) => (
                        <li key={item.id} className="group paper-sheet p-4 sm:p-5">
                          <div className="flex items-start gap-3">
                            <span className="pt-1 font-serif text-[13px] italic text-muted">
                              {String(item.rank ?? 0).padStart(2, "0")}
                            </span>
                            <div className="min-w-0 flex-1">
                              <div className="flex flex-wrap items-center gap-2 mb-1">
                                {item.document_type && <Pill tone="neutral">{item.document_type}</Pill>}
                                {item.language && <LanguageBadge language={item.language} />}
                                {item.retrieval_method && (
                                  <span className="text-[10px] font-semibold uppercase tracking-[0.12em] text-muted">
                                    {item.retrieval_method}
                                  </span>
                                )}
                              </div>
                              <h3 className="mt-0.5 font-serif text-[18px] leading-snug text-ink">
                                <button
                                  type="button"
                                  onClick={() => openDoc(item)}
                                  className="text-ink hover:text-brass underline offset-[0] hover:offset-[2px] transition-colors"
                                >
                                  {item.case_title || item.document_name || "Untitled document"}
                                </button>
                              </h3>
                              <p className="mt-1 text-[12px] text-muted">
                                {[item.court, item.judgment_date ? formatDate(item.judgment_date) : null, item.citation]
                                  .filter(Boolean)
                                  .join(" \u00b7 ")}
                              </p>
                              {item.excerpt && (
                                <p className={cn("mt-3 max-w-3xl font-serif text-[14.5px] italic leading-relaxed text-ink/85", item.language === "hi" && "font-devanagari not-italic")}>
                                  “<Highlight text={item.excerpt} terms={highlightTerms} />”
                                </p>
                              )}
                              {(item.match_terms?.length ?? 0) > 0 && (
                                <div className="mt-3 flex flex-wrap gap-1.5">
                                  {(item.match_terms ?? []).map((term: string) => (
                                    <span
                                      key={term}
                                      className="text-[11px] font-medium border border-line/40 bg-ivory/40 px-2 py-0.5 rounded text-muted"
                                    >
                                      {term}
                                    </span>
                                  ))}
                                  {item.relevance_explanation && (
                                    <span className="ml-2 text-[11px] italic text-muted">
                                      — {item.relevance_explanation}
                                    </span>
                                  )}
                                </div>
                              )}
                              <div className="mt-4 flex items-center gap-3">
                                <Button
                                  type="button"
                                  size="sm"
                                  onClick={() => openDoc(item)}
                                  leadingIcon={<ExternalLink className="h-3.5 w-3.5" aria-hidden />}
                                >
                                  Open document
                                </Button>
                                {item.page_number != null && (
                                  <span className="text-[11px] text-muted">
                                    p. {item.page_number}{item.paragraph_index != null ? ` \u00b7 ¶${item.paragraph_index}` : ""}
                                  </span>
                                )}
                              </div>
                            </div>
                          </div>
                        </li>
                      ))}
                    </ol>
                    {items.length > 0 && (
                      <div className="mt-6 flex items-center justify-between">
                        <button
                          type="button"
                          onClick={() => setPage((p) => Math.max(1, p - 1))}
                          disabled={page <= 1}
                          className="px-3 py-1.5 border border-line rounded text-[13px] disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                          Prev
                        </button>
                        <span className="text-[12px] text-muted">Page {page}</span>
                        <button
                          type="button"
                          onClick={() => setPage((p) => p + 1)}
                          className="px-3 py-1.5 border border-line rounded text-[13px]"
                        >
                          Next
                        </button>
                      </div>
                    )}
                  </>
                );
              }}
            </ResourceBoundary>
          </section>
        </>

      {publicSearch.status === "loading" && submittedQuery && (
        <div role="status" aria-live="polite" className="mt-6 space-y-4">
          <div className="paper-sheet p-4 sm:p-5">
            <p className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-brass">Live Research Progress</p>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              {[
                { label: "Authorized case index", done: !draftCaseId || search.status === "success" },
                { label: "Indian legal sources & citations", done: false },
                { label: "Grounded legal synthesis", done: false },
              ].map((stage) => (
                <div key={stage.label} className="flex items-center gap-2 rounded border border-line bg-paper px-3 py-2 text-[12px]">
                  <span className={cn("h-2 w-2 rounded-full", stage.done ? "bg-brass" : "animate-pulse bg-navy")} />
                  <span className={stage.done ? "text-ink font-medium" : "text-muted"}>{stage.label}</span>
                </div>
              ))}
            </div>
          </div>
          {[1, 2, 3].map((n) => (
            <div key={n} className="paper-sheet animate-pulse p-5 space-y-2.5">
              <div className="h-3 w-28 rounded bg-line/70" />
              <div className="h-5 w-3/4 rounded bg-line/80" />
              <div className="h-3.5 w-full rounded bg-line/50" />
            </div>
          ))}
        </div>
      )}
      {publicSearch.status === "error" && (
        <div role="alert" className="mt-8 rounded border border-danger/40 bg-danger-soft/40 p-4 text-sm text-danger">
          {publicSearch.error.detail}
          <button type="button" onClick={publicSearch.reload} className="ml-3 font-semibold underline">Retry</button>
        </div>
      )}
      {publicSearch.status === "success" && publicSearch.data && (
        <section className="mt-8 space-y-4" aria-label="Live public legal search results">
          {(publicSearch.data.warnings?.length ?? 0) > 0 && (
            <div role="status" className="rounded border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
              {(publicSearch.data.warnings ?? []).join(" ")}
            </div>
          )}
          {publicSearch.data.answer && (
            <FormattedLegalAnswer
              title="Grounded Legal Answer"
              subtitle="From retrieved public legal sources"
              answer={publicSearch.data.answer}
            />
          )}
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="font-serif text-2xl text-ink">Live legal sources</h2>
            <p className="text-sm text-muted">{publicSearch.data.total ?? 0} results for “{publicSearch.data.query ?? submittedQuery}”</p>
          </div>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Filter public legal sources">
            {([
              ["all", "All sources"],
              ["supreme_court", "Supreme Court"],
              ["high_court", "High Courts"],
              ["bare_act", "Bare Acts"],
              ["judgment", "Case Judgments"],
            ] as const).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setSourceFilter(key)}
                className={cn(
                  "rounded-full border px-3 py-1 text-[12px] font-medium transition",
                  sourceFilter === key ? "border-navy bg-navy text-ivory" : "border-line bg-paper text-ink hover:border-brass"
                )}
              >
                {label}
              </button>
            ))}
          </div>
          {(() => {
            const filteredPublic = (publicSearch.data.results ?? []).filter((item) => {
              if (sourceFilter === "all") return true;
              const hay = `${item.courtOrAuthority ?? ""} ${item.category ?? ""} ${item.sourceKind ?? ""} ${item.title ?? ""}`.toLowerCase();
              if (sourceFilter === "supreme_court") return hay.includes("supreme court");
              if (sourceFilter === "high_court") return hay.includes("high court");
              if (sourceFilter === "bare_act") return hay.includes("act") || hay.includes("statute") || hay.includes("section");
              return hay.includes("case") || hay.includes("judgment") || hay.includes("v.") || hay.includes("vs");
            });
            return filteredPublic.length === 0 ? (
              <EmptyState title="No public sources matched" description="Try another source filter or a broader legal phrase, case name, provision, or citation." />
            ) : (
            <ol className="space-y-4">
              {filteredPublic.map((rawItem) => {
                const override = resolvedOverrides[rawItem.docId] || {};
                const item = { ...rawItem, ...override };
                const link = item.resolvedDocumentUrl || item.officialReferenceUrl || item.sourceUrl;
                const readable = Boolean(item.hasReadableDocument && item.docId);
                const srcClass = item.sourceClassification || "UNVERIFIED";
                const retStatus = item.retrievalStatus || "DISCOVERED";
                const classLabel =
                  srcClass === "OFFICIAL_PRIMARY" ? "Official Primary"
                  : srcClass === "AUTHORIZED_REPOSITORY" ? "Authorized Repository"
                  : srcClass === "SECONDARY_SOURCE" ? "Secondary Source"
                  : "Unverified";
                const statusTone =
                  retStatus === "VERIFIED" ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                  : retStatus === "PARTIALLY_EXTRACTED" ? "border-amber-300 bg-amber-50 text-amber-900"
                  : retStatus === "UNAVAILABLE" || retStatus === "FAILED" ? "border-rose-300 bg-rose-50 text-rose-900"
                  : "border-line bg-ivory text-walnut";

                const openReader = (tab: ReaderInitialTab) => {
                  setReaderTab(tab);
                  setReaderDocId(item.docId);
                };

                const handleResolveNow = async (openAfter = true, tab: ReaderInitialTab = "document") => {
                  if (!item.sourceUrl || resolvingUrl) return;
                  setResolvingUrl(item.sourceUrl);
                  try {
                    const resolved = await resolveLegalDocumentUrl(item.sourceUrl, item.title);
                    setResolvedOverrides((prev) => ({
                      ...prev,
                      [rawItem.docId]: {
                        docId: resolved.doc_id,
                        courtOrAuthority: resolved.court || item.courtOrAuthority,
                        citationOrNumber: resolved.citation || resolved.case_number || item.citationOrNumber,
                        judgmentDate: resolved.judgment_date || item.judgmentDate,
                        resolvedDocumentUrl: resolved.resolved_document_url,
                        sourceClassification: resolved.source_classification,
                        retrievalStatus: resolved.retrieval_status,
                        availabilityMessage: resolved.availability_message,
                        pageCount: resolved.page_count,
                        hasReadableDocument: resolved.has_readable_document,
                        hasOriginalFile: resolved.has_original_file,
                        excerpt: resolved.full_text?.slice(0, 700) || item.excerpt,
                      },
                    }));
                    if (openAfter && resolved.has_readable_document) {
                      setReaderTab(tab);
                      setReaderDocId(resolved.doc_id);
                    }
                  } finally {
                    setResolvingUrl(null);
                  }
                };

                const handleSaveAndOpenLibrary = async () => {
                  if (!item.docId) return;
                  if (readable) {
                    await saveDocumentToLegalLibrary(item.docId, { category: item.category }).catch(() => undefined);
                    setSavedDocIds((prev) => ({ ...prev, [item.docId]: true }));
                    navigate(`/library?docId=${encodeURIComponent(item.docId)}`);
                  } else if (item.sourceUrl) {
                    const resolved = await resolveLegalDocumentUrl(item.sourceUrl, item.title);
                    await saveDocumentToLegalLibrary(resolved.doc_id, { category: resolved.category });
                    navigate(`/library?docId=${encodeURIComponent(resolved.doc_id)}`);
                  }
                };

                const handleAddToCase = async () => {
                  if (!draftCaseId || !item.docId || addingCaseDocId) return;
                  setAddingCaseDocId(item.docId);
                  try {
                    let targetDocId = item.docId;
                    if (!readable && item.sourceUrl) {
                      const resolved = await resolveLegalDocumentUrl(item.sourceUrl, item.title);
                      targetDocId = resolved.doc_id;
                    }
                    await addDocumentToCase(targetDocId, draftCaseId);
                    setAddedCaseDocIds((prev) => ({ ...prev, [item.docId]: true, [targetDocId]: true }));
                  } finally {
                    setAddingCaseDocId(null);
                  }
                };

                return (
                  <li key={item.docId} className="paper-sheet p-4 sm:p-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="inline-flex border border-line bg-ivory px-2 py-0.5 text-[11px] font-semibold text-walnut">
                            {classLabel}
                          </span>
                          <span className={cn("inline-flex border px-2 py-0.5 text-[11px] font-semibold", statusTone)}>
                            {retStatus === "UNAVAILABLE"
                              ? "Original document content is not available from the connected source."
                              : (item.availabilityMessage || retStatus.replace(/_/g, " "))}
                          </span>
                          {item.pageCount ? (
                            <span className="text-[11px] text-muted">{item.pageCount} pages</span>
                          ) : null}
                          {item.sourceDomain && (
                            <span className="text-[11px] text-muted">{item.sourceDomain}</span>
                          )}
                          {item.retrievalTimestamp && (
                            <span className="text-[11px] text-muted">Retrieved {formatDate(item.retrievalTimestamp)}</span>
                          )}
                        </div>
                        <h3 className="mt-2 font-serif text-xl leading-snug text-ink">{item.title}</h3>
                        <p className="mt-1 text-sm text-muted">
                          {[item.courtOrAuthority, item.citationOrNumber || item.caseNumber, item.judgmentDate]
                            .filter(Boolean)
                            .join(" · ")}
                        </p>
                      </div>
                    </div>
                    {item.excerpt && retStatus !== "UNAVAILABLE" && (
                      <p className="mt-3 max-w-4xl whitespace-pre-line font-serif text-[15px] leading-relaxed text-ink/90">
                        {item.excerpt}
                      </p>
                    )}
                    <div className="mt-4 flex flex-wrap items-center gap-2.5">
                      {link && (
                        <a
                          href={link}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-3 py-1.5 text-xs font-semibold text-navy hover:border-brass"
                        >
                          <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                          Open Original Source
                        </a>
                      )}
                      {readable ? (
                        <Button type="button" size="sm" onClick={() => openReader("document")} leadingIcon={<FileText className="h-3.5 w-3.5" />}>
                          Read Original Document
                        </Button>
                      ) : item.sourceUrl && retStatus === "DISCOVERED" ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          loading={resolvingUrl === item.sourceUrl}
                          onClick={() => void handleResolveNow(true, "document")}
                          leadingIcon={<FileText className="h-3.5 w-3.5" />}
                        >
                          Retrieve Original Document
                        </Button>
                      ) : null}
                      {readable && (
                        <>
                          <button
                            type="button"
                            onClick={() => void handleSaveAndOpenLibrary()}
                            className="inline-flex items-center gap-1.5 rounded border border-brass/50 bg-ivory px-3 py-1.5 text-xs font-semibold text-walnut hover:bg-brass/15"
                          >
                            {savedDocIds[item.docId] ? <BookOpen className="h-3.5 w-3.5" /> : <BookmarkPlus className="h-3.5 w-3.5" />}
                            Save to Legal Library
                          </button>
                          {draftCaseId && (
                            <button
                              type="button"
                              disabled={addingCaseDocId === item.docId || addedCaseDocIds[item.docId]}
                              onClick={() => void handleAddToCase()}
                              className={cn(
                                "inline-flex items-center gap-1.5 rounded border px-3 py-1.5 text-xs font-semibold",
                                addedCaseDocIds[item.docId]
                                  ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                                  : "border-navy/30 bg-navy/10 text-navy hover:bg-navy/20"
                              )}
                            >
                              {addedCaseDocIds[item.docId] ? <Check className="h-3.5 w-3.5" /> : <FolderPlus className="h-3.5 w-3.5" />}
                              {addedCaseDocIds[item.docId] ? "Added to Case" : addingCaseDocId === item.docId ? "Adding…" : "Add to Case"}
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => openReader("summary")}
                            className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-3 py-1.5 text-xs font-medium text-ink hover:border-brass"
                          >
                            <Sparkles className="h-3.5 w-3.5 text-brass" />
                            Generate AI Analysis
                          </button>
                          <button
                            type="button"
                            onClick={() => openReader("qa")}
                            className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-3 py-1.5 text-xs font-medium text-ink hover:border-brass"
                          >
                            <Scale className="h-3.5 w-3.5 text-navy" />
                            Ask About Document
                          </button>
                        </>
                      )}
                    </div>
                  </li>
                );
              })}
            </ol>
            );
          })()}
        </section>
      )}
      <IntegratedLegalReaderModal
        docId={readerDocId}
        initialTab={readerTab}
        activeCaseId={draftCaseId || null}
        onClose={() => setReaderDocId(null)}
        onSavedToLibrary={(id) => setSavedDocIds((prev) => ({ ...prev, [id]: true }))}
        onAddedToCase={(id) => setAddedCaseDocIds((prev) => ({ ...prev, [id]: true }))}
      />
    </ContentContainer>
  );
}
