import {
  MessageSquare,
  Copy,
  Scale,
  Sparkles,
} from "lucide-react";

export type HighlightColor = "yellow" | "green" | "blue" | "pink" | "orange";

interface ReaderContextToolbarProps {
  rect: DOMRect;
  selectedText: string;
  onHighlight: (color: HighlightColor) => void;
  onAddNote: () => void;
  onCopy: () => void;
  onCrossReference: () => void;
  onAIExplain: () => void;
}

export function ReaderContextToolbar({
  rect,
  selectedText,
  onHighlight,
  onAddNote,
  onCopy,
  onCrossReference,
  onAIExplain,
}: ReaderContextToolbarProps) {
  const top = Math.max(10, rect.top - 50);
  const left = Math.max(10, rect.left + rect.width / 2 - 160);

  return (
    <div
      role="toolbar"
      aria-label="Selection toolbar"
      className="fixed z-50 flex items-center gap-1.5 rounded-full border border-line bg-navy/95 px-3 py-1.5 shadow-paper-lg text-ivory backdrop-blur-xs animate-in zoom-in-95 duration-150"
      style={{ top, left }}
    >
      {/* 5 Legal Highlight Colors */}
      <div className="flex items-center gap-1 pr-1 border-r border-ivory/20">
        <button
          type="button"
          onClick={() => onHighlight("yellow")}
          className="h-5 w-5 rounded-full bg-yellow-300 transition-transform hover:scale-125 border border-yellow-400"
          title="Highlight Yellow (Important)"
        />
        <button
          type="button"
          onClick={() => onHighlight("green")}
          className="h-5 w-5 rounded-full bg-emerald-400 transition-transform hover:scale-125 border border-emerald-500"
          title="Highlight Green (Key Principle)"
        />
        <button
          type="button"
          onClick={() => onHighlight("blue")}
          className="h-5 w-5 rounded-full bg-sky-400 transition-transform hover:scale-125 border border-sky-500"
          title="Highlight Blue (Research Reference)"
        />
        <button
          type="button"
          onClick={() => onHighlight("pink")}
          className="h-5 w-5 rounded-full bg-rose-400 transition-transform hover:scale-125 border border-rose-500"
          title="Highlight Pink (Critical Issue)"
        />
        <button
          type="button"
          onClick={() => onHighlight("orange")}
          className="h-5 w-5 rounded-full bg-amber-400 transition-transform hover:scale-125 border border-amber-500"
          title="Highlight Orange (Follow-up Required)"
        />
      </div>

      {/* Action Buttons */}
      <button
        type="button"
        onClick={onAddNote}
        className="flex items-center gap-1 px-2 py-0.5 text-[11px] font-semibold text-ivory hover:text-brass transition-colors"
        title={`Add Note for "${selectedText.slice(0, 30)}..."`}
      >
        <MessageSquare className="h-3.5 w-3.5" />
        Note
      </button>

      <button
        type="button"
        onClick={onCopy}
        className="flex items-center gap-1 px-2 py-0.5 text-[11px] font-semibold text-ivory hover:text-brass transition-colors"
        title="Copy Selected Text"
      >
        <Copy className="h-3.5 w-3.5" />
        Copy
      </button>

      <button
        type="button"
        onClick={onCrossReference}
        className="flex items-center gap-1 px-2 py-0.5 text-[11px] font-semibold text-ivory hover:text-brass transition-colors"
        title="Find Related Cases & Provisions"
      >
        <Scale className="h-3.5 w-3.5" />
        Cross-Ref
      </button>

      <button
        type="button"
        onClick={onAIExplain}
        className="flex items-center gap-1 rounded-full bg-brass/30 px-2.5 py-0.5 text-[11px] font-semibold text-ivory hover:bg-brass hover:text-ink transition-all"
        title="AI Legal Explanation with Citations"
      >
        <Sparkles className="h-3.5 w-3.5 text-brass" />
        Explain
      </button>
    </div>
  );
}
