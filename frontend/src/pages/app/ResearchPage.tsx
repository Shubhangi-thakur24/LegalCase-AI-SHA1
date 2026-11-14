import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ExternalLink, Search } from "lucide-react";
import { researchApi } from "@/api/research";
import { useResource } from "@/hooks/useResource";
import { cn } from "@/utils/cn";
import { formatDate, titleCase } from "@/utils/format";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { SelectField } from "@/components/ui/Fields";
import { EmptyState, ResourceBoundary } from "@/components/ui/States";
import { ConfidenceIndicator, LanguageBadge, LegalProvisionBadge, Pill, PrivacyBadge, type Tone } from "@/components/legal/Badges";

const TYPES = [
  { value: "", label: "All sources" },
  { value: "judgment", label: "Judgments" },
  { value: "statute", label: "Statutes & sections" },
  { value: "article", label: "Articles" },
  { value: "commentary", label: "Commentary" },
];

const LANGUAGES = [
  { value: "", label: "Any language" },
  { value: "en", label: "English" },
  { value: "hi", label: "हिन्दी" },
];

const TYPE_TONE: Record<string, Tone> = { judgment: "walnut", statute: "navy", article: "navy", commentary: "brass" };

export default function ResearchPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const type = params.get("type") ?? "";
  const language = params.get("language") ?? "";
  const [draft, setDraft] = useState({ q, type, language });

  useEffect(() => setDraft({ q, type, language }), [q, type, language]);

  const results = useResource((signal) => researchApi.search({ q, type, language, signal }), [q, type, language], {
    enabled: q.trim().length > 0,
    subject: "legal sources",
  });

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Legal research"
        title="Find the law by meaning."
        description="Judgments, statutes, articles and commentary from public sources — retrieved semantically and shown with the passage that matched."
        meta={
          <>
            <PrivacyBadge level="public" />
            <span className="text-[12px] text-muted">Public sources only. Your case material is never searched or shared here.</span>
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
        <p className="text-[10px] font-semibold tracking-[0.16em] text-muted">SEMANTIC RETRIEVAL</p>
        <div className="mt-3 flex items-center gap-3 border border-line bg-paper px-4 py-1 transition-colors focus-within:border-navy">
          <Search className="h-4 w-4 shrink-0 text-muted" aria-hidden />
          <input
            type="search"
            aria-label="Research question"
            value={draft.q}
            onChange={(event) => setDraft((prev) => ({ ...prev, q: event.target.value }))}
            placeholder="What must be shown for interim relief in a tenancy dispute?"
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
          <div className="sm:ml-auto">
            <Button type="submit" size="sm" disabled={!draft.q.trim()}>
              Search sources
            </Button>
          </div>
        </div>
      </form>

      <div className="mt-8">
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
          isEmpty={(items) => items.length === 0}
          empty={<EmptyState title="No sources matched" description="Try rephrasing the question, or widen the source type and language filters." />}
        >
          {(items) => (
            <>
              <p className="text-[12px] text-muted">
                {items.length} {items.length === 1 ? "source" : "sources"} for <span className="font-serif italic text-ink">“{q}”</span>
              </p>
              <ol className="mt-2 divide-y divide-line border-t border-line">
                {items.map((item, index) => (
                  <li key={item.id} className="grid gap-4 py-6 md:grid-cols-12 md:gap-8">
                    <div className="md:col-span-9">
                      <div className="flex items-start gap-4">
                        <span className="pt-1 font-serif text-[13px] italic text-muted">{String(index + 1).padStart(2, "0")}</span>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <Pill tone={TYPE_TONE[item.type] ?? "neutral"}>{titleCase(item.type)}</Pill>
                            {item.language && <LanguageBadge language={item.language} />}
                            {item.source && <span className="text-[11.5px] text-muted">{item.source}</span>}
                          </div>
                          <h3 className="mt-2 font-serif text-[20px] leading-snug text-ink">
                            {item.url ? (
                              <a href={item.url} target="_blank" rel="noreferrer" className="inline-flex items-start gap-1.5 transition-colors hover:text-brass">
                                {item.title}
                                <ExternalLink className="mt-1.5 h-3.5 w-3.5 shrink-0 text-muted" aria-hidden />
                                <span className="sr-only">(opens in a new tab)</span>
                              </a>
                            ) : (
                              item.title
                            )}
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
                    </div>
                  </li>
                ))}
              </ol>
            </>
          )}
        </ResourceBoundary>
      </div>
    </ContentContainer>
  );
}
