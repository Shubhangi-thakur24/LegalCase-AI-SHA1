import { cn } from "@/utils/cn";
import { AnimatedWorkingIcon, type WorkingIconVariant } from "./AnimatedWorkingIcon";

/** Minimal loading state: one animated icon, with no loading copy or placeholders. */
export function LegalObjectLoader({
  label = "Loading",
  detail,
  compact = false,
  className,
  icon = "service",
}: {
  label?: string;
  detail?: string;
  compact?: boolean;
  className?: string;
  icon?: WorkingIconVariant | "loop";
}) {
  const variant: WorkingIconVariant = icon === "loop" ? "service" : icon;

  return (
    <div
      aria-busy="true"
      role="status"
      aria-label={label}
      className={cn(
        "flex w-full flex-col items-center justify-center gap-3",
        compact ? "min-h-[160px]" : "min-h-[calc(100dvh-4rem)]",
        className,
      )}
    >
      <AnimatedWorkingIcon variant={variant} size="lg" label={label} />
      <span className="text-sm text-muted">{label}…</span>
      {detail && <span className="max-w-sm text-center text-xs text-muted">{detail}</span>}
    </div>
  );
}
