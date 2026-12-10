import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { motion, useReducedMotion } from "framer-motion";
import { cn } from "@/utils/cn";
import { EASE } from "@/components/ui/Motion";
import { AuthAlert } from "../AuthAlert";

export type StateTone = "neutral" | "error" | "success" | "warning" | "indigo";

export interface StateScreenProps {
  /** Small uppercase label above the title. */
  eyebrow?: string;
  title: ReactNode;
  description: ReactNode;
  icon?: ReactNode;
  tone?: StateTone;
  /** Primary and secondary calls to action. */
  primary?: { label: string; to: string; state?: unknown };
  secondary?: { label: string; to: string };
  /** Extra body content, such as a detail list or retry control. */
  children?: ReactNode;
  code?: string;
  narrow?: boolean;
}

/** Shared full-page shell for authentication status screens. */
export function StateScreen({
  eyebrow,
  title,
  description,
  icon,
  tone = "neutral",
  primary,
  secondary,
  children,
  code,
  narrow,
}: StateScreenProps) {
  const reduce = useReducedMotion();
  const accent =
    tone === "error"
      ? "border-danger/35 bg-danger-soft text-danger"
      : tone === "success"
        ? "border-success/35 bg-success-soft text-success"
        : tone === "warning"
          ? "border-warning/35 bg-warning-soft text-warning"
          : tone === "indigo"
            ? "border-indigo-ai/30 bg-indigo-soft text-indigo-ai"
            : "border-brass/40 bg-ivory text-walnut";

  return (
    <div className="flex min-h-screen flex-col bg-ivory">
      <header className="border-b border-line bg-paper">
        <div className="container-x flex h-[72px] items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5" aria-label="LegalCase AI home">
            <span className="relative grid h-8 w-8 place-items-center border border-line">
              <span className="h-3 w-3 rotate-45 border border-brass" />
              <span className="absolute h-1 w-1 rounded-full bg-navy" />
            </span>
            <span className="flex items-baseline gap-1.5">
              <span className="font-serif text-[1.3rem] font-semibold leading-none text-ink">LegalCase</span>
              <span className="font-sans text-[9.5px] font-bold tracking-[0.2em] text-brass">AI</span>
            </span>
          </Link>
          <Link to="/login" className="link-brass">
            Sign in
          </Link>
        </div>
      </header>

      <main id="main" className="flex flex-1 items-center px-5 py-16 sm:px-8">
        <div className={cn("container-x", narrow ? "max-w-xl" : "max-w-2xl")}>
          <motion.div
            initial={reduce ? false : { opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={reduce ? undefined : { opacity: 0, y: -12 }}
            transition={{ duration: 0.8, ease: EASE }}
            className="state-panel paper-grain"
          >
            {(icon || tone !== "neutral") && (
              <motion.div
                initial={reduce ? false : { scale: 0.9, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                transition={{ duration: 0.7, ease: EASE, delay: 0.1 }}
                className={cn("grid h-14 w-14 place-items-center rounded-[3px] border", accent)}
              >
                {icon ?? (
                  <span className="font-serif text-[1.35rem] font-semibold">
                    {tone === "error" || tone === "warning" ? "!" : tone === "success" ? "✓" : <span className="block h-3 w-3 rotate-45 border border-current" />}
                  </span>
                )}
              </motion.div>
            )}

            {eyebrow && <p className="eyebrow mt-7">{eyebrow}</p>}
            <h1 className="display mt-3 text-[2.1rem] sm:text-[2.6rem]">{title}</h1>
            <p className="mt-4 max-w-xl text-[15.5px] leading-[1.72] text-muted">{description}</p>

            {children && <div className="mt-8">{children}</div>}

            {(primary || secondary) && (
              <div className="mt-9 flex flex-col gap-3 sm:flex-row">
                {primary && (
                  <Link to={primary.to} state={primary.state} className="btn-primary sm:min-w-[190px]">
                    {primary.label}
                  </Link>
                )}
                {secondary && (
                  <Link to={secondary.to} className="btn-secondary sm:min-w-[170px]">
                    {secondary.label}
                  </Link>
                )}
              </div>
            )}

            {code && (
              <p className="mt-7 border-t border-line pt-4 font-sans text-[11.5px] tracking-[0.06em] text-muted">
                Reference code · <span className="font-semibold text-ink">{code}</span>
              </p>
            )}
          </motion.div>
        </div>
      </main>
    </div>
  );
}

export { AuthAlert };
