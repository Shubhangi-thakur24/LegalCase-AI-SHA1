import { useRef, useState } from "react";
import { AnimatePresence, motion, useScroll, useTransform } from "framer-motion";
import courtroomImg from "@/assets/courtroom-interior.jpg";
import { cn } from "@/utils/cn";
import { EASE, FlipReveal, SectionHeading, useMotionSafe } from "./ui/Motion";

/**
 * The hearing is shown as a structure — who speaks, what each phase requires and
 * how it is evaluated. No arguments or scores are invented: in a live simulation
 * both come from the session itself.
 */
const phases = [
  {
    key: "opening",
    label: "Opening Argument",
    speaker: "Counsel (you)",
    side: "left" as const,
    text: "Set out your position from the record. Cite the passages you rely on by page and paragraph, and the provisions that govern them.",
    cites: ["Document passages", "Provisions"],
  },
  {
    key: "counter",
    label: "Counterargument",
    speaker: "Opposing Counsel (AI)",
    side: "right" as const,
    text: "Opposing counsel tests your position against the same record. Consider whether your evidence supports the point you are making.",
    cites: ["Document passages", "Retrieved cases"],
  },
  {
    key: "rebuttal",
    label: "Rebuttal",
    speaker: "Counsel (you)",
    side: "left" as const,
    text: "Respond to the specific points raised rather than restating your opening. Point to the passage that answers each one.",
    cites: ["Document passages"],
  },
  {
    key: "evaluation",
    label: "Evaluation",
    speaker: "Evaluator (AI)",
    side: "center" as const,
    text: "The evaluator reviews the structure, evidence and responsiveness of each submission. Feedback concerns reasoning, not a verdict.",
    cites: [],
  },
];

const criteria = [
  ["Use of evidence", "Passages cited by page and paragraph"],
  ["Structure and clarity", "A submission the bench can follow"],
  ["Responsiveness", "Answers the point actually made"],
  ["Legal grounding", "Provisions and precedent, correctly applied"],
] as const;

export default function Courtroom() {
  const [i, setI] = useState(0);
  const safe = useMotionSafe();
  const sectionRef = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: sectionRef, offset: ["start end", "end start"] });
  const backgroundY = useTransform(scrollYProgress, [0, 1], safe ? ["-4%", "4%"] : ["0%", "0%"]);
  const p = phases[i];

  return (
    <section ref={sectionRef} id="courtroom" className="relative scroll-mt-24 overflow-hidden bg-navy py-14 text-ivory lg:py-20">
      <div aria-hidden className="absolute inset-0">
        <motion.div style={{ y: backgroundY }} className="absolute inset-x-0 -inset-y-[12%]">
          <img src={courtroomImg} alt="" className="h-full w-full object-cover opacity-[0.16]" loading="lazy" />
        </motion.div>
        <div className="absolute inset-0 bg-gradient-to-b from-navy via-navy/85 to-navy" />
        <div className="absolute inset-x-0 top-0 h-px bg-brass/40" />
      </div>

      <div className="container-x relative">
        <div className="grid items-center gap-8 lg:grid-cols-12 lg:gap-12">
          <div className="lg:col-span-4">
            <SectionHeading
              eyebrow="Educational courtroom simulation"
              light
              title={
                <>
                  Step Into <span className="italic font-normal text-brass-light">the Case.</span>
                </>
              }
              lede="Build an argument, answer opposing counsel and review the reasoning. Explore the four stages of an educational hearing."
            />
            <p className="mt-6 max-w-sm text-[12px] leading-relaxed text-ivory/65">
              Educational use only. Not legal advice or a prediction of court outcomes.
            </p>
          </div>

          <FlipReveal className="min-w-0 lg:col-span-8" delay={0.1}>
            <div className="rounded-[4px] border border-ivory/15 bg-navy-deep/60 shadow-paper-lg backdrop-blur-[2px]">
              <div className="grid grid-cols-3 border-b border-ivory/10">
                {[
                  { r: "Counsel", s: "You", side: "left" },
                  { r: "Judge / Evaluator", s: "Bench · AI", side: "center" },
                  { r: "Opposing Counsel", s: "AI", side: "right" },
                ].map((seat) => {
                  const on = p.side === seat.side;
                  return (
                    <div key={seat.r} className={cn("relative px-3 py-4 text-center transition-colors duration-500 sm:px-4 sm:py-5", seat.side === "center" && "border-x border-ivory/10 bg-walnut-deep/30", on && "bg-walnut-deep/60")}>
                      <p className={cn("text-[9px] font-semibold tracking-[0.18em] transition-colors", on ? "text-brass-light" : "text-ivory/40")}>{seat.s.toUpperCase()}</p>
                      <p className={cn("mt-1 font-serif text-[15px] transition-colors sm:text-[17px]", on ? "text-ivory" : "text-ivory/60")}>{seat.r}</p>
                      <motion.span aria-hidden className="absolute inset-x-6 bottom-0 h-px bg-brass-light" animate={{ scaleX: on ? 1 : 0, opacity: on ? 1 : 0 }} transition={{ duration: safe ? 0.35 : 0, ease: EASE }} />
                    </div>
                  );
                })}
              </div>

              <div role="tablist" aria-label="Simulation phases" className="grid grid-cols-2 gap-1 border-b border-ivory/10 px-3 py-2 sm:grid-cols-4 sm:px-4">
                {phases.map((ph, idx) => (
                  <button
                    key={ph.key}
                    type="button"
                    role="tab"
                    id={`courtroom-phase-${ph.key}`}
                    aria-controls="courtroom-phase-panel"
                    aria-selected={i === idx}
                    tabIndex={i === idx ? 0 : -1}
                    onClick={() => setI(idx)}
                    onKeyDown={(event) => {
                      let next = idx;
                      if (event.key === "ArrowRight") next = (idx + 1) % phases.length;
                      else if (event.key === "ArrowLeft") next = (idx - 1 + phases.length) % phases.length;
                      else if (event.key === "Home") next = 0;
                      else if (event.key === "End") next = phases.length - 1;
                      else return;
                      event.preventDefault();
                      setI(next);
                      document.getElementById(`courtroom-phase-${phases[next].key}`)?.focus();
                    }}
                    className={cn("relative min-h-11 rounded-[3px] px-2 py-2 text-[11.5px] font-semibold transition-colors duration-300", i === idx ? "text-navy" : "text-ivory/70 hover:text-ivory")}
                  >
                    {i === idx && <motion.span layoutId="phase-pill" className="absolute inset-0 rounded-[3px] bg-ivory" transition={{ duration: safe ? 0.35 : 0, ease: EASE }} />}
                    <span className="relative">
                      <span className="mr-1.5 font-serif italic opacity-60">0{idx + 1}</span>
                      {ph.label}
                    </span>
                  </button>
                ))}
              </div>

              <div
                id="courtroom-phase-panel"
                role="tabpanel"
                aria-labelledby={`courtroom-phase-${p.key}`}
                tabIndex={0}
                className="relative p-4 sm:p-5"
                style={{ perspective: 1200 }}
              >
                <AnimatePresence mode="wait" initial={false}>
                  <motion.div
                    key={p.key}
                    initial={safe ? { opacity: 0, y: 16, rotateX: 24 } : false}
                    animate={{ opacity: 1, y: 0, rotateX: 0 }}
                    exit={safe ? { opacity: 0 } : undefined}
                    transition={{ duration: safe ? 0.35 : 0, ease: EASE }}
                    style={{ transformOrigin: "50% 100%", backfaceVisibility: "hidden" }}
                    className="paper-sheet rounded-[3px] p-5 text-ink sm:p-6"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2.5">
                      <p className="text-[10px] font-semibold tracking-[0.14em] text-brass">{p.speaker.toUpperCase()}</p>
                      <p className="text-[11px] text-muted">{p.label}</p>
                    </div>
                    <p className="mt-3 font-serif text-[17px] leading-[1.6] sm:text-[19px]">{p.text}</p>
                    {p.cites.length > 0 && (
                      <p className="mt-3 text-[12px] leading-relaxed text-muted">References: {p.cites.join(", ")}.</p>
                    )}
                    {p.key === "evaluation" && (
                      <ul className="mt-4 grid gap-x-4 gap-y-2 border-t border-line pt-3 text-[12px] font-semibold text-indigo-ai sm:grid-cols-2">
                        {criteria.map(([label]) => <li key={label}>{label}</li>)}
                      </ul>
                    )}
                  </motion.div>
                </AnimatePresence>
              </div>

              <div className="flex items-center justify-between border-t border-ivory/10 px-4 py-3 sm:px-6">
                <button type="button" onClick={() => setI((v) => Math.max(0, v - 1))} disabled={i === 0} className="min-h-11 text-[12px] font-semibold text-ivory/70 transition-colors hover:text-ivory disabled:opacity-30">
                  ← Previous
                </button>
                <p className="text-[10px] tracking-[0.16em] text-ivory/50">{String(i + 1).padStart(2, "0")} / 04</p>
                <button type="button" onClick={() => setI((v) => Math.min(phases.length - 1, v + 1))} disabled={i === phases.length - 1} className="min-h-11 text-[12px] font-semibold text-brass-light transition-colors hover:text-ivory disabled:opacity-30">
                  {i === phases.length - 2 ? "See evaluation →" : "Next →"}
                </button>
              </div>
            </div>
          </FlipReveal>
        </div>
      </div>
    </section>
  );
}
