import { motion, useReducedMotion } from "framer-motion";
import { Scale, FileText, UploadCloud, Loader2, Sparkles } from "lucide-react";
import { cn } from "@/utils/cn";

export type WorkingIconVariant = "scale" | "document" | "upload" | "service" | "ai";
export type WorkingIconSize = "xs" | "sm" | "md" | "lg";

const SIZES: Record<WorkingIconSize, { box: string; icon: string; ring: string }> = {
  xs: { box: "h-5 w-5", icon: "h-3 w-3", ring: "inset-[-2px]" },
  sm: { box: "h-8 w-8", icon: "h-4 w-4", ring: "inset-[-3px]" },
  md: { box: "h-12 w-12", icon: "h-6 w-6", ring: "inset-[-4px]" },
  lg: { box: "h-16 w-16", icon: "h-8 w-8", ring: "inset-[-6px]" },
};

export function AnimatedWorkingIcon({
  variant = "scale",
  size = "md",
  label = "Working",
  className,
}: {
  variant?: WorkingIconVariant;
  size?: WorkingIconSize;
  label?: string;
  className?: string;
}) {
  const reduce = useReducedMotion();
  const cfg = SIZES[size];

  return (
    <div
      role="status"
      aria-label={label}
      className={cn("relative grid place-items-center shrink-0", cfg.box, className)}
    >
      {/* Outer subtle rotating halo */}
      {size !== "xs" && (
        <motion.span
          aria-hidden
          className={cn("absolute rounded-full border border-dashed border-brass/45", cfg.ring)}
          animate={reduce ? undefined : { rotate: 360 }}
          transition={{ duration: 7, ease: "linear", repeat: Infinity }}
        />
      )}

      {/* Inner ambient pulse */}
      {size !== "xs" && (
        <motion.span
          aria-hidden
          className="absolute inset-0 rounded-full bg-brass/10"
          animate={reduce ? undefined : { scale: [0.92, 1.1, 0.92], opacity: [0.35, 0.7, 0.35] }}
          transition={{ duration: 2.4, ease: "easeInOut", repeat: Infinity }}
        />
      )}

      {/* Main icon with tailored legal/system micro-animation */}
      {variant === "scale" && (
        <motion.div
          aria-hidden
          className="relative text-brass flex items-center justify-center"
          animate={reduce ? { rotate: [-2, 2, -2] } : { rotate: [-12, 12, -12] }}
          transition={{ duration: reduce ? 5 : 3.4, ease: "easeInOut", repeat: Infinity }}
        >
          <Scale className={cfg.icon} />
        </motion.div>
      )}

      {variant === "document" && (
        <div aria-hidden className="relative text-brass flex items-center justify-center overflow-hidden">
          <FileText className={cfg.icon} />
          {size !== "xs" && (
            <motion.span
              className="absolute left-0 right-0 h-[2px] bg-brass-light shadow-[0_0_6px_var(--color-brass)]"
              animate={reduce ? { opacity: [0.45, 0.9, 0.45] } : { top: ["12%", "85%", "12%"] }}
              transition={{ duration: reduce ? 3.5 : 2.1, ease: "easeInOut", repeat: Infinity }}
            />
          )}
        </div>
      )}

      {variant === "upload" && (
        <motion.div
          aria-hidden
          className="relative text-brass flex items-center justify-center"
          animate={reduce ? { opacity: [0.65, 1, 0.65] } : { y: [1.5, -3, 1.5] }}
          transition={{ duration: reduce ? 3.5 : 1.6, ease: "easeInOut", repeat: Infinity }}
        >
          <UploadCloud className={cfg.icon} />
        </motion.div>
      )}

      {variant === "service" && (
        <motion.div
          aria-hidden
          className="relative text-brass flex items-center justify-center"
          animate={{ rotate: 360 }}
          transition={{ duration: reduce ? 6 : 2.8, ease: "linear", repeat: Infinity }}
        >
          <Loader2 className={cfg.icon} />
        </motion.div>
      )}

      {variant === "ai" && (
        <motion.div
          aria-hidden
          className="relative text-copper flex items-center justify-center"
          animate={reduce ? { opacity: [0.75, 1, 0.75] } : { scale: [0.9, 1.12, 0.9], opacity: [0.8, 1, 0.8] }}
          transition={{ duration: reduce ? 3.5 : 2, ease: "easeInOut", repeat: Infinity }}
        >
          <Sparkles className={cfg.icon} />
        </motion.div>
      )}
    </div>
  );
}

/** Inline working pill with icon + label + slow service reassurance */
export function WorkingIndicator({
  label = "Processing…",
  variant = "service",
  size = "sm",
  isSlow = false,
  seconds,
  className,
}: {
  label?: string;
  variant?: WorkingIconVariant;
  size?: WorkingIconSize;
  isSlow?: boolean;
  seconds?: number;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("inline-flex items-center gap-2 rounded border border-line bg-paper/80 px-2.5 py-1 text-[12px] text-muted", className)}
    >
      <AnimatedWorkingIcon variant={variant} size={size} label={label} />
      <span className="font-medium text-ink">{label}</span>
      {isSlow && (
        <span aria-live="off" className="inline-flex items-center gap-1 text-[11px] font-normal italic text-amber-800">
          <span className="h-1.5 w-1.5 rounded-full bg-brass animate-ping" aria-hidden />
          taking longer than usual {seconds !== undefined ? `(${seconds}s)` : ""}
        </span>
      )}
    </div>
  );
}
