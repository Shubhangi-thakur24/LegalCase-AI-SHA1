import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";
import { cn } from "@/utils/cn";
import { EASE } from "@/components/ui/Motion";

export interface AuthSwitchProps {
  /** Question put to the visitor, for example "New to LegalCase AI?" */
  question: string;
  /** One line explaining what the other card offers. */
  explanation: string;
  /** Destination route, typically /register or /login. */
  to: string;
  /** Text inside the button, for example "Create an account". */
  actionLabel: string;
  /** Carries the original destination through to the next card. */
  from?: string | null;
  /** Extra optional links, such as password recovery. */
  secondary?: { label: string; to: string }[];
  variant?: "primary" | "secondary";
  className?: string;
  children?: ReactNode;
}

/**
 * The bridge between the sign-in and register cards.
 *
 * Rendered as a real button so a first-time visitor always has an obvious path
 * forward, and the place they were heading is never lost on the way.
 */
export function AuthSwitch({
  question,
  explanation,
  to,
  actionLabel,
  from,
  secondary,
  variant = "primary",
  className,
  children,
}: AuthSwitchProps) {
  const destination = from ? { pathname: to, state: { from } } : { pathname: to };

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.7, ease: EASE, delay: 0.25 }}
      className={cn(
        "rounded-[4px] border p-5 transition-colors duration-300",
        variant === "primary"
          ? "border-brass/45 bg-ivory"
          : "border-line bg-paper",
        className
      )}
    >
      <p className="font-serif text-[1.25rem] font-medium leading-snug text-ink">{question}</p>
      <p className="mt-1.5 text-[13px] leading-relaxed text-muted">{explanation}</p>

      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <Link
          to={destination}
          className={cn(
            "group min-h-[46px] flex-1 !px-5 !py-3 !text-[12.5px]",
            variant === "primary" ? "btn-primary" : "btn-secondary"
          )}
        >
          {actionLabel}
          <ArrowRight
            className="h-3.5 w-3.5 transition-transform duration-300 group-hover:translate-x-1"
            aria-hidden
          />
        </Link>

        {secondary && secondary.length > 0 && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5">
            {secondary.map((item) => (
              <Link key={item.to} to={item.to} className="link-brass">
                {item.label}
              </Link>
            ))}
          </div>
        )}
      </div>

      {children}
    </motion.div>
  );
}
