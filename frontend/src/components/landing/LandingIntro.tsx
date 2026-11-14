import { useEffect, useRef } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowUpRight } from "lucide-react";
import heroImg from "@/assets/hero-courtroom.jpg";
import { BRAND } from "@/content/brand";
import { LANDING_REVEAL_SECONDS, type LandingIntroPhase } from "@/hooks/useLandingIntro";
import { EASE } from "@/components/ui/Motion";

interface LandingIntroProps {
  phase: Exclude<LandingIntroPhase, "ready">;
  onSkip: () => void;
  onComplete: () => void;
}

export default function LandingIntro({ phase, onSkip, onComplete }: LandingIntroProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const skipRef = useRef<HTMLButtonElement>(null);
  const reduce = useReducedMotion();
  const leaving = phase === "revealing";

  useEffect(() => {
    dialogRef.current?.focus({ preventScroll: true });
  }, []);

  return (
    <motion.div
      ref={dialogRef}
      role="dialog"
      aria-modal="true"
      aria-labelledby="landing-intro-title"
      aria-describedby="landing-intro-tagline"
      tabIndex={-1}
      initial={false}
      animate={leaving ? "leave" : "hold"}
      variants={{
        hold: { y: "0%" },
        leave: { y: "-100%", transition: { duration: reduce ? 0 : LANDING_REVEAL_SECONDS, ease: EASE } },
      }}
      onAnimationComplete={(definition) => {
        if (definition === "leave") onComplete();
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.preventDefault();
          onSkip();
        }
        if (event.key === "Tab") {
          event.preventDefault();
          skipRef.current?.focus();
        }
      }}
      className="fixed inset-0 z-[200] flex flex-col overflow-hidden bg-navy text-ivory outline-none"
    >
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <motion.img
          src={heroImg}
          alt=""
          initial={reduce ? false : { scale: 1.08 }}
          animate={{ scale: 1 }}
          transition={{ duration: reduce ? 0 : 3, ease: EASE }}
          className="h-full w-full object-cover opacity-[0.16]"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-navy via-navy/85 to-navy/40" />
        <span className="absolute inset-x-0 bottom-0 h-px bg-brass-light/70" />
      </div>

      <div className="relative flex min-h-0 flex-1 flex-col px-6 py-[clamp(0.75rem,3svh,2rem)] sm:px-10 lg:px-14">
        <motion.p
          initial={reduce ? false : { opacity: 0 }}
          animate={{ opacity: leaving ? 0 : 1 }}
          transition={{ duration: reduce ? 0 : 0.4, delay: reduce || leaving ? 0 : 0.15 }}
          className="text-[9px] font-semibold uppercase tracking-[0.22em] text-brass-light sm:text-[10px]"
        >
          Legal intelligence, reimagined
        </motion.p>

        <motion.div
          animate={{ opacity: leaving ? 0 : 1, y: reduce ? 0 : leaving ? -20 : 0 }}
          transition={{ duration: reduce ? 0 : 0.4, ease: EASE }}
          className="flex min-h-0 flex-1 flex-col items-center justify-center py-[clamp(0.5rem,2svh,1.25rem)] text-center"
        >
          <svg
            viewBox="0 0 80 80"
            fill="none"
            aria-hidden
            className="mb-[clamp(0.5rem,3svh,1.5rem)] aspect-square shrink-0 text-brass-light"
            style={{ height: "clamp(2rem, 9svh, 4.5rem)" }}
          >
            <motion.path
              d="M 9 9 H 71 V 71 H 9 Z"
              stroke="currentColor"
              strokeWidth="0.75"
              initial={reduce ? false : { pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: 0.5 }}
              transition={{ duration: reduce ? 0 : 0.85, ease: EASE }}
            />
            <motion.path
              d="M 40 21 L 59 40 L 40 59 L 21 40 Z"
              stroke="currentColor"
              strokeWidth="1"
              initial={reduce ? false : { pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: 1 }}
              transition={{ duration: reduce ? 0 : 0.8, ease: EASE, delay: reduce ? 0 : 0.2 }}
            />
            <motion.circle
              cx="40"
              cy="40"
              r="2"
              fill="currentColor"
              initial={reduce ? false : { opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: reduce ? 0 : 0.45, delay: reduce ? 0 : 0.5 }}
            />
          </svg>

          <div className="flex items-baseline justify-center gap-2.5 sm:gap-4">
            <h2
              id="landing-intro-title"
              className="overflow-hidden pb-2 font-serif font-medium leading-[1.08] tracking-[-0.035em]"
              style={{ fontSize: "clamp(3rem, min(12vw, 19svh), 7.5rem)" }}
            >
              <span className="sr-only">{BRAND.fullName}</span>
              <span aria-hidden>
                {Array.from(BRAND.name).map((letter, index) => (
                  <motion.span
                    key={`${letter}-${index}`}
                    className="inline-block"
                    initial={reduce ? false : { y: "115%", opacity: 0 }}
                    animate={{ y: "0%", opacity: 1 }}
                    transition={{ duration: reduce ? 0 : 0.8, ease: EASE, delay: reduce ? 0 : 0.2 + index * 0.04 }}
                  >
                    {letter}
                  </motion.span>
                ))}
              </span>
            </h2>
            <motion.span
              aria-hidden
              initial={reduce ? false : { opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: reduce ? 0 : 0.5, delay: reduce ? 0 : 0.65, ease: EASE }}
              className="text-[10px] font-bold tracking-[0.24em] text-brass-light sm:text-[13px]"
            >
              AI
            </motion.span>
          </div>

          <motion.p
            id="landing-intro-tagline"
            initial={reduce ? false : { opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: reduce ? 0 : 0.65, delay: reduce ? 0 : 0.65, ease: EASE }}
            className="mt-2 text-[12px] leading-relaxed tracking-[0.04em] text-ivory/70 sm:text-[14px]"
          >
            {BRAND.tagline}
          </motion.p>
        </motion.div>

        <div className="flex items-center justify-between gap-4 border-t border-ivory/15 pt-3">
          <p className="max-w-[15rem] text-[10px] font-medium tracking-[0.05em] text-ivory/55 sm:text-[11px]">
            An evidence-first perspective.
          </p>
          <button
            ref={skipRef}
            type="button"
            onClick={onSkip}
            className="group flex min-h-11 shrink-0 items-center gap-2 px-2 text-[11px] font-semibold text-ivory/85 transition-colors hover:text-brass-light focus-visible:!outline-brass-light"
          >
            Skip intro
            <ArrowUpRight className="h-3.5 w-3.5 transition-transform duration-300 motion-safe:group-hover:-translate-y-0.5" aria-hidden />
          </button>
        </div>
      </div>
    </motion.div>
  );
}