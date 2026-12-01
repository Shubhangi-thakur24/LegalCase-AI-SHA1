import { forwardRef, useId, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { ChevronDown, CircleAlert } from "lucide-react";
import { cn } from "@/utils/cn";

/**
 * Textarea and select controls that match the authentication `FormField`
 * exactly: same label, hint, error and focus treatment.
 */

interface FrameProps {
  id: string;
  label: string;
  labelHidden?: boolean;
  optionalLabel?: string;
  hint?: string;
  error?: string;
  children: ReactNode;
  className?: string;
}

function FieldFrame({ id, label, labelHidden, optionalLabel, hint, error, children, className }: FrameProps) {
  return (
    <div className={className}>
      <div className={cn("flex items-baseline justify-between gap-3", labelHidden && "sr-only")}>
        <label htmlFor={id} className="field-label">
          {label}
        </label>
        {optionalLabel && <span className="text-[11px] font-medium uppercase tracking-[0.08em] text-muted">{optionalLabel}</span>}
      </div>
      {children}
      {hint && !error && (
        <p id={`${id}-hint`} className="field-hint">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} role="alert" className="field-error">
          <CircleAlert className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden />
          <span>{error}</span>
        </p>
      )}
    </div>
  );
}

function describedBy(id: string, hint?: string, error?: string) {
  return [hint && !error ? `${id}-hint` : null, error ? `${id}-error` : null].filter(Boolean).join(" ") || undefined;
}

export interface TextareaFieldProps extends Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "className"> {
  label: string;
  name: string;
  labelHidden?: boolean;
  optionalLabel?: string;
  hint?: string;
  error?: string;
  containerClassName?: string;
  textareaClassName?: string;
}

export const TextareaField = forwardRef<HTMLTextAreaElement, TextareaFieldProps>(function TextareaField(
  { label, name, labelHidden, optionalLabel, hint, error, containerClassName, textareaClassName, id, rows = 5, ...rest },
  ref
) {
  const autoId = useId();
  const fieldId = id ?? `${name}-${autoId}`;
  return (
    <FieldFrame id={fieldId} label={label} labelHidden={labelHidden} optionalLabel={optionalLabel} hint={hint} error={error} className={containerClassName}>
      <textarea
        ref={ref}
        id={fieldId}
        name={name}
        rows={rows}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(fieldId, hint, error)}
        className={cn("field-input min-h-[120px] resize-y leading-relaxed", textareaClassName)}
        {...rest}
      />
    </FieldFrame>
  );
});

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectFieldProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "className"> {
  label: string;
  name: string;
  options: SelectOption[];
  labelHidden?: boolean;
  optionalLabel?: string;
  hint?: string;
  error?: string;
  placeholder?: string;
  containerClassName?: string;
}

export const SelectField = forwardRef<HTMLSelectElement, SelectFieldProps>(function SelectField(
  { label, name, options, labelHidden, optionalLabel, hint, error, placeholder, containerClassName, id, ...rest },
  ref
) {
  const autoId = useId();
  const fieldId = id ?? `${name}-${autoId}`;
  return (
    <FieldFrame id={fieldId} label={label} labelHidden={labelHidden} optionalLabel={optionalLabel} hint={hint} error={error} className={containerClassName}>
      <div className="relative">
        <select
          ref={ref}
          id={fieldId}
          name={name}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy(fieldId, hint, error)}
          className="field-input appearance-none pr-10"
          {...rest}
        >
          {placeholder && <option value="">{placeholder}</option>}
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDown aria-hidden className="pointer-events-none absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
      </div>
    </FieldFrame>
  );
});

/** Numbered form section used by focused legal workflows such as case creation. */
export function FormSection({ number, title, description, children }: { number: string; title: string; description?: string; children: ReactNode }) {
  return (
    <section className="grid gap-5 border-t border-line py-8 md:grid-cols-12 md:gap-8">
      <div className="md:col-span-4">
        <p className="text-[11px] font-semibold tracking-[0.2em] text-brass">{number}</p>
        <h2 className="mt-1.5 font-serif text-[1.45rem] font-medium leading-tight text-ink">{title}</h2>
        {description && <p className="mt-2 text-[13px] leading-relaxed text-muted">{description}</p>}
      </div>
      <div className="space-y-5 md:col-span-8">{children}</div>
    </section>
  );
}
