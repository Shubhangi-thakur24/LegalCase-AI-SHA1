import { useEffect, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { cn } from "@/utils/cn";
import { EASE } from "./Motion";
import { AnimatedWorkingIcon, type WorkingIconVariant } from "./AnimatedWorkingIcon";

export interface LegalObjectStage {
  variant: WorkingIconVariant;
  name: string;
  emoji: string;
  label: string;
}

const DEFAULT_STAGES: LegalObjectStage[] = [
  { variant: "scale", name: "Scales", emoji: "⚖️", label: "Weighing case merits & statutory evidence" },
  { variant: "document", name: "Records", emoji: "📄", label: "Reading case documents & filings" },
  { variant: "ai", name: "Precedents", emoji: "✨", label: "Synthesizing judicial precedents & citations" },
  { variant: "service", name: "Service", emoji: "⚡", label: "Synchronizing chamber cloud services" },
  { variant: "upload", name: "Upload", emoji: "📤", label: "Uploading case files & filings" },
];

/**
 * Shared lightweight 3D legal loader with cycling animated icons in a loop.
 *
 * The leather-bound book is CSS-only: there is no WebGL startup cost, network
 * asset or blank failure state. Reduced-motion users receive the same static
 * object without continuous rotation.
 */
export function LegalObjectLoader({
  label = "Loading",
  detail,
  compact = false,
  className,
  icon = "loop",
  allowChoose = true,
}: {
  label?: string;
  detail?: string;
  compact?: boolean;
  className?: string;
  icon?: WorkingIconVariant | "loop";
  allowChoose?: boolean;
}) {
  const reduce = useReducedMotion();
  const [seconds, setSeconds] = useState(0);
  const [selectedMode, setSelectedMode] = useState<WorkingIconVariant | "loop">(icon);
  const [loopIndex, setLoopIndex] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    setSelectedMode(icon);
  }, [icon]);

  // Cycle animated icon in a continuous loop every 2.4 seconds
  useEffect(() => {
    if (selectedMode !== "loop") return;
    const interval = setInterval(() => {
      setLoopIndex((prev) => (prev + 1) % DEFAULT_STAGES.length);
    }, 2400);
    return () => clearInterval(interval);
  }, [selectedMode]);

  const activeStage =
    selectedMode === "loop"
      ? DEFAULT_STAGES[loopIndex]
      : DEFAULT_STAGES.find((s) => s.variant === selectedMode) ?? DEFAULT_STAGES[0];

  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("flex flex-col items-center justify-center text-center", compact ? "py-5" : "py-8", className)}
    >
      <div
        aria-hidden
        className={cn("relative", compact ? "h-[76px] w-[92px]" : "h-[104px] w-[124px]")}
        style={{ perspective: 560 }}
      >
        <div
          className={cn(
            "absolute left-1/2 top-[4%] -translate-x-1/2",
            compact ? "h-[58px] w-[44px]" : "h-[78px] w-[58px]"
          )}
        >
          <motion.div
            animate={reduce ? undefined : { rotateY: [-14, 14, -14], rotateX: [7, 3, 7], y: [0, -3, 0] }}
            transition={{ duration: 4.8, ease: EASE, repeat: Infinity, repeatType: "loop" }}
            className="relative h-full w-full [transform-style:preserve-3d]"
          >
          {/* Page block */}
          <span className="absolute inset-[4px] translate-x-[4px] translate-y-[3px] rounded-r-[3px] border border-line bg-paper [transform:translateZ(1px)]" />
          <span className="absolute bottom-[7px] right-[-3px] top-[7px] w-[7px] border-y border-r border-line bg-parchment [transform:rotateY(90deg)] [transform-origin:left]" />
          <span className="absolute bottom-[-3px] left-[6px] right-[2px] h-[7px] border-x border-b border-line bg-parchment [transform:rotateX(-90deg)] [transform-origin:top]" />

          {/* Leather cover */}
          <span
            className="absolute inset-0 rounded-r-[4px] border border-brass/55 shadow-paper-lg [transform:translateZ(7px)]"
            style={{ background: "linear-gradient(135deg, var(--color-walnut) 0%, var(--color-courtroom) 58%, var(--color-walnut-deep) 100%)" }}
          >
            <span className="absolute inset-[5px] rounded-r-[2px] border border-brass-light/35" />
            <span className="absolute bottom-[13px] left-[9px] right-[9px] h-px bg-brass-light/55" />
            <span className="absolute left-[9px] right-[9px] top-[13px] h-px bg-brass-light/55" />
            <span className="absolute inset-x-0 top-1/2 -translate-y-1/2 text-center font-serif text-[8px] font-semibold uppercase tracking-[0.16em] text-parchment/90">
              Law
            </span>
          </span>
          <span className="absolute bottom-0 left-0 top-0 w-[8px] border border-walnut-deep bg-walnut-deep [transform:rotateY(-90deg)_translateX(-1px)] [transform-origin:right]" />
          </motion.div>
        </div>

        <motion.span
          aria-hidden
          animate={reduce ? undefined : { scaleX: [0.78, 0.62, 0.78], opacity: [0.24, 0.14, 0.24] }}
          transition={{ duration: 4.8, ease: EASE, repeat: Infinity, repeatType: "loop" }}
          className="absolute bottom-1 left-1/2 h-2 w-3/5 -translate-x-1/2 rounded-full bg-walnut-deep/25 blur-[5px]"
        />
      </div>

      {/* Active animated icon in a loop */}
      <div className="mt-3 flex items-center justify-center gap-2 rounded-full border border-brass/40 bg-paper/95 px-3 py-1 shadow-xs">
        <AnimatePresence mode="wait">
          <motion.div
            key={activeStage.variant}
            initial={reduce ? false : { opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={reduce ? undefined : { opacity: 0, scale: 0.8 }}
            transition={{ duration: 0.24 }}
            className="flex items-center justify-center"
          >
            <AnimatedWorkingIcon variant={activeStage.variant} size="xs" />
          </motion.div>
        </AnimatePresence>
        <span className="font-serif text-[12px] font-medium text-ink">
          {activeStage.label}
        </span>
        {selectedMode === "loop" && (
          <span className="h-1.5 w-1.5 rounded-full bg-brass animate-pulse" title="Loop active" />
        )}
      </div>

      <p className={cn("font-serif font-medium text-ink", compact ? "mt-2 text-[15px]" : "mt-3 text-[1.15rem]")}>{label}</p>
      {detail && <p className="mt-1 max-w-sm text-[12.5px] leading-relaxed text-muted">{detail}</p>}

      {/* Interactive animated icon selection chips */}
      {allowChoose && !compact && (
        <div className="mt-3 flex flex-wrap items-center justify-center gap-1.5" role="group" aria-label="Choose animated icon">
          <button
            type="button"
            onClick={() => setSelectedMode("loop")}
            className={cn(
              "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium transition-colors",
              selectedMode === "loop"
                ? "bg-courtroom text-white shadow-xs"
                : "border border-line bg-paper text-muted hover:border-brass/60 hover:text-ink"
            )}
            aria-pressed={selectedMode === "loop"}
          >
            <span>🔁</span>
            <span>Loop</span>
          </button>
          {DEFAULT_STAGES.map((stage) => (
            <button
              key={stage.variant}
              type="button"
              onClick={() => setSelectedMode(stage.variant)}
              className={cn(
                "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium transition-colors",
                selectedMode === stage.variant
                  ? "bg-courtroom text-white shadow-xs"
                  : "border border-line bg-paper text-muted hover:border-brass/60 hover:text-ink"
              )}
              aria-pressed={selectedMode === stage.variant}
            >
              <span>{stage.emoji}</span>
              <span>{stage.name}</span>
            </button>
          ))}
        </div>
      )}

      {seconds >= 3 && (
        <motion.p
          initial={reduce ? false : { opacity: 0, y: 3 }}
          animate={{ opacity: 1, y: 0 }}
          className="mt-2.5 inline-flex items-center gap-1.5 text-[11.5px] italic text-amber-800"
        >
          <span className="h-1.5 w-1.5 rounded-full bg-brass animate-ping" aria-hidden />
          Service is retrieving records ({seconds}s) · Still working on your request…
        </motion.p>
      )}
      <span className="sr-only">Please wait.</span>
    </div>
  );
}