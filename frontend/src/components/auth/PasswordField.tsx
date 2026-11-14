import { forwardRef, useId, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { cn } from "@/utils/cn";
import { FormField, type FormFieldProps } from "./FormField";

export interface PasswordFieldProps extends Omit<FormFieldProps, "type" | "trailing"> {
  /** Label the toggle clearly for assistive technology. */
  autoComplete?: string;
}

/** Password input with a visibility toggle that keeps focus in the field. */
export const PasswordField = forwardRef<HTMLInputElement, PasswordFieldProps>(function PasswordField(
  { label, ...rest },
  ref
) {
  const [visible, setVisible] = useState(false);
  const toggleId = useId();

  return (
    <FormField
      ref={ref}
      label={label}
      type={visible ? "text" : "password"}
      trailing={
        <button
          type="button"
          id={toggleId}
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible}
          className={cn(
            "grid h-9 w-9 place-items-center rounded-[3px] border border-transparent text-muted transition-colors duration-300",
            "hover:border-line hover:bg-ivory hover:text-ink"
          )}
        >
          {visible ? <EyeOff className="h-4 w-4" aria-hidden /> : <Eye className="h-4 w-4" aria-hidden />}
        </button>
      }
      {...rest}
    />
  );
});
