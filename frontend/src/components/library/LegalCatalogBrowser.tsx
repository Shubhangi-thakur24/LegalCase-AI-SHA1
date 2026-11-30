import React from "react";
import { LegalCatalogItem } from "../../api/library";

function CatalogCover({ item }: { item: LegalCatalogItem }) {
  return (
    <div className="relative h-48 overflow-hidden rounded-lg border border-line bg-paper sm:h-52">
      <div className="flex h-full flex-col justify-between bg-gradient-to-br from-paper via-ivory to-parchment p-4 text-ink">
        <div className="flex items-center justify-between border-b border-line pb-2">
          <span className="text-sm font-semibold uppercase tracking-[0.12em] text-walnut">{item.category.replace(/_/g, " ")}</span>
          <span aria-hidden className="font-serif text-2xl text-brass">§</span>
        </div>
        <div>
          <h3 className="line-clamp-2 font-serif text-xl font-semibold leading-tight">{item.title}</h3>
          {item.citation_or_number && <p className="mt-2 text-sm text-muted">{item.citation_or_number}</p>}
        </div>
      </div>
    </div>
  );
}

interface LegalCatalogBrowserProps {
  items: LegalCatalogItem[];
  loading: boolean;
  query: string;
  selectedCategory: string;
  selectedSource: "all" | "open_india_law" | "ijfmr" | "ecourtsindia";
  selectedCourt: string;
  subject: string;
  error: string | null;
  warnings: string[];
  onQueryChange: (value: string) => void;
  onCategoryChange: (category: string) => void;
  onSourceChange: (source: "all" | "open_india_law" | "ijfmr" | "ecourtsindia") => void;
  onCourtChange: (court: string) => void;
  onSubjectChange: (subject: string) => void;
  onSearchSubmit: (e: React.FormEvent) => void;
  onRetry: () => void;
  onOpenReader: (item: LegalCatalogItem) => void;
}

const CATEGORIES = [
  { id: "all", label: "All Sources" },
  { id: "bare_acts", label: "Laws & Bare Acts" },
  { id: "law_books", label: "Law Ebooks & Commentaries" },
  { id: "scholarly", label: "Legal Research & Papers" },
  { id: "supreme_court", label: "Supreme Court" },
  { id: "high_courts", label: "High Courts" },
  { id: "tribunals", label: "Tribunals" },
  { id: "ecourts", label: "Live eCourts Cases" },
  { id: "regulations", label: "Regulators (SEBI / RBI)" },
];

const QUICK_FORUM_CHIPS = [
  { label: "All Courts & Forums", value: "" },
  { label: "Supreme Court", value: "Supreme Court" },
  { label: "Delhi HC", value: "Delhi" },
  { label: "Bombay HC", value: "Bombay" },
  { label: "Allahabad HC", value: "Allahabad" },
  { label: "Madras HC", value: "Madras" },
  { label: "Calcutta HC", value: "Calcutta" },
  { label: "Karnataka HC", value: "Karnataka" },
  { label: "Madhya Pradesh HC", value: "Madhya Pradesh" },
  { label: "Kerala HC", value: "Kerala" },
  { label: "NCLT", value: "NCLT" },
  { label: "ITAT", value: "ITAT" },
  { label: "CAT", value: "CAT" },
  { label: "NGT", value: "NGT" },
];

export const LegalCatalogBrowser: React.FC<LegalCatalogBrowserProps> = ({
  items,
  loading,
  query,
  selectedCategory,
  selectedSource,
  selectedCourt,
  subject,
  error,
  warnings,
  onQueryChange,
  onCategoryChange,
  onSourceChange,
  onCourtChange,
  onSubjectChange,
  onSearchSubmit,
  onRetry,
  onOpenReader,
}) => {
  return (
    <div className="space-y-4">
      <form onSubmit={onSearchSubmit} className="flex flex-col sm:flex-row gap-2">
        <input
          type="text"
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          placeholder="Search Bare Acts (BNS, BNSS, Contract Act), Neutral Citations (2024:DHC:1234, 2024 INSC 45), or Tribunals..."
          className="flex-1 rounded-[4px] border border-line bg-paper px-4 py-2.5 text-sm text-ink shadow-xs focus:border-courtroom focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="btn-primary !px-5 !py-2.5 !text-sm whitespace-nowrap disabled:opacity-60"
        >
          {loading ? "Searching..." : "Search Library"}
        </button>
      </form>

      <label className="block max-w-md text-xs font-medium text-slate-600">
        Subject or jurisdiction
        <input
          value={subject}
          onChange={(event) => onSubjectChange(event.target.value)}
          placeholder="e.g. criminal, family, company, state"
          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
        />
      </label>

      <label className="block max-w-md text-xs font-medium text-slate-600">
        Source
        <select
          value={selectedSource}
          onChange={(event) => onSourceChange(event.target.value as typeof selectedSource)}
          className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
        >
          <option value="all">All indexed sources</option>
          <option value="open_india_law">Open India Law</option>
          <option value="ijfmr">IJFMR publisher records</option>
          <option value="ecourtsindia">eCourts India live records</option>
        </select>
      </label>

      {warnings.length > 0 && <div role="status" className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">{warnings.join(" ")}</div>}

      {/* Primary Corpus Category Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {CATEGORIES.map((cat) => {
          const active = selectedCategory === cat.id;
          return (
            <button
              key={cat.id}
              type="button"
              onClick={() => onCategoryChange(cat.id)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition ${
                active
                  ? "bg-courtroom text-ivory"
                  : "bg-ivory border border-line-soft text-ink/80 hover:bg-parchment/60"
              }`}
            >
              {cat.label}
            </button>
          );
        })}
      </div>

      {/* High Court & Tribunal Filter Chips */}
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="mr-1 text-xs font-semibold uppercase tracking-wide text-muted">
          Forum Filter:
        </span>
        {QUICK_FORUM_CHIPS.map((chip) => {
          const active = selectedCourt === chip.value;
          return (
            <button
              key={chip.label}
              type="button"
              onClick={() => onCourtChange(chip.value)}
              className={`rounded-[3px] border px-2.5 py-1 text-xs transition ${
                active
                  ? "border-brass bg-ivory font-semibold text-courtroom"
                  : "border-line bg-paper text-muted hover:border-brass/50 hover:text-ink"
              }`}
            >
              {chip.label}
            </button>
          );
        })}
      </div>

      {/* Results Grid */}
      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Loading sourced legal records...
        </div>
      ) : error ? (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-800">
          <p>Library search failed: {error}</p>
          <button type="button" onClick={onRetry} className="mt-3 font-semibold underline">Try again</button>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center text-sm text-slate-600">
          No matching laws, ebooks, research papers, or court cases found for the current filters. Try a broader search or switch to Live eCourts Cases.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {items.map((item) => {
            const hasText = Boolean(item.full_text?.trim());
            const completeness = item.completeness_status?.toUpperCase();
            const textStatus = completeness === "COMPLETE_FULL_TEXT" && hasText
              ? "Full text available"
              : completeness === "PARTIAL_TEXT" && hasText
                ? "Partial text available"
                : "Metadata only · read at source";
            const metadataOnly = !hasText;
            const sourceStatus = item.verification_status === "PUBLISHER_METADATA"
              ? "Publisher record"
              : item.verification_status === "VERIFIED_OFFICIAL"
                ? "Official source verified"
                : item.verification_status === "VERIFIED_AUTHORIZED"
                  ? "Authorized source verified"
                  : "Source status unknown";
            const citation = item.neutral_citation || item.citation_or_number;
            const officialUrl = item.official_reference_url
              || (item.verification_status.startsWith("VERIFIED_") ? item.source_url : null);
            const sourceUrl = item.source_url;

            return (
              <article
                key={item.doc_id}
                className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-indigo-300"
              >
                <div>
                  <CatalogCover item={item} />
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold uppercase text-slate-700">
                      {item.category.replace("_", " ")}
                    </span>
                    {citation && (
                      <span className="rounded-full bg-amber-100 px-2.5 py-0.5 font-mono text-xs font-semibold text-amber-900">
                        {citation}
                      </span>
                    )}
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">{sourceStatus}</span>
                    <span className={`rounded px-2 py-0.5 text-[11px] font-medium ${metadataOnly ? "bg-purple-50 text-purple-700" : "bg-emerald-50 text-emerald-700"}`}>
                      {textStatus}
                    </span>
                  </div>

                  <h3 className="text-base font-semibold text-slate-900 line-clamp-2">
                    {item.title}
                  </h3>

                  <p className="mt-1 text-xs text-slate-500">
                    {item.court_or_authority || "Official Repository"}
                    {item.publication_date ? ` • ${item.publication_date}` : ""}
                  </p>

                  {item.excerpt && (
                    <p className="mt-2.5 text-sm leading-relaxed text-slate-700 line-clamp-3">
                      {item.excerpt}
                    </p>
                  )}
                </div>

                <div className="mt-4 border-t border-slate-100 pt-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => onOpenReader(item)}
                        className="btn-primary !px-3 !py-1.5 !text-xs !min-h-0"
                      >
                        Read In-App & Notes
                      </button>
                    </div>

                    {(officialUrl || sourceUrl) && (
                      <a
                        href={officialUrl || sourceUrl!}
                        target="_blank"
                        rel="noopener noreferrer"
                        title={officialUrl ? "Open the exact official document" : "Open the exact source document"}
                        className="text-[11px] font-medium text-muted hover:text-courtroom hover:underline"
                      >
                        {officialUrl ? "Official Document ↗" : "Open Source ↗"}
                      </a>
                    )}
                  </div>

                  <p className="mt-2 text-[11px] text-slate-400">
                    {item.court_or_authority || item.metadata?.source_provider || "Verified catalog source"}
                    {` • ${item.copyright_license || "Reuse terms not specified"}`}
                  </p>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
