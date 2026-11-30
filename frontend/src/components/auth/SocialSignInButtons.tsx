import { type ReactNode } from "react";
import { cn } from "@/utils/cn";

const GOOGLE_SVG = (
  <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden>
    <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09" fill="#4285F4" />
    <path d="M12 23c2.97 0 5.46-.98 7.28-2.66v-2.77c-1.16-.79-1.95-1.94-2.21-3.31H12v-2.81z" fill="#34A853" />
    <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64v2.77c-1.16-.79-1.95-1.94-2.21-3.31H12z" fill="#FBBC05" />
    <path d="M12 22.64c-3.09 0-5.84-1.27-7.82-3.31v-2.77c1.9 1.64 4.56 2.66 7.82 2.66zm4.45-12.06v2.81H12v-2.81c1.16.79 1.95 1.94 2.21 3.31h2.24c-.78-1.13-1.21-2.51-1.21-4" fill="#EA4335" />
  </svg>
);

const APPLE_SVG = (
  <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden>
    <path d="M12 2c-1.1 0-2.2.45-3.1 1.2-1.1.9-1.9 2.2-2.2 3.7-.3 1.5-.4 3-.4 4.5 0 1.5.1 3 .4 4.5.3 1.5 1.1 2.8 2.2 3.7.9.8 2 1.2 3.1 1.2s2.2-.45 3.1-1.2c1.1-.9 1.9-2.2 2.2-3.7.3-1.5.4-3 .4-4.5 0-1.5-.1-3-.4-4.5-.3-1.5-1.1-2.8-2.2-3.7-.9-.8-2-1.2-3.1-1.2m0 1c1.1 0 2 .9 2 2 0 .6-.2 1.2-.5 1.7-.3.5-.7 1-1.2 1.3-.5.3-1.1.5-1.8.5s-1.3-.2-1.8-.5c-.5-.3-.9-.8-1.2-1.3-.3-.5-.5-1.1-.5-1.7 0-1.1.9-2 2-2m0 16c-3.3 0-6-2.7-6-6 0-3.3 2.7-6 6-6s6 2.7 6 6-2.7 6-6 6" fill="currentColor" />
  </svg>
);

function ProviderIcon({ provider }: { provider: "google" | "apple" }): ReactNode {
  return provider === "google" ? GOOGLE_SVG : APPLE_SVG;
}

const LABELS: Record<string, string> = {
  google: "Google",
  apple: "Apple",
};

export interface SocialSignInButtonsProps {
  providers: { id: "google" | "apple"; disabled?: boolean; loading?: boolean }[];
  onSignIn: (provider: "google" | "apple") => Promise<void>;
  className?: string;
}

export function SocialSignInButtons({
  providers,
  onSignIn,
  className,
}: SocialSignInButtonsProps) {
  const handleClick = async (provider: "google" | "apple") => {
    const entry = providers.find((p) => p.id === provider);
    if (entry?.disabled) return;
    await onSignIn(provider);
  };

  return (
    <section className={cn("space-y-5", className)}>

      <div className="grid gap-3">
        {providers.map((provider) => {
          const disabled = Boolean(provider.disabled || provider.loading);
          return (
            <button
              key={provider.id}
              type="button"
              disabled={disabled}
              aria-busy={provider.loading || undefined}
              onClick={() => handleClick(provider.id)}
              className={cn(
                "relative flex items-center justify-center gap-3 w-full min-h-[50px] rounded-[3px] border border-line bg-paper px-4 py-3.5 text-[13px] font-semibold text-ink transition-all duration-300 select-none",
                disabled &&
                  "opacity-50 cursor-not-allowed pointer-events-none border-line/60",
                !disabled && "hover:border-brass/60 hover:bg-ivory",
              )}
            >
              <span className="shrink-0 grid h-4 w-4 place-items-center">{ProviderIcon({ provider: provider.id })}</span>
              <span className="flex-1 text-left">{LABELS[provider.id]}</span>
              {provider.loading && (
                <span className="absolute right-3 flex h-3 w-3 items-center justify-center">
                  <svg className="animate-spin h-full w-full text-ink" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l5-2.647z" />
                  </svg>
                </span>
              )}
            </button>
          );
        })}
      </div>
    </section>
  );
}
