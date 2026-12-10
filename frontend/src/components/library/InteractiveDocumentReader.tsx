import React, { useState } from "react";
import { Copy, ExternalLink, ShieldCheck, Scale, X, Check } from "lucide-react";
import { LegalCatalogItem } from "../../api/library";

export interface InteractiveDocumentReaderProps {
  item: LegalCatalogItem & {
    sourceUrl?: string;
    officialUrl?: string;
  };
  onClose?: () => void;
  onCiteInEditor?: (citation: string) => void;
}

export const InteractiveDocumentReader: React.FC<InteractiveDocumentReaderProps> = ({
  item,
  onClose,
  onCiteInEditor,
}) => {
  const [copied, setCopied] = useState(false);
  const sourceUrl = item.sourceUrl || item.officialUrl || item.source_url;

  const handleCopyCitation = async () => {
    const citation = item.neutral_citation || item.citation_or_number || item.title;
    try {
      await navigator.clipboard.writeText(citation);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
      onCiteInEditor?.(citation);
    } catch {
      // fallback
    }
  };

  return (
    <div className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
      <div className="lc-dialog flex h-[85vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl">
        <header className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-2">
            <Scale className="h-5 w-5 text-indigo-600" />
            <h3 className="font-serif text-base font-bold text-slate-900">{item.title}</h3>
            <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700">
              <ShieldCheck className="h-3.5 w-3.5" />
              Official Record
            </span>
          </div>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <X className="h-5 w-5" />
            </button>
          )}
        </header>

        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-6 py-2.5">
          <div className="flex items-center gap-2 text-xs text-slate-600">
            {sourceUrl ? (
              <a
                href={sourceUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-mono text-indigo-600 hover:underline"
              >
                <span>Official Document Source</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            ) : (
              <span>Verified In-Situ Record</span>
            )}
          </div>

          <button
            type="button"
            onClick={handleCopyCitation}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-600" />
                <span>Cited</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" />
                <span>Cite in Editor</span>
              </>
            )}
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 font-serif text-sm leading-relaxed text-slate-800 whitespace-pre-wrap">
          {item.full_text || item.excerpt || "No document body available."}
        </div>
      </div>
    </div>
  );
};
