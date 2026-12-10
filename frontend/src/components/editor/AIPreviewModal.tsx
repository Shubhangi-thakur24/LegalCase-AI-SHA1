import React from "react";
import { Check, Sparkles, X } from "lucide-react";

interface AIPreviewModalProps {
  open: boolean;
  actionLabel: string;
  originalText: string;
  suggestedText: string;
  onReplace: () => void;
  onInsertBelow: () => void;
  onDiscard: () => void;
}

export const AIPreviewModal: React.FC<AIPreviewModalProps> = ({
  open,
  actionLabel,
  originalText,
  suggestedText,
  onReplace,
  onInsertBelow,
  onDiscard,
}) => {
  if (!open) return null;

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="ai-preview-title" className="lc-backdrop fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="lc-dialog w-full max-w-2xl rounded-xl border border-line bg-paper p-6 shadow-paper-lg">
        <div className="flex items-center justify-between border-b border-line pb-3">
          <h3 id="ai-preview-title" className="flex items-center gap-2 font-serif text-lg font-semibold text-ink">
            <Sparkles className="h-4 w-4 text-brass" />
            AI Preview — {actionLabel}
          </h3>
          <button type="button" onClick={onDiscard} aria-label="Discard AI preview" className="rounded p-1 text-muted hover:bg-ivory">
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mt-2 text-xs text-muted">
          Review the AI suggestion below before modifying your document.
        </p>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          <div className="rounded border border-line bg-ivory/40 p-3">
            <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-muted">Original Selection</p>
            <div className="max-h-56 overflow-y-auto whitespace-pre-wrap text-xs text-ink">{originalText}</div>
          </div>
          <div className="rounded border border-brass/50 bg-white p-3">
            <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-courtroom">Suggested Output</p>
            <div className="max-h-56 overflow-y-auto whitespace-pre-wrap text-xs text-ink">{suggestedText}</div>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap justify-end gap-2 border-t border-line pt-4">
          <button
            type="button"
            onClick={onDiscard}
            className="rounded border border-line bg-white px-3.5 py-2 text-xs font-semibold text-ink hover:bg-ivory"
          >
            Discard
          </button>
          <button
            type="button"
            onClick={onInsertBelow}
            className="rounded border border-courtroom bg-white px-3.5 py-2 text-xs font-semibold text-courtroom hover:bg-copper-soft"
          >
            Insert Below
          </button>
          <button
            type="button"
            onClick={onReplace}
            className="inline-flex items-center gap-1.5 rounded bg-courtroom px-4 py-2 text-xs font-semibold text-white hover:bg-courtroom-deep"
          >
            <Check className="h-3.5 w-3.5" />
            Replace Selection
          </button>
        </div>
      </div>
    </div>
  );
};
