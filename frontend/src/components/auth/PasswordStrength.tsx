import { motion } from "framer-motion";
import { Check, Minus } from "lucide-react";
import { cn } from "@/utils/cn";
import { EASE } from "@/components/ui/Motion";
import { PASSWORD_REQUIREMENTS, scorePassword } from "@/validation/authSchemas";

const LEVELS = [
  { label: "Very weak", bar: "bg-danger", text: "text-danger", width: "10%" },
  { label: "Weak", bar: "bg-danger", text: "text-danger", width: "28%" },
  { label: "Fair", bar: "bg-warning", text: "text-warning", width: "50%" },
  { label: "Good", bar: "bg-brass", text: "text-walnut", width: "74%" },
  { label: "Strong", bar: "bg-success", text: "text-success", width: "100%" },
];

export function PasswordStrength({ value, className, forceWeak = false }: { value: string; className?: string; forceWeak?: boolean }) {
  const score = forceWeak && value ? 1 : scorePassword(value);
  const level = LEVELS[value.length === 0 ? 0 : score === 0 && value.length > 0 ? 1 : score];
  const show = value.length > 0;

  return (
    <div className={cn("mt-3", className)} aria-live="polite">
      <div className="flex items-center justify-between gap-3">
        <span className="text-[10.5px] font-semibold uppercase tracking-[0.14em] text-muted">Password strength</span>
        <motion.span
          key={level.label}
          initial={{ opacity: 0, y: 3 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, ease: EASE }}
          className={cn("text-[11.5px] font-bold tracking-[0.06em]", show ? level.text : "text-muted")}
        >
          {show ? level.label : "—"}
        </motion.span>
      </div>

      <div className="mt-2 flex gap-1.5">
        {LEVELS.slice(1).map((_, i) => {
          const filled = show && score >= i + 1;
          return (
            <span key={i} className="h-[3px] flex-1 overflow-hidden rounded-full bg-line/70">
              <motion.span
                className={cn("block h-full origin-left rounded-full", show ? level.bar : "bg-transparent")}
                initial={false}
                animate={{ scaleX: filled ? 1 : 0 }}
                transition={{ duration: 0.45, ease: EASE }}
              />
            </span>
          );
        })}
      </div>

      <ul className="mt-3.5 grid gap-1.5 sm:grid-cols-2">
        {PASSWORD_REQUIREMENTS.map((rule) => {
          const met = rule.test(value);
          return (
            <li key={rule.label} className="flex items-start gap-2">
              <span
                className={cn(
                  "mt-[2px] grid h-4 w-4 shrink-0 place-items-center rounded-full border transition-colors duration-300",
                  met ? "border-success bg-success/10" : "border-line bg-paper"
                )}
                aria-hidden
              >
                {met ? (
                  <Check className="h-2.5 w-2.5 text-success" strokeWidth={3} />
                ) : (
                  <Minus className="h-2.5 w-2.5 text-muted/60" strokeWidth={3} />
                )}
              </span>
              <span className={cn("text-[12.5px] leading-snug transition-colors duration-300", met ? "text-ink" : "text-muted")}>
                {rule.label}
              </span>
              <span className="sr-only">{met ? "Requirement met" : "Requirement not met yet"}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
