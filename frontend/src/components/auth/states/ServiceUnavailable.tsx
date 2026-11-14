import { Link } from "react-router-dom";
import { Unplug } from "lucide-react";
import { StateScreen } from "./StateScreen";

/**
 * Shown when the platform API has not been reached, so an authenticated area
 * cannot be loaded. This is an honest empty/error state, not a mock session.
 */
export function ServiceUnavailable({ inline = false }: { inline?: boolean }) {
  const body = (
    <StateScreen
      eyebrow="Workspace unavailable"
      tone="neutral"
      title="The platform API is not connected yet."
      description="LegalCase could not confirm a session for this area. No sample data has been invented to fill the space. Sign in to continue, or connect the platform API for shared accounts."
      icon={<Unplug className="h-6 w-6" aria-hidden />}
      primary={{ label: "Back to home", to: "/" }}
      secondary={{ label: "Try sign in", to: "/login" }}
    >
      <div className="border-t border-line pt-6">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">Connecting the stack</p>
        <p className="mt-2 text-[13px] leading-relaxed text-muted">
          Without an API address, registration and sign-in run in local secure mode on this device. To share accounts
          across devices:
        </p>
        <ol className="mt-3 space-y-2.5 text-[13.5px] leading-relaxed text-muted">
          <li>
            <span className="font-semibold text-ink">1.</span> Run the FastAPI service and expose it at a reachable origin.
          </li>
          <li>
            <span className="font-semibold text-ink">2.</span> Set{" "}
            <code className="rounded-[2px] bg-ivory px-1.5 py-0.5 font-sans text-[12.5px] text-ink">VITE_API_BASE_URL</code>{" "}
            to that address, for example <code className="font-sans text-[12.5px] text-ink">https://api.legalcase.example</code>.
          </li>
          <li>
            <span className="font-semibold text-ink">3.</span> Ensure <code className="font-sans text-[12.5px] text-ink">/auth/me</code>,{" "}
            <code className="font-sans text-[12.5px] text-ink">/auth/login</code> and{" "}
            <code className="font-sans text-[12.5px] text-ink">/auth/refresh</code> respond with JSON.
          </li>
        </ol>
        <p className="mt-5 text-[13px] leading-relaxed text-muted">
          Want to see the workspace interface in the meantime?{" "}
          <Link to="/workspace/preview" className="link-brass">
            Open a labelled interface preview
          </Link>{" "}
          — it is clearly marked and not a live session.
        </p>
      </div>
    </StateScreen>
  );

  return inline ? <div className="py-12">{body}</div> : body;
}
