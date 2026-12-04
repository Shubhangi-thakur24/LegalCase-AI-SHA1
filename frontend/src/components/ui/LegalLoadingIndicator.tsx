import { useReducedMotion } from "framer-motion";
import { motion } from "framer-motion";
import { Scale } from "lucide-react";
import { cn } from "@/utils/cn";

export type LoadingIndicatorSize = "xs" | "sm" | "md" | "lg";

const SIZES: Record<LoadingIndicatorSize, { box: string; icon: string }> = {
  xs: { box: "h-5 w-5", icon: "h-3 w-3" },
  sm: { box: "h-8 w-8", icon: "h-4 w-4" },
  md: { box: "h-12 w-12", icon: "h-6 w-6" },
  lg: { box: "h-16 w-16", icon: "h-8 w-8" },
};

export function LegalLoadingIndicator({
  label = "Loading",
  detail,
  size = "md",
  className,
}: {
  label?: string;
  detail?: string;
  size?: LoadingIndicatorSize;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const cfg = SIZES[size];

  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("flex flex-col items-center justify-center text-center", className)}
    >
      <div
        aria-hidden
        className={cn("relative grid place-items-center", cfg.box)}
        style={{ perspective: 560 }}
      >
        <motion.span
          className="absolute inset-[-4px] rounded-full border-2 border-brass/30 border-t-brass/90"
          animate={reduce ? undefined : { rotate: 360 }}
          transition={{ duration: 1.2, ease: "linear", repeat: Infinity }}
        />
        <motion.div
          animate={reduce ? undefined : { rotateY: [-14, 14, -14], rotateX: [7, 3, 7], y: [0, -3, 0] }}
          transition={{ duration: 4.8, ease: "easeInOut", repeat: Infinity, repeatType: "loop" }}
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

        <motion.span
          aria-hidden
          animate={reduce ? undefined : { scaleX: [0.78, 0.62, 0.78], opacity: [0.24, 0.14, 0.24] }}
          transition={{ duration: 4.8, ease: "easeInOut", repeat: Infinity, repeatType: "loop" }}
          className="absolute bottom-1 left-1/2 h-2 w-3/5 -translate-x-1/2 rounded-full bg-walnut-deep/25 blur-[5px]"
        />
      </div>

      <motion.div
        aria-hidden
        initial={reduce ? false : { opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.24 }}
        className="mt-3 flex items-center justify-center gap-2 rounded-full border border-brass/40 bg-paper/95 px-3 py-1 shadow-xs"
      >
        <motion.div
          animate={reduce ? undefined : { rotate: [-12, 12, -12] }}
          transition={{ duration: 3.4, ease: "easeInOut", repeat: Infinity }}
          className="relative text-brass flex items-center justify-center"
        >
          <Scale className={cfg.icon} />
        </motion.div>
        <span className="font-serif text-[12px] font-medium text-ink">{label}</span>
      </motion.div>

      {detail && (
        <p className="mt-2 max-w-sm text-[12.5px] leading-relaxed text-muted">{detail}</p>
      )}
      <span className="sr-only">Please wait.</span>
    </div>
  );
}
