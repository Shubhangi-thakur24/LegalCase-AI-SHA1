import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { cn } from "@/utils/cn";
import { ARTICLES, CASES, CONSTITUTION, CONSTITUTION_PUBLICATION } from "@/content/legalReferences";
import { EASE, useMotionSafe } from "@/components/ui/Motion";

/**
 * The hero visual is the product itself: a reading surface showing verbatim
 * constitutional text, a highlighted passage, and the interpretation that rests
 * on it, with its source. Nothing here is a photograph or a mock screenshot.
 *
 * It cycles between two passages. The cycle pauses when the tab is hidden and
 * is disabled when the user prefers reduced motion.
 */

const STEP_MS = 5600;

interface Step {
  article: keyof typeof ARTICLES;
  /** Exact substring of the article text to highlight. Asserted at module load. */
  highlight: string;
  interpretation: string;
  source: (typeof CASES)[keyof typeof CASES];
}

const STEPS: Step[] = [
  {
    article: "21",
    highlight: "procedure established by law",
    interpretation: "Life or personal liberty may be curtailed only by a procedure established by law.",
    source: CASES.manekaGandhi,
  },
  {
    article: "22(2)",
    highlight: "produced before the nearest magistrate within a period of twenty-four hours",
    interpretation: "A person who is arrested must be produced before the nearest magistrate within twenty-four hours.",
    source: CASES.dkBasu,
  },
];

for (const step of STEPS) {
  if (!ARTICLES[step.article].text.includes(step.highlight)) {
    throw new Error(`HeroDocument: highlight is not a substring of Article ${step.article}`);
  }
}

function splitAround(text: string, needle: string): [string, string, string] {
  const i = text.indexOf(needle);
  return [text.slice(0, i), needle, text.slice(i + needle.length)];
}

export default function HeroDocument({ entranceReady = true }: { entranceReady?: boolean }) {
  const safe = useMotionSafe();
  const [index, setIndex] = useState(0);
  const cycling = safe && entranceReady;

  useEffect(() => {
    if (!cycling) return;
    let timer = 0;
    const start = () => {
      window.clearInterval(timer);
      timer = window.setInterval(() => setIndex((i) => (i + 1) % STEPS.length), STEP_MS);
    };
    const onVisibility = () => (document.hidden ? window.clearInterval(timer) : start());
    start();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [cycling]);

  const active = STEPS[index];

  return (
    <div
      className="relative flex h-full w-full flex-col bg-paper text-ink"
      role="img"
      aria-label={`Reading surface showing Article ${active.article} of the Constitution of India with the passage "${active.highlight}" highlighted and an interpretation citing ${active.source.title}.`}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-4 border-b border-line px-6 pb-3.5 pt-6 sm:px-7">
        <div className="min-w-0">
          <p className="text-[9.5px] font-semibold uppercase tracking-[0.2em] text-muted">{CONSTITUTION.title}</p>
          <p className="mt-1 truncate font-serif text-[15px] italic leading-snug text-ink">{CONSTITUTION.partIII}</p>
        </div>
        <AnimatePresence mode="wait" initial={false}>
          <motion.span
            key={active.article}
            initial={safe ? { opacity: 0, y: -4 } : false}
            animate={{ opacity: 1, y: 0 }}
            exit={safe ? { opacity: 0, y: 4 } : undefined}
            transition={{ duration: 0.3, ease: EASE }}
            className="shrink-0 font-serif text-[13px] italic text-muted"
          >
            Art. {active.article}
          </motion.span>
        </AnimatePresence>
      </div>

      {/* Body */}
      <div className="flex-1 space-y-4 px-6 pt-4 font-serif text-[14px] leading-[1.72] text-ink/90 sm:px-7 sm:text-[14.5px]">
        {STEPS.map((step, i) => {
          const article = ARTICLES[step.article];
          const [before, hit, after] = splitAround(article.text, step.highlight);
          const on = i === index;
          return (
            <div key={step.article}>
              <p className="text-[12.5px] text-muted">
                {article.number}. {article.heading}.
              </p>
              <p className="mt-1">
                {before}
                <span className="relative inline">
                  <motion.span
                    aria-hidden
                    className="absolute -inset-x-0.5 -inset-y-[1px] -z-0 origin-left bg-brass/30"
                    initial={false}
                    animate={{ scaleX: on ? 1 : 0, opacity: on ? 1 : 0 }}
                    transition={{ duration: safe ? 0.7 : 0, ease: EASE }}
                  />
                  <span className="relative z-10">{hit}</span>
                  <motion.span
                    aria-hidden
                    initial={false}
                    animate={{ opacity: on ? 1 : 0, scale: on ? 1 : 0.6 }}
                    transition={{ duration: safe ? 0.35 : 0, delay: safe && on ? 0.5 : 0, ease: EASE }}
                    className={cn(
                      "relative z-10 ml-1 inline-grid h-[18px] w-[18px] -translate-y-[2px] place-items-center rounded-full border font-sans text-[9.5px] font-semibold",
                      "border-copper bg-copper text-paper"
                    )}
                  >
                    {i + 1}
                  </motion.span>
                </span>
                {after}
              </p>
            </div>
          );
        })}
      </div>

      {/* Interpretation card */}
      <div className="px-6 pb-6 pt-4 sm:px-7">
        <div className="relative border-t border-line pt-4">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={active.article}
              initial={safe ? { opacity: 0, y: 8 } : false}
              animate={{ opacity: 1, y: 0 }}
              exit={safe ? { opacity: 0, y: -6 } : undefined}
              transition={{ duration: 0.4, ease: EASE, delay: safe ? 0.25 : 0 }}
              className="border-l-2 border-copper bg-copper-soft/60 px-4 py-3"
            >
              <p className="text-[9.5px] font-bold uppercase tracking-[0.16em] text-copper">AI interpretation</p>
              <p className="mt-1.5 font-serif text-[14px] leading-snug text-ink">{active.interpretation}</p>
              <p className="mt-2.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[10.5px] text-muted">
                <span className="inline-grid h-[16px] w-[16px] place-items-center rounded-full border border-copper bg-copper font-sans text-[9px] font-semibold text-paper" aria-hidden>
                  {index + 1}
                </span>
                <span className="font-semibold text-ink">{active.source.title}</span>
                <span>{active.source.citation}</span>
              </p>
            </motion.div>
          </AnimatePresence>
        </div>

        <div className="mt-4 flex items-center justify-between gap-3">
          <p className="truncate text-[10px] uppercase tracking-[0.14em] text-muted">
            Source: {CONSTITUTION_PUBLICATION.publisher}
          </p>
          <div className="flex shrink-0 items-center gap-1.5" aria-hidden>
            {STEPS.map((s, i) => (
              <span
                key={s.article}
                className={cn("h-1 w-5 transition-colors duration-500", i === index ? "bg-copper" : "bg-line")}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
