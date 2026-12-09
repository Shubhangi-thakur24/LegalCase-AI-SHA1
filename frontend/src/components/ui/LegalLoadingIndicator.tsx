import { AnimatedWorkingIcon, type WorkingIconSize } from "@/components/ui/AnimatedWorkingIcon";
import { cn } from "@/utils/cn";

export type LoadingIndicatorSize = WorkingIconSize;

export function LegalLoadingIndicator({
  label = "Loading",
  detail,
  size = "md",
  className,
}: {
  label?: string;
  detail?: string;
  size?: LoadingIndicatorSize;
  className?: string;
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn("flex flex-col items-center justify-center text-center", className)}
    >
      <AnimatedWorkingIcon variant="service" size={size} label={label} />
      <span className="mt-3 rounded-full border border-brass/40 bg-paper/95 px-3 py-1 font-serif text-[12px] font-medium text-ink shadow-xs">
        {label}
      </span>
      {detail && <p className="mt-2 max-w-sm text-[12.5px] leading-relaxed text-muted">{detail}</p>}
    </div>
  );
}
