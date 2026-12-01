import React, { useMemo } from "react";
import { clsx } from "clsx";
import { ExternalLink, FileText, BookOpen, Scale, Gavel } from "lucide-react";

export interface CitationPillProps {
  /** The DOC_ID from cite:DOC_ID */
  docId: string;
  /** Display label, e.g. "BNSS s.478" */
  label: string;
  /** Optional statute code for badge, e.g. "BNSS", "BNS", "BSA", "CrPC", "IPC", "IEA" */
  statute?: string;
  /** Optional section number for display */
  section?: string;
  /** Click handler */
  onClick?: (docId: string, label: string) => void;
  /** Hover tooltip */
  title?: string;
  /** Additional CSS classes */
  className?: string;
}

const STATUTE_COLORS: Record<string, string> = {
  BNSS: "bg-indigo-100 text-indigo-700",
  BNS: "bg-emerald-100 text-emerald-700",
  BSA: "bg-amber-100 text-amber-700",
  CrPC: "bg-violet-100 text-violet-700",
  IPC: "bg-rose-100 text-rose-700",
  IEA: "bg-cyan-100 text-cyan-700",
  Constitution: "bg-slate-100 text-slate-700",
  "NI Act": "bg-pink-100 text-pink-700",
  Arbitration: "bg-orange-100 text-orange-700",
};

const STATUTE_ICONS: Record<string, React.ElementType> = {
  BNSS: Scale,
  BNS: Gavel,
  BSA: BookOpen,
  CrPC: Scale,
  IPC: Gavel,
  IEA: BookOpen,
  Constitution: FileText,
  "NI Act": FileText,
  Arbitration: FileText,
};

export const CitationPill: React.FC<CitationPillProps> = ({
  docId,
  label,
  statute,
  section: _section,
  onClick,
  title,
  className,
}) => {
  const StatuteIcon = statute ? STATUTE_ICONS[statute] : FileText;
  const badgeClass = statute ? STATUTE_COLORS[statute] : "bg-slate-100 text-slate-700";

  const handleClick = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    onClick?.(docId, label);
  };

  return (
    <button
      type="button"
      onClick={handleClick}
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-700 border border-blue-200 hover:bg-blue-100 hover:border-blue-300 transition-colors cursor-pointer whitespace-nowrap",
        className
      )}
      title={title || `Open ${label}`}
      aria-label={`Open citation: ${label}`}
    >
      {statute && (
        <span className={clsx("inline-flex items-center gap-0.5 rounded-l-full px-2 py-0.5 font-semibold", badgeClass)}>
          <StatuteIcon className="h-3 w-3" aria-hidden="true" />
          {statute}
        </span>
      )}
      <span className={clsx("px-1", statute ? "pr-2" : "")}>{label}</span>
      <ExternalLink className="h-3 w-3 opacity-60 hover:opacity-100" aria-hidden="true" />
    </button>
  );
};

export interface InlineCitationPillProps {
  /** Raw markdown text containing [label](cite:DOC_ID) links */
  markdown: string;
  /** Callback when a citation pill is clicked */
  onCitationClick?: (docId: string, label: string) => void;
  /** Optional mapping of DOC_ID to additional metadata */
  citationMetadata?: Record<string, { statute?: string; section?: string; title?: string }>;
  /** Additional CSS classes for the container */
  className?: string;
  /** Component to render non-citation text segments */
  renderText?: (text: string, index: number) => React.ReactNode;
}

const CITE_LINK_REGEX = /\[([^\]]+)\]\(cite:([^)]+)\)/g;

export const InlineCitationPill: React.FC<InlineCitationPillProps> = ({
  markdown,
  onCitationClick,
  citationMetadata = {},
  className,
  renderText,
}) => {
  const segments = useMemo(() => {
    const parts: Array<{ type: "text" | "citation"; content: string; metadata?: { docId: string; label: string; statute?: string; section?: string; title?: string } }> = [];
    let lastIndex = 0;
    let match: RegExpExecArray | null;

    while ((match = CITE_LINK_REGEX.exec(markdown)) !== null) {
      const [fullMatch, label, docId] = match;
      const matchIndex = match.index;

      // Text before the citation
      if (matchIndex > lastIndex) {
        parts.push({ type: "text", content: markdown.slice(lastIndex, matchIndex) });
      }

      // The citation
      const meta = citationMetadata[docId];
      parts.push({
        type: "citation",
        content: fullMatch,
        metadata: {
          docId,
          label,
          statute: meta?.statute,
          section: meta?.section,
          title: meta?.title,
        },
      });

      lastIndex = matchIndex + fullMatch.length;
    }

    // Remaining text after last citation
    if (lastIndex < markdown.length) {
      parts.push({ type: "text", content: markdown.slice(lastIndex) });
    }

    // If no citations found, return entire text as one segment
    if (parts.length === 0) {
      parts.push({ type: "text", content: markdown });
    }

    return parts;
  }, [markdown, citationMetadata]);

  return (
    <span className={clsx("inline-flex flex-wrap gap-1", className)}>
      {segments.map((segment, index) =>
        segment.type === "text"
          ? (renderText
              ? renderText(segment.content, index)
              : <span key={`text-${index}`}>{segment.content}</span>)
          : (
              <CitationPill
                key={`cite-${index}`}
                docId={segment.metadata!.docId}
                label={segment.metadata!.label}
                statute={segment.metadata!.statute}
                section={segment.metadata!.section}
                onClick={onCitationClick}
                title={segment.metadata!.title}
              />
            )
      )}
    </span>
  );
};

export function parseCitations(markdown: string): Array<{ label: string; docId: string; index: number }> {
  const citations: Array<{ label: string; docId: string; index: number }> = [];
  let match: RegExpExecArray | null;
  while ((match = CITE_LINK_REGEX.exec(markdown)) !== null) {
    citations.push({ label: match[1], docId: match[2], index: match.index });
  }
  return citations;
}

export function replaceCitationsWithPills(
  markdown: string,
  renderPill: (label: string, docId: string) => React.ReactNode
): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = CITE_LINK_REGEX.exec(markdown)) !== null) {
    const [fullMatch, label, docId] = match;
    const matchIndex = match.index;

    if (matchIndex > lastIndex) {
      nodes.push(markdown.slice(lastIndex, matchIndex));
    }
    nodes.push(renderPill(label, docId));
    lastIndex = matchIndex + fullMatch.length;
  }

  if (lastIndex < markdown.length) {
    nodes.push(markdown.slice(lastIndex));
  }

  return nodes.length > 0 ? nodes : [markdown];
}
