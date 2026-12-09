import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Search } from "lucide-react";
import { researchApi } from "@/api/research";
import { legalSourcesApi } from "@/api/legalSources";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { describeError } from "@/api/client";
import { useResource } from "@/hooks/useResource";
import { cn } from "@/utils/cn";
import { formatDate, titleCase } from "@/utils/format";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { SelectField } from "@/components/ui/Fields";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { ConfidenceIndicator, LanguageBadge, LegalProvisionBadge, Pill, PrivacyBadge, type Tone } from "@/components/legal/Badges";
import { LegalDocumentReaderDrawer } from "@/components/research/LegalDocumentReaderDrawer";
import { ResearchResultView, formatResearchError } from "@/components/research/ResearchResultView";
import { useLanguage } from "@/services/preferences";
import type { LegalCaseResearchResult } from "@/api/types";

const TYPE_TONE: Record<string, Tone> = { judgment: "walnut", statute: "navy", article: "navy", commentary: "brass" };

export default function ResearchPage() {
  const [appLang] = useLanguage();
  const hindi = appLang === "hi";
  const TYPES = [
    { value: "", label: hindi ? "सभी स्रोत" : "All sources" },
    { value: "judgment", label: hindi ? "निर्णय (Judgments)" : "Judgments" },
    { value: "statute", label: hindi ? "अधिनियम व धाराएँ" : "Statutes & sections" },
    { value: "article", label: hindi ? "लेख (Articles)" : "Articles" },
    { value: "commentary", label: hindi ? "टीका (Commentary)" : "Commentary" },
  ];
  const LANGUAGES = [
    { value: "", label: hindi ? "कोई भी भाषा" : "Any language" },
    { value: "en", label: "English" },
    { value: "hi", label: "हिन्दी" },
  ];
  const [params, setParams] = useSearchParams();
  const { activeCaseId } = useActiveMatter();
  const q = params.get("q") ?? "";
  const type = params.get("type") ?? "";
  const language = params.get("language") ?? (hindi ? "hi" : "");
  const [draft, setDraft] = useState({ q, type, language });
  const [savingId, setSavingId] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [readingItem, setReadingItem] = useState<Awaited<ReturnType<typeof researchApi.search>>[number] | null>(null);
  const [caseResearch, setCaseResearch] = useState<LegalCaseResearchResult | null>(null);
  const [caseResearchBusy, setCaseResearchBusy] = useState(false);
  const [caseResearchError, setCaseResearchError] = useState<{ title: string; detail: string } | null>(null);

  const runCaseResearch = async () => {
    if (!activeCaseId || !draft.q.trim() || caseResearchBusy) return;
    setCaseResearchBusy(true);
    setCaseResearchError(null);
    setCaseResearch(null);
    try {
      const res = await researchApi.researchCase(activeCaseId, {
        query: draft.q.trim(),
        language: draft.language || "en",
      });
      setCaseResearch(res);
    } catch (error) {
      const formatted = formatResearchError(error);
      setCaseResearchError({ title: formatted.title, detail: formatted.detail });
    } finally {
      setCaseResearchBusy(false);
    }
  };

  useEffect(() => setDraft({ q, type, language }), [q, type, language]);

  const results = useResource((signal) => researchApi.searchWithStatus({ q, type, language, signal }), [q, type, language], {
    enabled: q.trim().length > 0,
    subject: "legal sources",
  });

  const saveToMatter = async (item: Awaited<ReturnType<typeof researchApi.search>>[number]) => {
    if (!activeCaseId || !item.sourceId || !item.sourceDocumentId || !item.permitsImport) return;
    setSavingId(item.id);
    setSaveMessage(null);
    try {
      await legalSourcesApi.importDocument(activeCaseId, item.sourceId, item.sourceDocumentId, item.title, item.type);
      setSaveMessage(`Saved "${item.title}" to the active matter.`);
    } catch (error) {
      setSaveMessage(describeError(error, "saving this authority").detail);
    } finally {
      setSavingId(null);
    }
  };

  return (
    <ContentContainer>
      <PageHeader
        eyebrow={hindi ? "विधिक शोध" : "Legal research"}
        title={hindi ? "अर्थ के आधार पर कानून खोजें।" : "Find the law by meaning."}
        description={hindi ? "सार्वजनिक स्रोतों से निर्णय, अधिनियम, लेख व प्रासंगिक अंश तुरंत प्राप्त करें।" : "Judgments, statutes, articles and commentary from public sources — retrieved semantically and shown with the passage that matched."}
        meta={
          <>
            <PrivacyBadge level="public" />
            <span className="text-[12px] text-muted">{hindi ? "केवल सार्वजनिक स्रोत। आपके निजी वाद दस्तावेज़ यहाँ साझा नहीं होते।" : "Public sources only. Your case material is never searched or shared here."}</span>
          </>
        }
      />

      <form
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          const next = new URLSearchParams();
          if (draft.q.trim()) next.set("q", draft.q.trim());
          if (draft.type) next.set("type", draft.type);
          if (draft.language) next.set("language", draft.language);
          setParams(next);
        }}
        className="paper-sheet mt-8 p-4 sm:p-5"
      >
        <p className="text-[11px] font-semibold tracking-[0.06em] text-walnut">{hindi ? "सिमेंटिक विधिक खोज" : "Semantic legal search"}</p>
        <div className="mt-3 flex items-center gap-3 rounded-[4px] border border-line bg-paper px-4 py-1 transition-all focus-within:border-courtroom focus-within:ring-2 focus-within:ring-courtroom/10">
          <Search className="h-4 w-4 shrink-0 text-muted" aria-hidden />
          <input
            type="search"
            aria-label={hindi ? "शोध प्रश्न" : "Research question"}
            value={draft.q}
            onChange={(event) => setDraft((prev) => ({ ...prev, q: event.target.value }))}
            placeholder={hindi ? "किरायेदारी विवाद में अंतरिम राहत के लिए क्या प्रमाण आवश्यक हैं?" : "What must be shown for interim relief in a tenancy dispute?"}
            className="h-12 w-full bg-transparent font-serif text-[17px] text-ink outline-none placeholder:italic placeholder:text-muted/70"
          />
        </div>
        <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="sm:w-56">
            <SelectField label="Source type" labelHidden name="type" value={draft.type} onChange={(event) => setDraft((prev) => ({ ...prev, type: event.target.value }))} options={TYPES} />
          </div>
          <div className="sm:w-48">
            <SelectField label="Language" labelHidden name="language" value={draft.language} onChange={(event) => setDraft((prev) => ({ ...prev, language: event.target.value }))} options={LANGUAGES} />
          </div>
          <div className="sm:ml-auto flex flex-wrap gap-2">
            {activeCaseId && (
              <Button type="button" variant="secondary" size="sm" loading={caseResearchBusy} disabled={!draft.q.trim()} onClick={() => void runCaseResearch()}>
                {hindi ? "सक्रिय वाद पर शोध करें" : "Research active matter"}
              </Button>
            )}
            <Button type="submit" size="sm" disabled={!draft.q.trim()}>
              {hindi ? "स्रोत खोजें" : "Search sources"}
            </Button>
          </div>
        </div>
      </form>

      <div className="mt-8 space-y-6">
        {caseResearchError && (
          <div role="alert" className="rounded border border-danger/40 bg-danger-soft/40 p-4 text-[13px] text-danger">
            <p className="font-semibold">{caseResearchError.title}</p>
            <p className="mt-1 text-ink/85">{caseResearchError.detail}</p>
          </div>
        )}
        {caseResearch && activeCaseId && (
          <div className="paper-sheet p-5">
            <ResearchResultView result={caseResearch} caseId={activeCaseId} />
          </div>
        )}
        {results.data && (results.data.warnings.length > 0 || Object.keys(results.data.sourcesSkipped).length > 0) && (() => {
          const uniqueWarnings = Array.from(
            new Set(
              results.data.warnings.filter(
                (w) => !w.includes("reached by link") && !w.includes("page_size must not exceed") && !w.includes("Limit must be between")
              )
            )
          );
          const skippedEntries = Object.entries(results.data.sourcesSkipped || {});
          if (uniqueWarnings.length === 0 && skippedEntries.length === 0) return null;
          return (
            <div role="status" className="mb-4 rounded border border-amber-200 bg-amber-50 p-3 text-[12.5px] text-amber-900">
              <p className="font-semibold">Some public legal sources could not be searched.</p>
              {skippedEntries.map(([source, reason]) => (
                <p key={source} className="mt-1">{source}: {reason}</p>
              ))}
              {uniqueWarnings.map((warning, index) => <p key={`${index}-${warning}`} className="mt-1">{warning}</p>)}
            </div>
          );
        })()}
        <ResourceBoundary
          resource={results}
          loadingLabel="Retrieving sources"
          idle={
            <div className="max-w-2xl">
              <p className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">How to ask</p>
              <ul className="mt-3 space-y-2.5 text-[14px] leading-relaxed text-ink/85">
                <li>
                  <span className="font-serif text-[15px] italic text-brass">01</span>&nbsp; Describe the legal question in plain words — retrieval works on meaning, not keywords.
                </li>
                <li>
                  <span className="font-serif text-[15px] italic text-brass">02</span>&nbsp; Narrow by source type when you know whether you need a provision or a precedent.
                </li>
                <li>
                  <span className="font-serif text-[15px] italic text-brass">03</span>&nbsp; Open a result to read the source itself; the excerpt shows only the passage that matched.
                </li>
              </ul>
            </div>
          }
          isEmpty={(data) => data.results.length === 0}
          empty={<EmptyState title="No sources matched" description="Try rephrasing the question, or widen the source type and language filters." />}
        >
          {(data) => (
            <>
              <p className="text-[12px] text-muted">
                {data.results.length} {data.results.length === 1 ? "source" : "sources"} for <span className="font-serif italic text-ink">“{q}”</span>
              </p>
              {saveMessage && <p role="status" className="mt-2 text-sm text-muted">{saveMessage}</p>}
              <ol className="mt-2 divide-y divide-line border-t border-line">
                {data.results.map((item, index) => (
                  <li key={item.id} className="grid gap-4 py-6 md:grid-cols-12 md:gap-8">
                    <div className="md:col-span-9">
                      <div className="flex items-start gap-4">
                        <span className="pt-1 font-serif text-[13px] italic text-muted">{String(index + 1).padStart(2, "0")}</span>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <Pill tone={TYPE_TONE[item.type] ?? "neutral"}>{titleCase(item.type)}</Pill>
                            {item.language && <LanguageBadge language={item.language} />}
                          </div>
                          <h3 className="mt-2 font-serif text-[20px] leading-snug text-ink">
                            <button type="button" onClick={() => setReadingItem(item)} className="text-left transition-colors hover:text-brass">
                              {item.title}
                            </button>
                          </h3>
                          <p className="mt-1 text-[12.5px] text-muted">{[item.court, item.date ? formatDate(item.date) : null, item.citation].filter(Boolean).join(" · ")}</p>
                          {item.excerpt && <p className={cn("mt-3 max-w-2xl font-serif text-[15px] italic leading-relaxed text-ink/80", item.language === "hi" && "font-devanagari not-italic")}>“{item.excerpt}”</p>}
                          {item.provisions && item.provisions.length > 0 && (
                            <div className="mt-3 flex flex-wrap gap-1.5">
                              {item.provisions.map((provision) => (
                                <LegalProvisionBadge key={provision} provision={provision} />
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                    <div className="md:col-span-3">
                      <ConfidenceIndicator value={item.relevance} label="Relevance" tone="retrieval" />
                      {item.permitsImport && item.sourceId && item.sourceDocumentId && (
                        <Button
                          type="button"
                          size="sm"
                          className="mt-3"
                          loading={savingId === item.id}
                          disabled={!activeCaseId || savingId === item.id}
                          onClick={() => void saveToMatter(item)}
                          title={activeCaseId ? "Import this authority into the active matter" : "Select an active matter first"}
                        >
                          {savingId === item.id ? "Saving…" : "Save to active matter"}
                        </Button>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            </>
          )}
        </ResourceBoundary>
      </div>
      <LegalDocumentReaderDrawer
        isOpen={Boolean(readingItem)}
        onClose={() => setReadingItem(null)}
        document={readingItem}
      />
    </ContentContainer>
  );
}
