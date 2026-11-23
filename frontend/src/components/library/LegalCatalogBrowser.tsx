import React from "react";
import { LegalCatalogItem } from "../../api/library";

interface LegalCatalogBrowserProps {
  items: LegalCatalogItem[];
  loading: boolean;
  query: string;
  selectedCategory: string;
  selectedCourt: string;
  onQueryChange: (value: string) => void;
  onCategoryChange: (category: string) => void;
  onCourtChange: (court: string) => void;
  onSearchSubmit: (e: React.FormEvent) => void;
  onOpenReader: (item: LegalCatalogItem) => void;
  onExploreKnowledgeGraph: (item: LegalCatalogItem) => void;
}

const CATEGORIES = [
  { id: "all", label: "All Primary Sources" },
  { id: "bare_acts", label: "Bare Acts (Central & State)" },
  { id: "regulations", label: "Regulators (SEBI / RBI)" },
  { id: "supreme_court", label: "Supreme Court" },
  { id: "high_courts", label: "25 High Courts" },
  { id: "tribunals", label: "Tribunals (NCLT / ITAT / CAT)" },
];

const QUICK_FORUM_CHIPS = [
  { label: "All Courts & Tribunals", value: "" },
  { label: "Madhya Pradesh HC", value: "Madhya Pradesh" },
  { label: "Delhi HC", value: "Delhi" },
  { label: "Bombay HC", value: "Bombay" },
  { label: "NCLT", value: "NCLT" },
  { label: "ITAT", value: "ITAT" },
  { label: "CESTAT", value: "CESTAT" },
  { label: "CAT", value: "CAT" },
  { label: "NGT", value: "NGT" },
  { label: "SAT", value: "SAT" },
];

export const LegalCatalogBrowser: React.FC<LegalCatalogBrowserProps> = ({
  items,
  loading,
  query,
  selectedCategory,
  selectedCourt,
  onQueryChange,
  onCategoryChange,
  onCourtChange,
  onSearchSubmit,
  onOpenReader,
  onExploreKnowledgeGraph,
}) => {
  return (
    <div className="space-y-4">
      <form onSubmit={onSearchSubmit} className="flex flex-col sm:flex-row gap-2">
        <input
          type="text"
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          placeholder="Search Bare Acts (BNS, BNSS, Contract Act), Neutral Citations (2024:DHC:1234, 2024 INSC 45), or Tribunals..."
          className="flex-1 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 shadow-sm focus:border-indigo-600 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
        >
          {loading ? "Searching..." : "Search Library"}
        </button>
      </form>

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
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {cat.label}
            </button>
          );
        })}
      </div>

      {/* High Court & Tribunal Filter Chips */}
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="mr-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
          Forum Filter:
        </span>
        {QUICK_FORUM_CHIPS.map((chip) => {
          const active = selectedCourt === chip.value;
          return (
            <button
              key={chip.label}
              type="button"
              onClick={() => onCourtChange(chip.value)}
              className={`rounded-md border px-2.5 py-1 text-xs transition ${
                active
                  ? "border-indigo-600 bg-indigo-50 font-semibold text-indigo-700"
                  : "border-slate-200 bg-white text-slate-600 hover:border-slate-300"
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
          Loading verified Open India Law records...
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center text-sm text-slate-600">
          No matching statutes, judgments, or tribunal orders found. Try clearing filters or running{" "}
          <code className="rounded bg-slate-200 px-1.5 py-0.5 text-xs">
            scripts/ingest_open_india_law.py
          </code>
          .
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {items.map((item) => {
            const isMetadataOnly =
              item.completeness_status === "METADATA_ONLY" ||
              item.metadata?.content_mode === "METADATA_ONLY";
            const citation = item.neutral_citation || item.citation_or_number;
            const officialUrl = item.source_url || item.metadata?.pdf_url || null;

            return (
              <article
                key={item.doc_id}
                className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-indigo-300"
              >
                <div>
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold uppercase text-slate-700">
                      {item.category.replace("_", " ")}
                    </span>
                    {citation && (
                      <span className="rounded-full bg-amber-100 px-2.5 py-0.5 font-mono text-xs font-semibold text-amber-900">
                        {citation}
                      </span>
                    )}
                    <span
                      className={`rounded px-2 py-0.5 text-[11px] font-medium ${
                        isMetadataOnly
                          ? "bg-purple-50 text-purple-700"
                          : "bg-emerald-50 text-emerald-700"
                      }`}
                    >
                      {isMetadataOnly ? "PDF / Metadata Index" : "Full Text & Annotatable"}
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
                        className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                      >
                        Read, Highlight & Notes
                      </button>
                      <button
                        type="button"
                        onClick={() => onExploreKnowledgeGraph(item)}
                        className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        Explore in Knowledge Graph
                      </button>
                    </div>

                    {officialUrl && (
                      <a
                        href={officialUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs font-medium text-indigo-600 hover:underline"
                      >
                        Official Source / PDF ↗
                      </a>
                    )}
                  </div>

                  <p className="mt-2 text-[11px] text-slate-400">
                    {item.copyright_license || "CC-BY-4.0"} • Open India Law Verified Provenance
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