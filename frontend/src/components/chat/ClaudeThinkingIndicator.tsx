import React, { useState, useEffect } from "react";
import { ChevronDown, CheckCircle2, Sparkles, Scale, BookOpen, FileCheck2 } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

export interface ThinkingStep {
  id: string;
  title: string;
  detail: string;
  icon?: React.ComponentType<{ className?: string }>;
}

export function getLegalProcessingSteps(language: string = "en"): ThinkingStep[] {
  const isHindi = language === "hi";

  return [
    {
      id: "intent",
      title: isHindi
        ? "विधिक वर्गीकरण एवं धारा विश्लेषण"
        : "Classifying Query Intent & Statutory Framework",
      detail: isHindi
        ? "BNS, BNSS, IPC धाराओं एवं विधिक तत्वों का वर्गीकरण"
        : "Analyzing archetype, mapping BNS 2023 / IPC ingredients & legal elements",
      icon: Scale,
    },
    {
      id: "retrieval",
      title: isHindi
        ? "अभिलेखीय साक्ष्य एवं संदर्भ खोज"
        : "Scanning Case Records & Verified Passages",
      detail: isHindi
        ? "अधिकृत केस दस्तावेजों एवं साक्ष्य उद्धरणों [S1], [S2] का सत्यापन"
        : "Retrieving case filings, extracting evidence anchors & validating citations",
      icon: FileCheck2,
    },
    {
      id: "precedents",
      title: isHindi
        ? "न्यायिक दृष्टांत एवं नज़ीरें"
        : "Correlating Landmark Precedents & Legal Doctrines",
      detail: isHindi
        ? "सर्वोच्च व उच्च न्यायालय के बाध्यकारी निर्णयों एवं अनुपात का मिलान"
        : "Cross-referencing binding Supreme Court / High Court ratios & doctrines",
      icon: BookOpen,
    },
    {
      id: "synthesis",
      title: isHindi
        ? "विधिक विश्लेषण एवं प्रारूपण"
        : "Synthesizing Grounded Legal Analysis",
      detail: isHindi
        ? "साक्ष्यों पर आधारित विधिक विश्लेषण व अनुवर्ती प्रश्न तैयार किए जा रहे हैं"
        : "Structuring factual analysis, cross-examination gaps & next inquiries",
      icon: Sparkles,
    },
  ];
}

interface ClaudeThinkingIndicatorProps {
  isGenerating?: boolean;
  durationSeconds?: number;
  language?: string;
  defaultExpanded?: boolean;
  className?: string;
  compact?: boolean;
}

export function ClaudeThinkingIndicator({
  isGenerating = false,
  durationSeconds,
  language = "en",
  defaultExpanded = isGenerating,
  className = "",
  compact = false,
}: ClaudeThinkingIndicatorProps) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);
  const [elapsed, setElapsed] = useState(0);

  const steps = getLegalProcessingSteps(language);
  const isHindi = language === "hi";

  // Live timer while generating
  useEffect(() => {
    if (!isGenerating) {
      if (durationSeconds != null) {
        setElapsed(durationSeconds);
      }
      return;
    }

    const start = Date.now();
    const interval = setInterval(() => {
      setElapsed((Date.now() - start) / 1000);
    }, 100);

    return () => clearInterval(interval);
  }, [isGenerating, durationSeconds]);

  // Determine which step is currently active based on elapsed time during generation
  const activeStepIndex = isGenerating
    ? elapsed < 1.3
      ? 0
      : elapsed < 2.9
      ? 1
      : elapsed < 4.4
      ? 2
      : 3
    : steps.length; // all completed when done

  const displayTime = durationSeconds != null ? durationSeconds.toFixed(1) : elapsed.toFixed(1);

  return (
    <div
      className={`rounded-xl border border-amber-200/70 bg-gradient-to-b from-amber-50/50 via-stone-50/40 to-amber-50/30 transition-all ${className}`}
    >
      {/* Animated Top Shimmer Line while generating */}
      {isGenerating && (
        <div className="relative h-0.5 w-full overflow-hidden rounded-t-xl bg-amber-100/60">
          <motion.div
            className="absolute inset-y-0 h-full w-2/5 bg-gradient-to-r from-transparent via-amber-500 to-transparent"
            animate={{ x: ["-100%", "300%"] }}
            transition={{ duration: 1.8, repeat: Infinity, ease: "linear" }}
          />
        </div>
      )}

      {/* Header bar / Toggle Button */}
      <button
        type="button"
        onClick={() => setIsExpanded(!isExpanded)}
        className={`flex w-full items-center justify-between gap-3 text-left transition-colors hover:bg-amber-100/30 ${
          compact ? "px-3 py-2 text-xs" : "px-3.5 py-2.5 text-[12.5px]"
        }`}
        aria-expanded={isExpanded}
      >
        <div className="flex items-center gap-2">
          {/* Animated Glowing Spark / Pulse icon */}
          <div className="relative flex h-4 w-4 shrink-0 items-center justify-center">
            {isGenerating ? (
              <>
                <motion.span
                  className="absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-60"
                  animate={{ scale: [1, 1.4, 1], opacity: [0.6, 0.2, 0.6] }}
                  transition={{ duration: 1.5, repeat: Infinity, ease: "easeInOut" }}
                />
                <Sparkles className="relative h-3.5 w-3.5 text-amber-700 animate-pulse" />
              </>
            ) : (
              <Sparkles className="h-3.5 w-3.5 text-amber-600/80" />
            )}
          </div>

          <div className="flex items-center gap-1.5 font-medium text-stone-700">
            {isGenerating ? (
              <span>
                {isHindi
                  ? `विश्लेषण प्रक्रिया जारी है (${displayTime}s)...`
                  : `Thinking (${displayTime}s)...`}
              </span>
            ) : (
              <span>
                {isHindi
                  ? `विधिक विचारणा पूर्ण (${displayTime}s · ${steps.length} चरण)`
                  : `Thought for ${displayTime}s · ${steps.length} processing steps`}
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-1.5 text-stone-400">
          <span className="text-[11px] font-normal tracking-wide">
            {isExpanded ? (isHindi ? "छिपाएं" : "Collapse") : (isHindi ? "देखें" : "Expand")}
          </span>
          <ChevronDown
            className={`h-3.5 w-3.5 transition-transform duration-200 ${
              isExpanded ? "rotate-180" : ""
            }`}
          />
        </div>
      </button>

      {/* Expandable Processing Steps Body */}
      <AnimatePresence initial={false}>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.22, ease: "easeOut" }}
            className="overflow-hidden border-t border-amber-200/50 px-3.5 py-3"
          >
            <div className="space-y-3">
              {steps.map((step, idx) => {
                const isCompleted = isGenerating ? idx < activeStepIndex : true;
                const isActive = isGenerating && idx === activeStepIndex;
                const isPending = isGenerating && idx > activeStepIndex;

                const IconComponent = step.icon || Sparkles;

                return (
                  <div key={step.id} className="relative flex items-start gap-2.5">
                    {/* Connecting line between steps */}
                    {idx < steps.length - 1 && (
                      <span
                        className={`absolute left-[11px] top-6 h-full w-[1.5px] transition-colors duration-300 ${
                          isCompleted ? "bg-emerald-300" : "bg-stone-200"
                        }`}
                      />
                    )}

                    {/* Step Status Icon / Badge */}
                    <div className="relative z-10 flex h-5 w-5 shrink-0 items-center justify-center">
                      {isCompleted ? (
                        <CheckCircle2 className="h-4 w-4 text-emerald-600 transition-transform duration-300" />
                      ) : isActive ? (
                        <div className="relative flex h-4 w-4 items-center justify-center">
                          <motion.div
                            className="absolute h-4 w-4 rounded-full border-2 border-amber-500 border-t-transparent"
                            animate={{ rotate: 360 }}
                            transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                          />
                          <span className="h-1.5 w-1.5 rounded-full bg-amber-600" />
                        </div>
                      ) : (
                        <span className="h-2.5 w-2.5 rounded-full border border-stone-300 bg-white" />
                      )}
                    </div>

                    {/* Step Title & Detail */}
                    <div className="flex-1 min-w-0 pt-0.5">
                      <div className="flex items-center gap-1.5">
                        <IconComponent
                          className={`h-3 w-3 shrink-0 ${
                            isActive
                              ? "text-amber-700"
                              : isCompleted
                              ? "text-emerald-700"
                              : "text-stone-400"
                          }`}
                        />
                        <p
                          className={`text-[12px] font-semibold leading-tight ${
                            isActive
                              ? "text-amber-950 font-bold"
                              : isCompleted
                              ? "text-stone-700"
                              : "text-stone-400"
                          }`}
                        >
                          {step.title}
                        </p>
                      </div>

                      {(isActive || isCompleted) && (
                        <motion.p
                          initial={{ opacity: 0, y: -2 }}
                          animate={{ opacity: 1, y: 0 }}
                          className={`mt-0.5 text-[11px] leading-relaxed ${
                            isActive ? "text-amber-800/90 font-medium" : "text-stone-500"
                          }`}
                        >
                          {step.detail}
                        </motion.p>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
