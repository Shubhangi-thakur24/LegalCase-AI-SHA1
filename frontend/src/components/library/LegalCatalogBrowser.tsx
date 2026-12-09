import React from "react";
import { LegalCatalogItem } from "../../api/library";
import { LoadingState } from "@/components/ui/States";
import researchCover from "@/assets/library-research.svg";
import casesCover from "@/assets/library-cases.svg";
import booksCover from "@/assets/library-books.svg";

const COVER_TINTS = [
  "from-[#182b31]/90 via-[#182b31]/30 to-black/15",
  "from-[#2d1e15]/90 via-[#2d1e15]/30 to-black/15",
  "from-[#1c2538]/90 via-[#1c2538]/30 to-black/15",
  "from-[#1f2e22]/90 via-[#1f2e22]/30 to-black/15",
];

export function DocumentCover({
  title,
  category,
  subtitle,
  compact = false,
  variantIndex = 0,
}: {
  title: string;
  category: string;
  subtitle?: string | null;
  compact?: boolean;
  variantIndex?: number;
}) {
  const lower = category.toLowerCase();
  const isResearch = /research|scholarly|article|paper/.test(lower);
  const isCase = /judgment|court|case|citation|ecourt|petition|pleading/.test(lower);
  const image = isResearch ? researchCover : isCase ? casesCover : booksCover;
  const tint = COVER_TINTS[Math.abs(variantIndex) % COVER_TINTS.length];
  return (
    <div className={`relative overflow-hidden rounded-lg border border-line bg-paper ${compact ? "h-36" : "h-48 sm:h-52"}`}>
      <img src={image} alt="" aria-hidden="true" className="absolute inset-0 h-full w-full object-cover" />
      <div aria-hidden="true" className={`absolute inset-0 bg-gradient-to-t ${tint}`} />
      <div className="relative flex h-full flex-col justify-between p-4 text-white">
        <div className="flex items-center justify-between border-b border-white/30 pb-2">
          <span className="truncate text-xs font-semibold uppercase tracking-[0.12em]">{category.replace(/_/g, " ")}</span>
          <span aria-hidden className="font-serif text-xl text-[#ead7ad]">{isResearch ? "¶" : isCase ? "⚖" : "§"}</span>
        </div>
        <div>
          <h3 className={`line-clamp-2 font-serif font-semibold leading-tight drop-shadow-sm ${compact ? "text-base" : "text-xl"}`}>{title}</h3>
          {subtitle && <p className="mt-1.5 truncate text-xs text-white/80">{subtitle}</p>}
        </div>
      </div>
    </div>
  );
}

function CatalogCover({ item, index = 0 }: { item: LegalCatalogItem; index?: number }) {
  return <DocumentCover title={item.title} category={item.category} subtitle={item.citation_or_number} variantIndex={index} />;
}

interface LegalCatalogBrowserProps {
  items: LegalCatalogItem[];
  total: number;
  page: number;
  pageSize: number;
  loading: boolean;
  query: string;
  selectedCategory: string;
  selectedSource: "all" | "open_india_law" | "ijfmr" | "ecourtsindia";
  selectedCourt: string;
  subject: string;
  error: string | null;
  warnings: string[];
  resolvingDocId?: string | null;
  onQueryChange: (value: string) => void;
  onCategoryChange: (category: string) => void;
  onSourceChange: (source: "all" | "open_india_law" | "ijfmr" | "ecourtsindia") => void;
  onCourtChange: (court: string) => void;
  onSubjectChange: (subject: string) => void;
  onPageChange: (page: number) => void;
  onSearchSubmit: (e: React.FormEvent) => void;
  onRetry: () => void;
  onOpenReader: (item: LegalCatalogItem) => void;
}

const CATEGORIES = [
  { id: "all", label: "All Sources" },
  { id: "supreme_court", label: "Supreme Court" },
  { id: "high_courts", label: "High Courts" },
  { id: "district_courts", label: "District Courts" },
  { id: "judgments", label: "Judgments" },
  { id: "court_orders", label: "Court Orders" },
  { id: "bare_acts", label: "Bare Acts" },
  { id: "bns", label: "BNS" },
  { id: "bnss", label: "BNSS" },
  { id: "bsa", label: "BSA" },
  { id: "ipc", label: "IPC" },
  { id: "crpc", label: "CrPC" },
  { id: "evidence_act", label: "Evidence Act" },
  { id: "scholarly", label: "Research Papers" },
  { id: "legal_articles", label: "Legal Articles" },
  { id: "case_citations", label: "Case Citations" },
  { id: "related_cases", label: "Related Cases" },
  { id: "law_books", label: "Law Books" },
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
  total,
  page,
  pageSize,
  loading,
  query,
  selectedCategory,
  selectedSource,
  selectedCourt,
  subject,
  error,
  warnings,
  resolvingDocId = null,
  onQueryChange,
  onCategoryChange,
  onSourceChange,
  onCourtChange,
  onSubjectChange,
  onPageChange,
  onSearchSubmit,
  onRetry,
  onOpenReader,
}) => {
  return (
    <div className="space-y-4">
      <form onSubmit={onSearchSubmit} className="sticky top-0 z-20 -mx-2 flex flex-col gap-2 border-b border-line bg-ivory/95 px-2 py-3 backdrop-blur-md sm:flex-row">
        <input
          type="search"
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          placeholder="Search Bare Acts (BNS, BNSS, Contract Act), Neutral Citations (2024:DHC:1234, 2024 INSC 45), or Tribunals..."
          className="flex-1 rounded-[4px] border border-line bg-paper px-4 py-2.5 text-sm text-ink shadow-xs focus:border-courtroom focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          aria-busy={loading || undefined}
          data-loop-loader={loading ? "true" : undefined}
          className="btn-primary !px-5 !py-2.5 !text-sm whitespace-nowrap disabled:opacity-60"
        >
          {loading ? "Searching..." : "Search Library"}
        </button>
      </form>

      <div className="grid gap-3 sm:grid-cols-2">
        <label className="block text-xs font-medium text-muted">
          Subject or jurisdiction
          <input
            value={subject}
            onChange={(event) => onSubjectChange(event.target.value)}
            placeholder="e.g. criminal, family, company, state"
            className="mt-1 w-full rounded-[4px] border border-line bg-paper px-3 py-2 text-sm text-ink focus:border-courtroom focus:outline-none"
          />
        </label>

        <label className="block text-xs font-medium text-muted">
          Source
          <select
            value={selectedSource}
            onChange={(event) => onSourceChange(event.target.value as typeof selectedSource)}
            className="mt-1 w-full rounded-[4px] border border-line bg-paper px-3 py-2 text-sm text-ink focus:border-courtroom focus:outline-none"
          >
            <option value="all">All indexed sources</option>
            <option value="open_india_law">Open India Law</option>
            <option value="ijfmr">IJFMR publisher records</option>
            <option value="ecourtsindia">eCourts India live records</option>
          </select>
        </label>
      </div>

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
        <LoadingState label="Loading sourced legal records" compact />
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
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
            <span>
              Showing <strong>{(page - 1) * pageSize + 1}</strong>–<strong>{(page - 1) * pageSize + items.length}</strong> of{" "}
              <strong>{total}</strong> results
            </span>
            {total > pageSize && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => onPageChange(Math.max(1, page - 1))}
                  className="rounded border border-line bg-paper px-2.5 py-1 text-xs font-medium text-ink disabled:opacity-40"
                >
                  Prev
                </button>
                <span>
                  Page <strong>{page}</strong> of <strong>{Math.max(1, Math.ceil(total / pageSize))}</strong>
                </span>
                <button
                  type="button"
                  disabled={page * pageSize >= total}
                  onClick={() => onPageChange(page + 1)}
                  className="rounded border border-line bg-paper px-2.5 py-1 text-xs font-medium text-ink disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            )}
          </div>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {items.map((item, idx) => {
            const hasText = Boolean(item.full_text?.trim());
            const retStatus = (item.retrieval_status || "").toUpperCase();
            const isUnavailable = retStatus === "UNAVAILABLE" || retStatus === "FAILED";
            const canRead = !isUnavailable && Boolean(
              item.has_readable_document
              || hasText
              || retStatus === "VERIFIED"
              || retStatus === "PARTIALLY_EXTRACTED"
              || retStatus === "DISCOVERED"
              || item.doc_id?.startsWith("doc_")
              || item.doc_id?.startsWith("open_india_law:")
              || item.doc_id?.startsWith("user-upload:")
              || item.doc_id?.startsWith("ecourts:act:")
            );
            const completeness = item.completeness_status?.toUpperCase();
            const textStatus = hasText && completeness === "COMPLETE_FULL_TEXT"
              ? "Original document extracted"
              : hasText || completeness === "PARTIAL_TEXT"
                ? "Partial text extracted"
                : retStatus === "DISCOVERED" || canRead
                  ? "Original document available"
                  : isUnavailable
                    ? "Original unavailable"
                    : "Metadata only";
            const srcClass = (item.source_classification || "").toUpperCase();
            const sourceStatus = srcClass === "OFFICIAL_PRIMARY" || item.verification_status === "VERIFIED_OFFICIAL"
              ? "Official Primary"
              : srcClass === "AUTHORIZED_REPOSITORY" || item.verification_status === "VERIFIED_AUTHORIZED"
                ? "Authorized Repository"
                : srcClass === "SECONDARY_SOURCE" || item.verification_status === "VERIFIED_REPUTABLE_SECONDARY"
                  ? "Secondary Source"
                  : item.verification_status === "PUBLISHER_METADATA"
                    ? "Publisher Metadata"
                    : "Discovered Source";
            const citation = item.neutral_citation || item.citation_or_number;
            const officialUrl = item.official_reference_url || item.source_url;
            const sourceUrl = item.source_url;

            return (
              <article
                key={item.doc_id}
                className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-indigo-300"
              >
                <div>
                  <CatalogCover item={item} index={idx} />
                  <div className="mb-2 mt-3 flex flex-wrap items-center gap-2">
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold uppercase text-slate-700">
                      {item.category.replace(/_/g, " ")}
                    </span>
                    {citation && (
                      <span className="rounded-full bg-amber-100 px-2.5 py-0.5 font-mono text-xs font-semibold text-amber-900">
                        {citation}
                      </span>
                    )}
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">{sourceStatus}</span>
                    <span className={`rounded px-2 py-0.5 text-[11px] font-medium ${isUnavailable ? "bg-rose-50 text-rose-800" : hasText ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800"}`}>
                      {textStatus}
                    </span>
                    {item.page_count ? (
                      <span className="text-[11px] text-slate-500">{item.page_count} pages</span>
                    ) : null}
                  </div>

                  <h3 className="text-base font-semibold text-slate-900 line-clamp-2">
                    {item.title}
                  </h3>

                  <p className="mt-1 text-xs text-slate-500">
                    {item.court_or_authority || "External Legal Source"}
                    {item.publication_date ? ` • ${item.publication_date}` : ""}
                  </p>

                  {isUnavailable ? (
                    <p className="mt-2.5 rounded border border-amber-200 bg-amber-50/70 px-3 py-2 text-xs text-amber-900">
                      {item.availability_message || "Original document content is not available from the connected source."}
                    </p>
                  ) : item.excerpt ? (
                    <p className="mt-2.5 text-sm leading-relaxed text-slate-700 line-clamp-3">
                      {item.excerpt}
                    </p>
                  ) : null}
                </div>

                <div className="mt-4 border-t border-slate-100 pt-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap gap-2">
                      {canRead && (
                        <button
                          type="button"
                          disabled={resolvingDocId === item.doc_id}
                          aria-busy={resolvingDocId === item.doc_id || undefined}
                          data-loop-loader={resolvingDocId === item.doc_id ? "true" : undefined}
                          onClick={() => onOpenReader(item)}
                          className="btn-primary !px-3 !py-1.5 !text-xs !min-h-0 disabled:opacity-60"
                        >
                          {resolvingDocId === item.doc_id ? "Retrieving…" : "Read Original Document"}
                        </button>
                      )}
                    </div>

                    {(officialUrl || sourceUrl) && (
                      <a
                        href={officialUrl || sourceUrl!}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-[11px] font-medium text-muted hover:text-courtroom hover:underline"
                      >
                        Open Original Source ↗
                      </a>
                    )}
                  </div>

                  <p className="mt-2 text-[11px] text-slate-400">
                    {item.court_or_authority || item.metadata?.source_provider || "Catalog record"}
                    {item.copyright_license ? ` • ${item.copyright_license}` : ""}
                  </p>
                </div>
              </article>
            );
          })}
          </div>
        </>
      )}
    </div>
  );
};
