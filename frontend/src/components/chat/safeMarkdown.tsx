import type { Citation } from "@/api/types";
import { Check, Copy } from "lucide-react";
import { Link } from "react-router-dom";
import { useState, type ReactNode } from "react";
import { cn } from "@/utils/cn";

/* ------------------------------------------------------------------ cleaning */

/** Clean text so HTML entities from raw inputs are decoded and displayed naturally in React text nodes. */
function cleanText(text: string): string {
  return text
    .replace(/&#39;/g, "'")
    .replace(/&apos;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">");
}

/* ------------------------------------------------------------------ inline */

/** Tokenise one line into clean text, bold, italic, inline code and citation refs. */
function splitInline(text: string, citations: Map<string, Citation>, caseId?: string): ReactNode {
  const nodes: ReactNode[] = [];
  const tokenRe = /(\*\*[^*\n]+\*\*|\*[^*\n]+\*|`[^`\n]+`|\[[^\]]+\]\(cite:[^)]+\)|\[S\d+\])/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  tokenRe.lastIndex = 0;
  while ((match = tokenRe.exec(text))) {
    if (match.index > lastIndex) nodes.push(cleanText(text.slice(lastIndex, match.index)));
    const tok = match[0];
    let node: ReactNode;
    const statuteRef = tok.match(/^\[([^\]]+)\]\(cite:statute:([a-z0-9_-]+)_s([a-z0-9.-]+)\)$/i);
    if (statuteRef) {
      const [, label, actId, section] = statuteRef;
      const grounded = [...citations.values()].some((c) => c.statuteActId === actId && String(c.statuteSection) === section);
      node = grounded ? (
        <Link key={String(nodes.length)} to={`/laws/${encodeURIComponent(actId)}/${encodeURIComponent(section)}`} className="inline-flex items-center rounded-full border border-blue-200 bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700 hover:bg-blue-100" title={`Read verified ${label}`}>
          {label}
        </Link>
      ) : <span key={String(nodes.length)} className="text-muted">{label}</span>;
    } else if (tok.includes("(cite:")) {
      node = <span key={String(nodes.length)}>{cleanText(tok.match(/^\[([^\]]+)\]/)?.[1] ?? tok)}</span>;
    } else if (tok.startsWith("**") && tok.endsWith("**")) {
      node = <strong key={String(nodes.length)}>{cleanText(tok.slice(2, -2))}</strong>;
    } else if (tok.startsWith("`") && tok.endsWith("`")) {
      node = <code key={String(nodes.length)}>{cleanText(tok.slice(1, -1))}</code>;
    } else if (tok.startsWith("[S") && tok.endsWith("]")) {
      const label = tok.slice(2, -1);
      const citation = citations.get(label);
      const url = citation?.url ?? null;
      const docHref = citation && citation.documentId && caseId ? `/cases/${caseId}/documents/${citation.documentId}` : null;
      if (url) {
        node = (
          <a key={String(nodes.length)} href={url} target="_blank" rel="noreferrer" className="text-brass underline decoration-brass/60 underline-offset-[2px] hover:text-brass hover:decoration-brass">
            [{label}]
          </a>
        );
      } else if (docHref) {
        node = (
          <Link key={String(nodes.length)} to={docHref} className="text-brass underline decoration-brass/60 underline-offset-[2px] hover:text-brass hover:decoration-brass">
            [{label}]
          </Link>
        );
      } else {
        node = <span key={String(nodes.length)} className="text-muted">[{label}]</span>;
      }
    } else {
      node = <em key={String(nodes.length)}>{cleanText(tok.slice(1, -1))}</em>;
    }
    nodes.push(node);
    lastIndex = tokenRe.lastIndex;
  }
  if (lastIndex < text.length) nodes.push(cleanText(text.slice(lastIndex)));
  return <span>{nodes}</span>;
}

/* ------------------------------------------------------------------ code block */

function CodeBlock({ lang, code }: { lang: string; code: string }) {
  const [copied, setCopied] = useState(false);
  const handleCopy = async () => {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1400);
  };
  return (
    <div className="relative overflow-hidden rounded-[3px] border border-line bg-ivory text-ink/90">
      <div className="flex items-center gap-2 border-b border-line px-3 py-1.5 bg-ivory/50 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">
        <span className="font-mono">{lang || "text"}</span>
      </div>
      <pre className="overflow-x-auto p-4 text-[13px] leading-relaxed font-mono text-ink/90">
        <code>{cleanText(code)}</code>
      </pre>
      <button
        type="button"
        onClick={handleCopy}
        aria-label={copied ? "Copied" : "Copy code"}
        className="absolute right-2 top-2 h-6 w-6 rounded-[2px] border border-line bg-paper text-xs text-muted transition-colors hover:text-ink"
      >
        {copied ? <Check className="h-3 w-3 text-success" aria-hidden /> : <Copy className="h-3 w-3" aria-hidden />}
      </button>
    </div>
  );
}

/* ------------------------------------------------------------------ table */

function Table({
  rows,
  citations,
  caseId,
}: {
  rows: string[][];
  citations: Map<string, Citation>;
  caseId?: string;
}) {
  return (
    <div className="overflow-x-auto my-4">
      <table className="w-full text-[13px] border-collapse border border-line text-ink/90">
        <thead>
          <tr>
            {rows[0].map((cell, index) => (
              <th key={String(index)} className="border border-line bg-ivory/50 px-3 py-2 text-left text-[11.5px] font-semibold text-muted uppercase tracking-[0.1em]">
                {cleanText(cell)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.slice(1).map((row, rowIndex) => (
            <tr key={String(rowIndex)} className="border-b border-line/50">
              {row.map((cell, cellIndex) => (
                <td key={String(cellIndex)} className="border border-line/50 px-3 py-2 text-left">
                  {splitInline(cell, citations, caseId)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* ------------------------------------------------------------------ blocks */

function renderBlocks(markdown: string, citations: Map<string, Citation>, caseId?: string): ReactNode[] {
  const lines = markdown.split("\n");
  const nodes: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];

    const fenceOpen = line.match(/^```(\w*)\s*$/);
    if (fenceOpen) {
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].match(/^```\s*$/)) {
        codeLines.push(lines[i]);
        i++;
      }
      i++;
      nodes.push(<CodeBlock key={String(nodes.length)} lang={fenceOpen[1] ?? ""} code={codeLines.join("\n")} />);
      continue;
    }

    const heading = line.match(/^(#{1,6})\s+(.*)$/);
    if (heading) {
      const level = Math.min(6, heading[1].length);
      const Tag = ["h2", "h3", "h4", "h5", "h6"][level - 1] as "h2" | "h3" | "h4" | "h5" | "h6";
      nodes.push(
        <Tag
          key={String(nodes.length)}
          className={cn("font-serif font-medium text-ink", level === 2 ? "mt-5 mb-2 text-[1.4rem]" : "mt-4 mb-2 text-[1.25rem]")}
        >
          {splitInline(heading[2], citations, caseId)}
        </Tag>
      );
      i++;
      continue;
    }

    if (line.startsWith("> ")) {
      const quoted: string[] = [];
      while (i < lines.length && lines[i].startsWith("> ")) {
        quoted.push(lines[i].slice(2));
        i++;
      }
      nodes.push(
        <blockquote key={String(nodes.length)} className="border-l-2 border-brass/50 bg-ivory/40 pl-4 py-2 italic text-muted/80 my-3">
          {splitInline(quoted.join(" "), citations, caseId)}
        </blockquote>
      );
      continue;
    }

    if (line.trim().startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(lines[i].trim().slice(1, -1).split("|").map((cell) => cell.trim()));
        i++;
      }
      if (rows.length >= 2) {
        nodes.push(<Table key={String(nodes.length)} rows={rows} citations={citations} caseId={caseId} />);
      }
      continue;
    }

    const unordered = line.match(/^(\s*)([-*+])\s+(.*)$/);
    const ordered = line.match(/^(\s*)(\d+)\.\s+(.*)$/);
    if (unordered || ordered) {
      const isOrdered = Boolean(ordered);
      const itemRe = isOrdered ? /^(\s*)(\d+)\.\s+(.*)$/ : /^(\s*)([-*+])\s+(.*)$/;
      const items: string[] = [];
      while (i < lines.length) {
        const m = lines[i].match(itemRe);
        if (!m) break;
        items.push(m[3]);
        i++;
      }
      const Tag = isOrdered ? "ol" : "ul";
      nodes.push(
        <Tag key={String(nodes.length)} className={cn(isOrdered ? "list-decimal" : "list-disc", "list-inside space-y-1 mt-2 mb-3 text-ink pl-4")}>
          {items.map((text, index) => (
            <li key={String(index)} className="leading-relaxed">{splitInline(text, citations, caseId)}</li>
          ))}
        </Tag>
      );
      continue;
    }

    if (line.trim()) {
      const paragraph: string[] = [];
      while (i < lines.length) {
        const cur = lines[i];
        if (!cur.trim()) break;
        if (cur.match(/^```/) || cur.trim().startsWith("|") || cur.match(/^(#{1,6})\s/) || cur.startsWith("> ") || cur.match(/^(\s*)([-*+]|\d+)\.\s/)) {
          break;
        }
        paragraph.push(cur);
        i++;
      }
      nodes.push(<p key={String(nodes.length)} className="leading-relaxed text-ink">{splitInline(paragraph.join(" "), citations, caseId)}</p>);
      continue;
    }

    i++;
  }
  return nodes;
}

/* ------------------------------------------------------------------ public */

export function SafeMarkdown({
  markdown,
  citations,
  caseId,
}: {
  markdown: string;
  citations: Citation[];
  caseId?: string;
}): ReactNode {
  if (!markdown || !markdown.trim()) return null;
  const citationMap = new Map<string, Citation>(citations.map((citation) => [citation.label || citation.id, citation]));
  return <div className="space-y-3">{renderBlocks(markdown, citationMap, caseId)}</div>;
}
