import { LoaderCircle } from "lucide-react";
import { cn } from "@/utils/cn";

export interface AuthButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  loading?: boolean;
  variant?: "primary" | "secondary" | "light";
  fullWidth?: boolean;
  children: React.ReactNode;
}

/** Submit button with a real pending state: spinner, disabled control and label swap. */
export function AuthButton({
  loading = false,
  variant = "primary",
  fullWidth,
  children,
  className,
  disabled,
  ...rest
}: AuthButtonProps) {
  return (
    <button
      type="submit"
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      data-has-loop-loader={loading ? "true" : undefined}
      className={cn(
        variant === "primary" && "btn-primary",
        variant === "secondary" && "btn-secondary",
        variant === "light" && "btn-light",
        fullWidth && "w-full",
        "min-h-[50px] disabled:pointer-events-none disabled:opacity-60",
        className
      )}
      style={{ transitionTimingFunction: "cubic-bezier(0.22, 1, 0.36, 1)", ...rest.style }}
      {...rest}
    >
      <span className="relative flex items-center justify-center gap-2">
        {loading && <LoaderCircle className="h-4 w-4 animate-spin motion-reduce:animate-none" aria-hidden />}
        <span className={cn("transition-opacity duration-200", loading && "opacity-80")}>
          {loading ? "Please wait…" : children}
        </span>
      </span>
    </button>
  );
}

/** Checkbox with a brass square mark that matches the document aesthetic. */
export function AuthCheckbox({
  id,
  label,
  description,
  error,
  ...rest
}: React.InputHTMLAttributes<HTMLInputElement> & { label: React.ReactNode; description?: string; id: string; error?: string }) {
  return (
    <div>
      <div className="flex items-start gap-3">
        <input
          id={id}
          type="checkbox"
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          className="peer sr-only"
          {...rest}
        />
        <span
          aria-hidden
          className={cn(
            "mt-0.5 grid h-[18px] w-[18px] shrink-0 place-items-center border bg-paper transition-all duration-300",
            "border-line peer-checked:border-navy peer-checked:bg-navy",
            "peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-indigo-ai",
            error && "border-danger"
          )}
        >
          <svg viewBox="0 0 12 12" className="h-2.5 w-2.5 text-ivory opacity-0 transition-opacity peer-checked:opacity-100" aria-hidden>
            <path d="M2 6.5 4.6 9 10 3.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </span>
        <label htmlFor={id} className="cursor-pointer text-[13.5px] leading-relaxed text-ink/85 peer-hover:text-ink">
          {label}
          {description && <span className="mt-0.5 block text-[12px] text-muted">{description}</span>}
        </label>
      </div>
      {error && (
        <p id={`${id}-error`} role="alert" className="field-error">
          {error}
        </p>
      )}
    </div>
  );
}
