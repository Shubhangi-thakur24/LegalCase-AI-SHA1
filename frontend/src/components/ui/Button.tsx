import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";
import { Link, type LinkProps } from "react-router-dom";
import { cn } from "@/utils/cn";
import { AnimatedWorkingIcon } from "@/components/ui/AnimatedWorkingIcon";

/**
 * The application button. It composes the `.btn-*` classes already used by the
 * landing page and the authentication screens, so every button shares one
 * height, radius, typeface, hover and focus treatment.
 */

/** `light` is the existing ivory-on-navy button used on dark courtroom surfaces. */
export type ButtonVariant = "primary" | "secondary" | "ghost" | "destructive" | "light";
export type ButtonSize = "sm" | "md";

const VARIANT: Record<ButtonVariant, string> = {
  primary: "btn-primary",
  secondary: "btn-secondary",
  ghost: "btn-ghost",
  destructive: "btn-destructive",
  light: "btn-light",
};

const SIZE: Record<ButtonSize, string> = {
  sm: "!px-3.5 !py-2 !text-[12px] min-h-[36px]",
  md: "!px-5 !py-2.5 !text-[13.5px] min-h-[42px]",
};

const ICON_ONLY: Record<ButtonSize, string> = {
  sm: "!h-8 !w-8 !p-0 !min-h-0",
  md: "!h-10 !w-10 !p-0 !min-h-0",
};

interface StyleOptions {
  variant?: ButtonVariant;
  size?: ButtonSize;
  iconOnly?: boolean;
  fullWidth?: boolean;
  className?: string;
}

export function buttonClasses({ variant = "primary", size = "md", iconOnly = false, fullWidth = false, className }: StyleOptions) {
  return cn(
    VARIANT[variant],
    SIZE[size],
    iconOnly && ICON_ONLY[size],
    fullWidth && "w-full",
    "disabled:pointer-events-none disabled:opacity-60",
    className
  );
}

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, StyleOptions {
  loading?: boolean;
  leadingIcon?: ReactNode;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant, size, iconOnly, fullWidth, loading = false, leadingIcon, className, children, disabled, type = "button", ...rest },
  ref
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      data-has-loop-loader={loading ? "true" : undefined}
      className={buttonClasses({ variant, size, iconOnly, fullWidth, className })}
      {...rest}
    >
      {loading ? <AnimatedWorkingIcon variant="service" size="xs" label="Loading" className="!h-4 !w-4" /> : leadingIcon}
      {children}
    </button>
  );
});

export interface ButtonLinkProps extends LinkProps, StyleOptions {
  leadingIcon?: ReactNode;
}

export function ButtonLink({ variant, size, iconOnly, fullWidth, className, leadingIcon, children, ...rest }: ButtonLinkProps) {
  return (
    <Link className={buttonClasses({ variant, size, iconOnly, fullWidth, className })} {...rest}>
      {leadingIcon}
      {children}
    </Link>
  );
}
