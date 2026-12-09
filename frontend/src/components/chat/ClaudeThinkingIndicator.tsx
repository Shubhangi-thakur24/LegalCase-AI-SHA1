import { useEffect, useState } from "react";
import { ChevronDown, CheckCircle2, LoaderCircle, Sparkles } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";

interface Props {
  isGenerating?: boolean;
  durationSeconds?: number;
  language?: string;
  role?: string;
  prompt?: string;
  progress?: string[];
  defaultExpanded?: boolean;
  className?: string;
  compact?: boolean;
}

function progressLabel(step: string, hindi: boolean) {
  if (step === "planning") return hindi ? "प्रश्न का वर्गीकरण और स्रोत चयन" : "Classified the question and selected research sources";
  if (step === "retrieving_case_documents") return hindi ? "मामले के दस्तावेज़ और कानूनी स्रोत खोजे जा रहे हैं" : "Searching case documents and legal sources";
  if (step === "tavily_search_started") return hindi ? "वेब और आधिकारिक कानूनी पोर्टल खोजे जा रहे हैं" : "Searching official legal portals and live web sources";
  if (step === "tavily_search_completed") return hindi ? "लाइव वेब कानूनी स्रोत प्राप्त हुए" : "Retrieved live web legal sources";
  if (step === "local_retrieval_completed") return hindi ? "मामले के अपलोड किए गए दस्तावेज़ जाँचे गए" : "Retrieved matching case document passages";
  if (step === "fusion_completed") return hindi ? "स्थानीय और वेब साक्ष्यों का मिलान किया गया" : "Ranked and fused local + web evidence";
  if (step === "synthesis_started" || step === "generating_realtime_answer") return hindi ? "प्रमाण-आधारित कानूनी उत्तर तैयार किया जा रहा है" : "Synthesizing grounded legal answer";
  if (step === "streaming_answer") return hindi ? "उत्तर लिखना शुरू किया" : "Started streaming the answer";
  if (step.startsWith("verifying_citations:")) {
    const count = step.split(":")[1] || "0";
    return hindi ? `उद्धरणों की जाँच की (${count} साक्ष्य)` : `Checked citations (${count} evidence items)`;
  }
  if (step.startsWith("verified_citations:")) {
    const count = step.split(":")[1] || "0";
    return hindi ? `उत्तर में ${count} उद्धरण सत्यापित किए गए` : `Verified ${count} inline citations against retrieved evidence`;
  }
  if (step.startsWith("sources:")) {
    const count = Number(step.split(":")[1]) || 0;
    return hindi
      ? (count ? `${count} स्रोत उत्तर से जोड़े गए` : "कोई समर्थक स्रोत नहीं मिला")
      : (count ? `${count} sources attached to the answer` : "No supporting sources were found");
  }
  return step.replace(/_/g, " ");
}

export function ClaudeThinkingIndicator({
  isGenerating = false,
  durationSeconds,
  language = "en",
  role = "",
  prompt = "",
  progress = [],
  defaultExpanded = isGenerating,
  className = "",
  compact = false,
}: Props) {
  const [expanded, setExpanded] = useState(defaultExpanded);
  const [elapsed, setElapsed] = useState(0);
  const reduceMotion = useReducedMotion();
  const hindi = language === "hi";

  useEffect(() => {
    if (!isGenerating) {
      if (durationSeconds != null) setElapsed(durationSeconds);
      return;
    }
    const start = Date.now();
    const timer = window.setInterval(() => setElapsed((Date.now() - start) / 1000), 100);
    return () => window.clearInterval(timer);
  }, [isGenerating, durationSeconds]);

  const time = (durationSeconds ?? elapsed).toFixed(1);
  return (
    <div aria-busy={isGenerating || undefined} className={`rounded-xl border border-amber-200/70 bg-amber-50/50 ${className}`}>
      {isGenerating && <span role="status" aria-live="polite" className="sr-only">{hindi ? "शोध जारी है" : "Legal research in progress"}</span>}
      {isGenerating && <div className="h-0.5 overflow-hidden rounded-t-xl bg-amber-100"><motion.div className="h-full w-2/5 bg-amber-500" animate={reduceMotion ? undefined : { x: ["-100%", "300%"] }} transition={{ duration: 1.8, repeat: Infinity, ease: "linear" }} /></div>}
      <button type="button" onClick={() => setExpanded(!expanded)} aria-expanded={expanded} className={`flex w-full items-center justify-between gap-3 text-left hover:bg-amber-100/30 ${compact ? "px-3 py-2 text-xs" : "px-3.5 py-2.5 text-[12.5px]"}`}>
        <span className="flex min-w-0 items-center gap-2 text-stone-700">
          {isGenerating ? <LoaderCircle className="h-4 w-4 shrink-0 animate-spin text-amber-700 motion-reduce:animate-none" aria-hidden /> : <Sparkles className="h-4 w-4 shrink-0 text-amber-700" aria-hidden />}
          <span className="font-semibold text-amber-950">{isGenerating ? (hindi ? `शोध जारी है (${time}s)` : `Researching (${time}s)`) : (hindi ? `शोध गतिविधि · ${time}s` : `Research activity · ${time}s`)}</span>
          {role && <span className="rounded-full bg-amber-200/80 px-2 py-0.5 text-[10px]">{role}</span>}
          {isGenerating && <span className="flex items-center gap-0.5" aria-label={hindi ? "टाइप कर रहा है" : "Working"}>{[0, 1, 2].map((dot) => <motion.span key={dot} className="h-1 w-1 rounded-full bg-amber-700" animate={reduceMotion ? undefined : { opacity: [0.25, 1, 0.25], y: [0, -2, 0] }} transition={{ duration: 0.9, delay: dot * 0.15, repeat: Infinity }} />)}</span>}
        </span>
        <span className="flex shrink-0 items-center gap-1 text-[11px] text-stone-500">{expanded ? (hindi ? "छिपाएँ" : "Hide") : (hindi ? "देखें" : "View")}<ChevronDown className={`h-3.5 w-3.5 transition-transform ${expanded ? "rotate-180" : ""}`} aria-hidden /></span>
      </button>
      <AnimatePresence initial={false}>
        {expanded && <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden border-t border-amber-200/60 px-3.5 py-3">
          {prompt.trim() && <p className="mb-3 line-clamp-3 border-l-2 border-amber-400 pl-2 text-[12px] text-stone-700"><span className="font-semibold">{hindi ? "आपका प्रश्न: " : "Your prompt: "}</span>{prompt}</p>}
          {progress.length ? <ol className="space-y-2 text-[12px] text-stone-700">{progress.map((step, index) => <li key={`${index}-${step}`} className="flex items-start gap-2"><CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden />{progressLabel(step, hindi)}</li>)}</ol> : <p className="text-[12px] text-stone-600">{hindi ? "शोध सेवा से अपडेट की प्रतीक्षा है…" : "Waiting for live updates from the research service…"}</p>}
        </motion.div>}
      </AnimatePresence>
    </div>
  );
}
