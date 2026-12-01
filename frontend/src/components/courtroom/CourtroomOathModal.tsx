import { useState } from "react";
import { BookOpen, Gavel, ShieldCheck, X } from "lucide-react";
import { Button } from "@/components/ui/Button";

interface CourtroomOathModalProps {
  isOpen: boolean;
  side: "petitioner" | "respondent";
  caseTitle: string;
  onConfirm: (counselName: string) => void;
  onCancel: () => void;
}

const GITA_TEXT = {
  deva: "अनुद्वेगकरं वाक्यं सत्यं प्रियहितं च यत् ।\nस्वाध्यायाभ्यसनं चैव वाङ्मयस्तप उच्यते ॥",
  translit:
    "anudvega-karaṁ vākyaṁ satyaṁ priya-hitaṁ ca yat | svādhyāyābhyasanaṁ caiva vāṅ-mayaṁ tapa ucyate ||",
  translation:
    "Speech that does not agitate, that is truthful, agreeable and beneficial — and the regular study of what has been learnt: that is called the austerity of speech.",
  cite: "Bhagavad Gītā 17.15 / Oaths Act, 1969",
};

export function CourtroomOathModal({
  isOpen,
  side,
  caseTitle,
  onConfirm,
  onCancel,
}: CourtroomOathModalProps) {
  const [counselName, setCounselName] = useState("Counsel");
  const [sworn, setSworn] = useState(true);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-navy/80 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="oath-title"
    >
      <div className="paper-sheet relative w-full max-w-lg overflow-hidden rounded-[4px] border border-brass/60 p-6 shadow-2xl sm:p-8">
        <button
          type="button"
          onClick={onCancel}
          className="absolute right-4 top-4 text-muted transition hover:text-ink"
          aria-label="Close"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="flex items-center gap-2 text-brass">
          <Gavel className="h-4 w-4" />
          <span className="text-[10px] font-bold uppercase tracking-[0.16em]">
            BAR PROTOCOL · STAGE 1
          </span>
        </div>

        <h2 id="oath-title" className="mt-2 font-serif text-2xl font-bold text-ink">
          Solemn Affirmation Before The Bar
        </h2>

        <p className="mt-1 text-xs text-muted">
          Appearing for the <span className="font-semibold text-brass uppercase">{side}</span> in matter:{" "}
          <span className="italic text-ink">{caseTitle}</span>.
        </p>

        {/* Verse card */}
        <div className="mt-5 rounded border border-brass/35 bg-ivory p-4 text-center">
          <p className="whitespace-pre-line font-serif text-[15px] font-medium leading-relaxed text-ink/90">
            {GITA_TEXT.deva}
          </p>
          <p className="mt-2 font-mono text-[11px] italic text-muted">
            {GITA_TEXT.translit}
          </p>
          <p className="mt-2 text-xs leading-relaxed text-ink/80 border-t border-line/60 pt-2">
            “{GITA_TEXT.translation}”
          </p>
          <div className="mt-2 flex items-center justify-center gap-1 text-[10px] font-bold uppercase tracking-wider text-brass">
            <BookOpen className="h-3 w-3" />
            <span>{GITA_TEXT.cite}</span>
          </div>
        </div>

        {/* Counsel name input */}
        <div className="mt-5 space-y-1.5">
          <label htmlFor="counsel-name" className="text-xs font-semibold text-ink">
            Counsel Full Name
          </label>
          <input
            id="counsel-name"
            type="text"
            value={counselName}
            onChange={(e) => setCounselName(e.target.value)}
            placeholder="e.g. Learned Senior Advocate"
            className="w-full rounded border border-line bg-paper px-3 py-2 text-sm text-ink outline-none transition focus:border-brass"
          />
        </div>

        {/* Checkbox affirmation */}
        <label className="mt-4 flex items-start gap-2.5 cursor-pointer">
          <input
            type="checkbox"
            checked={sworn}
            onChange={(e) => setSworn(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-line text-brass focus:ring-brass"
          />
          <span className="text-xs leading-snug text-ink/85">
            I solemnly affirm that my submissions shall be grounded in authentic law, truth, and respect for the Court, upholding the canons of legal ethics.
          </span>
        </label>

        {/* Actions */}
        <div className="mt-6 flex items-center justify-end gap-3 border-t border-line pt-4">
          <Button type="button" variant="ghost" size="sm" onClick={onCancel}>
            Skip Affirmation
          </Button>
          <Button
            type="button"
            variant="primary"
            size="sm"
            disabled={!sworn}
            onClick={() => onConfirm(counselName.trim() || "Counsel")}
            leadingIcon={<ShieldCheck className="h-4 w-4" />}
          >
            Affirm & Enter Chamber
          </Button>
        </div>
      </div>
    </div>
  );
}
