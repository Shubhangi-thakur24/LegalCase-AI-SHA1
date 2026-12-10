import { forwardRef, useId, type InputHTMLAttributes, type ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, CircleAlert } from "lucide-react";
import { cn } from "@/utils/cn";
import { EASE, EASE_IN, MOTION_DURATIONS, useMotionSafe } from "@/components/ui/Motion";

export interface FormFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "className"> {
  label: string;
  name: string;
  error?: string;
  /** Show a positive confirmation instead of an error when the field is valid. */
  valid?: boolean;
  hint?: string;
  icon?: ReactNode;
  trailing?: ReactNode;
  optionalLabel?: string;
  containerClassName?: string;
}

/**
 * Labelled text input with an accessible error/valid summary.
 * `aria-invalid` and `aria-describedby` are wired so screen readers announce changes.
 */
export const FormField = forwardRef<HTMLInputElement, FormFieldProps>(function FormField(
  { label, name, error, valid, hint, icon, trailing, optionalLabel, containerClassName, id, ...rest },
  ref
) {
  const autoId = useId();
  const safe = useMotionSafe();
  const inputId = id ?? `${name}-${autoId}`;
  const errorId = `${inputId}-error`;
  const hintId = `${inputId}-hint`;
  const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(" ") || undefined;

  return (
    <div className={containerClassName}>
      <div className="flex items-baseline justify-between gap-3">
        <label htmlFor={inputId} className="field-label">
          {label}
        </label>
        {optionalLabel && <span className="text-[11px] font-medium tracking-[0.08em] text-muted uppercase">{optionalLabel}</span>}
      </div>

      <div className="relative">
        {icon && (
          <span aria-hidden className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted">
            {icon}
          </span>
        )}
        <input
          ref={ref}
          id={inputId}
          name={name}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cn("field-input", icon && "pl-11", trailing && "pr-12")}
          {...rest}
        />
        {trailing && <span className="absolute right-2 top-1/2 -translate-y-1/2">{trailing}</span>}
      </div>

      {hint && !error && (
        <p id={hintId} className="field-hint">
          {hint}
        </p>
      )}

      <AnimatePresence mode="wait" initial={false}>
        {error ? (
          <motion.p
            key="field-error"
            id={errorId}
            role="alert"
            initial={safe ? { opacity: 0, y: -4 } : false}
            animate={{ opacity: 1, y: 0 }}
            exit={safe ? { opacity: 0, y: -3, transition: { duration: 0.14, ease: EASE_IN } } : undefined}
            transition={{ duration: safe ? MOTION_DURATIONS.micro : 0, ease: EASE }}
            className="field-error"
          >
            <CircleAlert className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden />
            <span>{error}</span>
          </motion.p>
        ) : valid ? (
          <motion.p
            key="field-valid"
            initial={safe ? { opacity: 0, y: -4 } : false}
            animate={{ opacity: 1, y: 0 }}
            exit={safe ? { opacity: 0, y: -3, transition: { duration: 0.14, ease: EASE_IN } } : undefined}
            transition={{ duration: safe ? MOTION_DURATIONS.micro : 0, ease: EASE }}
            className="field-valid"
          >
            <Check className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden />
            <span>Looks good.</span>
          </motion.p>
        ) : null}
      </AnimatePresence>
    </div>
  );
});
