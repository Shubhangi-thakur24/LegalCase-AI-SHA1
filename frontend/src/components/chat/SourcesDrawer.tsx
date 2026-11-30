import React, { useState, useMemo } from "react";
import { clsx } from "clsx";
import { ChevronDown, ExternalLink, FileText, BookOpen, Scale, Gavel, Search, Loader2 } from "lucide-react";
import { LegalCatalogItem } from "../../api/library";

export interface SourceItem extends LegalCatalogItem {
  /** Relevance score if from search */
  score?: number;
  /** Highlighted snippet from the source */
  snippet?: string;
  /** Whether this source was explicitly cited in the message */
  cited?: boolean;
}

export interface SourcesDrawerProps {
  /** Array of source documents */
  sources: SourceItem[];
  /** Whether the drawer is open */
  isOpen?: boolean;
  /** Callback when open state changes */
  onToggle?: (open: boolean) => void;
  /** Callback when "Read section" is clicked */
  onReadSection?: (source: SourceItem) => void;
  /** Callback when source title is clicked */
  onSourceClick?: (source: SourceItem) => void;
  /** Title for the drawer */
  title?: string;
  /** Show search/filter input */
  showSearch?: boolean;
  /** Maximum number of sources to show before "Show more" */
  maxVisible?: number;
  /** Loading state */
  isLoading?: boolean;
  /** Additional CSS classes */
  className?: string;
}

const STATUTE_BADGES: Record<string, { label: string; class: string; icon: React.ElementType }> = {
  bnss: { label: "BNSS 2023", class: "bg-indigo-100 text-indigo-700", icon: Scale },
  bns: { label: "BNS 2023", class: "bg-emerald-100 text-emerald-700", icon: Gavel },
  bsa: { label: "BSA 2023", class: "bg-amber-100 text-amber-700", icon: BookOpen },
  crpc: { label: "CrPC 1973", class: "bg-violet-100 text-violet-700", icon: Scale },
  ipc: { label: "IPC 1860", class: "bg-rose-100 text-rose-700", icon: Gavel },
  iea: { label: "IEA 1872", class: "bg-cyan-100 text-cyan-700", icon: BookOpen },
  constitution: { label: "Constitution", class: "bg-slate-100 text-slate-700", icon: FileText },
  "ni-act": { label: "NI Act 1881", class: "bg-pink-100 text-pink-700", icon: FileText },
  arbitration: { label: "Arbitration Act", class: "bg-orange-100 text-orange-700", icon: FileText },
  judgment: { label: "Judgment", class: "bg-blue-100 text-blue-700", icon: Gavel },
  tribunal: { label: "Tribunal Order", class: "bg-purple-100 text-purple-700", icon: Scale },
  gazette: { label: "Gazette", class: "bg-gray-100 text-gray-700", icon: FileText },
  default: { label: "Document", class: "bg-slate-100 text-slate-700", icon: FileText },
};

function getStatuteBadge(category?: string | null, metadata?: LegalCatalogItem["metadata"]): typeof STATUTE_BADGES[string] {
  if (!category) return STATUTE_BADGES.default;

  const cat = category.toLowerCase();
  if (cat.includes("bnss")) return STATUTE_BADGES.bnss;
  if (cat.includes("bns")) return STATUTE_BADGES.bns;
  if (cat.includes("bsa")) return STATUTE_BADGES.bsa;
  if (cat.includes("crpc")) return STATUTE_BADGES.crpc;
  if (cat.includes("ipc")) return STATUTE_BADGES.ipc;
  if (cat.includes("iea") || cat.includes("evidence")) return STATUTE_BADGES.iea;
  if (cat.includes("constitution")) return STATUTE_BADGES.constitution;
  if (cat.includes("ni_act") || cat.includes("ni-act")) return STATUTE_BADGES["ni-act"];
  if (cat.includes("arbitration")) return STATUTE_BADGES.arbitration;
  if (cat.includes("judgment") || cat.includes("case_law")) return STATUTE_BADGES.judgment;
  if (cat.includes("tribunal")) return STATUTE_BADGES.tribunal;
  if (cat.includes("gazette")) return STATUTE_BADGES.gazette;

  // Check metadata for act_id
  if (metadata?.act_id) {
    const act = metadata.act_id.toLowerCase();
    if (act.includes("bnss")) return STATUTE_BADGES.bnss;
    if (act.includes("bns")) return STATUTE_BADGES.bns;
    if (act.includes("bsa")) return STATUTE_BADGES.bsa;
    if (act.includes("crpc")) return STATUTE_BADGES.crpc;
    if (act.includes("ipc")) return STATUTE_BADGES.ipc;
    if (act.includes("iea") || act.includes("evidence")) return STATUTE_BADGES.iea;
  }

  return STATUTE_BADGES.default;
}

function formatDate(dateStr?: string | null): string {
  if (!dateStr) return "Date unknown";
  try {
    const date = new Date(dateStr);
    return date.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  } catch {
    return dateStr;
  }
}

export const SourcesDrawer: React.FC<SourcesDrawerProps> = ({
  sources,
  isOpen = false,
  onToggle,
  onReadSection,
  onSourceClick,
  title = "Sources",
  showSearch = true,
  maxVisible = 5,
  isLoading = false,
  className,
}) => {
  const [expanded, setExpanded] = useState(isOpen);
  const [searchQuery, setSearchQuery] = useState("");
  const [showAll, setShowAll] = useState(false);

  const filteredSources = useMemo(() => {
    if (!searchQuery.trim()) return sources;
    const q = searchQuery.toLowerCase();
    return sources.filter(
      (s) =>
        s.title.toLowerCase().includes(q) ||
        s.category.toLowerCase().includes(q) ||
        s.citation_or_number?.toLowerCase().includes(q) ||
        s.neutral_citation?.toLowerCase().includes(q) ||
        s.metadata?.section_number?.toLowerCase().includes(q) ||
        s.metadata?.section_title?.toLowerCase().includes(q) ||
        s.metadata?.act_id?.toLowerCase().includes(q)
    );
  }, [sources, searchQuery]);

  const visibleSources = showAll ? filteredSources : filteredSources.slice(0, maxVisible);
  const hasMore = filteredSources.length > maxVisible && !showAll;

  const handleToggle = () => {
    const next = !expanded;
    setExpanded(next);
    onToggle?.(next);
  };

  if (sources.length === 0 && !isLoading) {
    return null;
  }

  return (
    <div className={clsx("rounded-xl border border-slate-200 bg-white overflow-hidden", className)}>
      <button
        type="button"
        onClick={handleToggle}
        className={clsx(
          "w-full flex items-center justify-between gap-4 p-4 hover:bg-slate-50 transition-colors",
          expanded && "bg-slate-50"
        )}
        aria-expanded={expanded}
      >
        <div className="flex items-center gap-3">
          <ChevronDown
            className={clsx(
              "h-5 w-5 text-slate-500 transition-transform",
              expanded && "rotate-180"
            )}
            aria-hidden="true"
          />
          <span className="text-sm font-semibold text-slate-900">{title}</span>
          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-mono text-slate-600">
            {sources.length} source{sources.length !== 1 ? "s" : ""}
          </span>
          {isLoading && (
            <Loader2 className="h-4 w-4 text-indigo-600 animate-spin" aria-hidden="true" />
          )}
        </div>
        <span className="text-xs text-slate-500">
          {expanded ? "Collapse" : "Expand"}
        </span>
      </button>

      {expanded && (
        <div className="border-t border-slate-200 bg-slate-50/30">
          {showSearch && (
            <div className="p-4 border-b border-slate-200">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" aria-hidden="true" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search sources by title, section, act..."
                  className="w-full rounded-lg border border-slate-300 bg-white pl-10 pr-4 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                  aria-label="Filter sources"
                />
              </div>
            </div>
          )}

          {isLoading ? (
            <div className="p-8 text-center">
              <Loader2 className="h-8 w-8 mx-auto text-indigo-600 animate-spin mb-2" />
              <p className="text-sm text-slate-500">Loading sources...</p>
            </div>
          ) : visibleSources.length === 0 ? (
            <div className="p-8 text-center">
              <FileText className="h-8 w-8 mx-auto text-slate-300 mb-2" />
              <p className="text-sm text-slate-500">
                {searchQuery ? "No sources match your search." : "No sources available."}
              </p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {visibleSources.map((source, index) => (
                <SourceCard
                  key={source.doc_id}
                  source={source}
                  index={index}
                  onClick={() => onSourceClick?.(source)}
                  onReadSection={() => onReadSection?.(source)}
                />
              ))}

              {hasMore && (
                <button
                  type="button"
                  onClick={() => setShowAll(true)}
                  className="w-full px-4 py-3 text-sm font-medium text-indigo-600 hover:bg-indigo-50 transition-colors"
                >
                  Show {filteredSources.length - maxVisible} more source{filteredSources.length - maxVisible !== 1 ? "s" : ""}
                </button>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

interface SourceCardProps {
  source: SourceItem;
  index: number;
  onClick?: () => void;
  onReadSection?: () => void;
}

const SourceCard: React.FC<SourceCardProps> = ({ source, index, onClick, onReadSection }) => {
  const badge = getStatuteBadge(source.category, source.metadata);
  const BadgeIcon = badge.icon;

  const sectionTitle = source.metadata?.section_title || source.metadata?.chapter || "Full Document";
  const sectionNumber = source.metadata?.section_number
    ? `Section ${source.metadata.section_number}`
    : source.metadata?.chapter
    ? `Chapter ${source.metadata.chapter}`
    : null;

  const corpusSubtitle = [
    source.court_or_authority,
    source.publication_date ? formatDate(source.publication_date) : null,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <article
      className="p-4 hover:bg-white transition-colors cursor-pointer"
      onClick={onClick}
    >
      <div className="flex items-start gap-3">
        <span className="flex-shrink-0 mt-0.5 text-xs font-mono text-slate-400">#{index + 1}</span>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h4 className="font-medium text-slate-900 truncate" title={source.title}>
              {source.title}
            </h4>
            {source.cited && (
              <span className="flex-shrink-0 rounded-full bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700">
                Cited
              </span>
            )}
            {source.score !== undefined && (
              <span className="flex-shrink-0 rounded-full bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700">
                {Math.round(source.score * 100)}%
              </span>
            )}
          </div>

          <div className="mt-1.5 flex items-center gap-2 flex-wrap text-xs">
            <span className={clsx("inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold", badge.class)}>
              <BadgeIcon className="h-3 w-3" aria-hidden="true" />
              {badge.label}
            </span>
            {sectionNumber && (
              <span className="text-slate-600 font-mono">{sectionNumber}</span>
            )}
          </div>

          <p className="mt-1 text-xs text-slate-500 truncate" title={corpusSubtitle}>
            {sectionTitle}{corpusSubtitle ? ` · ${corpusSubtitle}` : ""}
          </p>

          {source.snippet && (
            <blockquote className="mt-2 border-l-2 border-slate-200 pl-2 text-xs italic text-slate-600 line-clamp-2">
              {source.snippet}
            </blockquote>
          )}

          <div className="mt-3 flex items-center gap-2">
            {onReadSection && (
              <button
                type="button"
                onClick={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  onReadSection();
                }}
                className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-300 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 transition-colors"
              >
                <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                Read section
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </button>
            )}
            {source.source_url && (
              <a
                href={source.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 transition-colors"
              >
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                Open source
              </a>
            )}
            {source.metadata?.pdf_url && (
              <a
                href={source.metadata.pdf_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border border-red-300 bg-red-50 px-3 py-1.5 text-xs font-medium text-red-700 hover:bg-red-100 transition-colors"
              >
                <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                PDF
              </a>
            )}
          </div>
        </div>
      </div>
    </article>
  );
};

export function extractCitedDocIds(markdown: string): string[] {
  const cited: string[] = [];
  const regex = /\[([^\]]+)\]\(cite:([^)]+)\)/g;
  let match: RegExpExecArray | null;
  while ((match = regex.exec(markdown)) !== null) {
    cited.push(match[2]);
  }
  return [...new Set(cited)];
}

export function markCitedSources(sources: SourceItem[], markdown: string): SourceItem[] {
  const citedIds = new Set(extractCitedDocIds(markdown));
  return sources.map((s) => ({ ...s, cited: citedIds.has(s.doc_id) }));
}
