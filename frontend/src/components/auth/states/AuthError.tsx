import { CircleAlert } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { StateScreen } from "./StateScreen";

const REASONS: Record<string, { title: string; description: string }> = {
  invalid_link: {
    title: "That link is no longer valid.",
    description:
      "Security links in e-mails are single-use and expire after a short period. Request a fresh link and open it within the stated window.",
  },
  verification_failed: {
    title: "We could not verify your account.",
    description:
      "The verification request was not completed. Enter the six-digit code from your e-mail on the verification page, or ask for a new one.",
  },
  reset_failed: {
    title: "Your password was not changed.",
    description:
      "The reset request did not go through, so your current password still works. Request a new reset link and try again.",
  },
  provider: {
    title: "The sign-in provider could not be reached.",
    description:
      "We could not complete sign-in with your chosen provider. You can retry, or use your e-mail address and password instead.",
  },
  default: {
    title: "Something went wrong.",
    description:
      "An unexpected error stopped the authentication flow. Your details were not sent anywhere and no changes were made to your account.",
  },
};

export function AuthError() {
  const [params] = useSearchParams();
  const reason = params.get("reason") ?? "default";
  const copy = REASONS[reason] ?? REASONS.default;
  const reference = params.get("ref");

  return (
    <StateScreen
      eyebrow="Authentication error"
      tone="error"
      title={copy.title}
      description={copy.description}
      icon={<CircleAlert className="h-6 w-6" aria-hidden />}
      primary={{ label: "Back to sign in", to: "/login" }}
      secondary={{ label: "Request help", to: "/forgot-password" }}
      code={reference ?? undefined}
    >
      <div className="border-t border-line pt-6">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">What you can do now</p>
        <ol className="mt-3 space-y-2.5 text-[13.5px] leading-relaxed text-muted">
          <li>
            <span className="font-semibold text-ink">1.</span> Retry once — temporary network interruptions are the most
            common cause.
          </li>
          <li>
            <span className="font-semibold text-ink">2.</span> If you followed a link from e-mail, open the newest message
            and use that link.
          </li>
          <li>
            <span className="font-semibold text-ink">3.</span> If the error repeats, note the reference code above so
            support can trace the request.
          </li>
        </ol>
      </div>
    </StateScreen>
  );
}
