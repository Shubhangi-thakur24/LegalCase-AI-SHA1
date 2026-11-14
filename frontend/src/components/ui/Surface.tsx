import type { ElementType, HTMLAttributes, ReactNode } from "react";
import { cn } from "@/utils/cn";

/**
 * The single surface system for the application.
 *
 *  primary   — paper on ivory, hairline border, no shadow (default content surface)
 *  secondary — ivory inset used for quiet groupings
 *  elevated  — the landing page's `paper-sheet` (soft shadow) for floating panels
 *  evidence  — parchment/brass treatment reserved for source material
 *  ai        - copper treatment reserved for AI-generated interpretation
 *  navy      - compatibility name for the dark brown courtroom surface
 */
export type SurfaceVariant = "primary" | "secondary" | "elevated" | "evidence" | "ai" | "navy";

const VARIANT: Record<SurfaceVariant, string> = {
  primary: "border border-line bg-paper",
  secondary: "border border-line-soft bg-ivory",
  elevated: "paper-sheet",
  evidence: "border border-brass/45 bg-ivory",
  ai: "border border-indigo-ai/25 bg-indigo-soft/60",
  navy: "border border-navy bg-navy text-ivory",
};

const PADDING = {
  none: "",
  sm: "p-4",
  md: "p-5 sm:p-6",
  lg: "p-6 sm:p-8",
} as const;

export interface SurfaceProps extends HTMLAttributes<HTMLElement> {
  variant?: SurfaceVariant;
  padding?: keyof typeof PADDING;
  as?: ElementType;
  children?: ReactNode;
}

export function Surface({ variant = "primary", padding = "md", as: Tag = "div", className, children, ...rest }: SurfaceProps) {
  return (
    <Tag className={cn("rounded-[4px]", VARIANT[variant], PADDING[padding], className)} {...rest}>
      {children}
    </Tag>
  );
}
