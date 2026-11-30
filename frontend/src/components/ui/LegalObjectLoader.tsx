import { cn } from "@/utils/cn";
import { AnimatedWorkingIcon, type WorkingIconVariant } from "./AnimatedWorkingIcon";

/** Minimal loading state: one animated icon, with no loading copy or placeholders. */
export function LegalObjectLoader({
  compact = false,
  className,
  icon = "service",
}: {
  label?: string;
  detail?: string;
  compact?: boolean;
  className?: string;
  icon?: WorkingIconVariant | "loop";
  allowChoose?: boolean;
}) {
  const variant: WorkingIconVariant = icon === "loop" ? "service" : icon;

  return (
    <div
      aria-busy="true"
      className={cn(
        "flex w-full items-center justify-center",
        compact ? "min-h-[160px]" : "min-h-[calc(100vh-4rem)]",
        className,
      )}
    >
      <AnimatedWorkingIcon variant={variant} size="lg" />
    </div>
  );
}
