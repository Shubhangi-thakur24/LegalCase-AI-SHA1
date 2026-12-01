import { LegalLoadingIndicator } from "@/components/ui/LegalLoadingIndicator";
import { RotatingQuote } from "@/components/ui/RotatingQuote";

/** Full-screen loading state shown while a session is being restored. */
export function AuthLoading({
  label = "Preparing your workspace",
  /** Set false to embed the loader inside another screen. */
  fullScreen = true,
}: {
  label?: string;
  fullScreen?: boolean;
}) {
  return (
    <div
      aria-busy="true"
      aria-live="polite"
      className={`flex flex-col items-center justify-center bg-ivory px-6 text-center ${
        fullScreen ? "min-h-screen" : "min-h-[62vh] py-16"
      }`}
    >
      <LegalLoadingIndicator label={label} size="lg" />
      <RotatingQuote className="mt-7 max-w-sm font-serif text-sm italic text-muted" />
    </div>
  );
}
