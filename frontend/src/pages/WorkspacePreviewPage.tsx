import { Link } from "react-router-dom";
import { Eye, FileText, LogOut, Search, ShieldAlert } from "lucide-react";
import { AuthStatus } from "@/components/auth/AuthStatus";
import { StateScreen } from "@/components/auth/states/StateScreen";
import { useAuth } from "@/hooks/useAuth";

const PREVIEW_FEATURES = [
  {
    Icon: FileText,
    title: "Documents",
    detail: "Structure, page markers and evidence highlights for every uploaded file.",
  },
  {
    Icon: Search,
    title: "Research",
    detail: "Semantic retrieval across provisions, commentary and comparable matters.",
  },
  {
    Icon: LogOut,
    title: "Session control",
    detail: "Short-lived access tokens renewed by a secure httpOnly refresh cookie.",
  },
];

/**
 * A clearly labelled look at the authenticated interface. It renders no account
 * data and is not a live session — <ProtectedRoute /> guards the real workspace.
 */
export function WorkspacePreviewPage() {
  const { status, user } = useAuth();

  return (
    <div className="min-h-screen bg-ivory">
      <div className="border-b border-warning/40 bg-warning-soft">
        <div className="container-x flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5">
          <Eye className="h-3.5 w-3.5 text-warning" aria-hidden />
          <p className="text-[12.5px] font-semibold text-warning">
            Interface preview — not a live session.
          </p>
          <p className="text-[12.5px] text-ink/70">
            The real workspace at{" "}
            <Link to="/dashboard" className="link-brass !text-[12.5px]">
              /dashboard
            </Link>{" "}
            requires an authenticated session.
          </p>
        </div>
      </div>

      <header className="sticky top-0 z-30 border-b border-line bg-paper/90 backdrop-blur-md">
        <div className="container-x flex h-16 items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5" aria-label="LegalCase AI home">
            <span className="relative grid h-8 w-8 place-items-center border border-line">
              <span className="h-3 w-3 rotate-45 border border-brass" />
              <span className="absolute h-1 w-1 rounded-full bg-navy" />
            </span>
            <span className="flex items-baseline gap-1.5">
              <span className="font-serif text-[1.3rem] font-semibold leading-none text-ink">LegalCase</span>
              <span className="font-sans text-[9.5px] font-bold tracking-[0.2em] text-brass">AI</span>
            </span>
          </Link>
          {status === "authenticated" && user ? (
            <AuthStatus />
          ) : (
            <Link to="/login" className="btn-primary !py-2.5 !text-[12px]">
              Sign in for the real workspace
            </Link>
          )}
        </div>
      </header>

      <main id="main" className="container-x py-14">
        <div className="grid gap-10 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <p className="eyebrow">Inside the workspace</p>
            <h1 className="display mt-4 text-[2.2rem] sm:text-[2.9rem]">
              Where documents, evidence and <span className="italic font-normal text-walnut">reasoning</span> meet.
            </h1>
            <p className="mt-4 max-w-xl text-[15.5px] leading-[1.72] text-muted">
              After signing in, the workspace opens on your own material. Each document keeps its page structure, its
              evidence markers and the analysis that refers to them, so nothing is presented without a source.
            </p>

            <div className="mt-10 grid gap-4 sm:grid-cols-3">
              {PREVIEW_FEATURES.map(({ Icon, title, detail }) => (
                <div key={title} className="border-t border-line pt-5">
                  <Icon className="h-4 w-4 text-brass" aria-hidden />
                  <h2 className="mt-3 font-serif text-[1.2rem] font-medium text-ink">{title}</h2>
                  <p className="mt-1.5 text-[13px] leading-relaxed text-muted">{detail}</p>
                </div>
              ))}
            </div>

            <div className="mt-10 border border-dashed border-line bg-paper/60 p-8 text-center">
              <p className="font-serif text-[1.3rem] text-ink">No documents in this workspace yet</p>
              <p className="mx-auto mt-2 max-w-md text-[13.5px] leading-relaxed text-muted">
                This empty state is shown exactly as it will appear to a new account — no sample files, no invented
                data.
              </p>
            </div>
          </div>

          <div className="lg:col-span-5">
            <StateScreen
              eyebrow="Authentication states"
              tone="indigo"
              title="Every state, designed."
              description="The authentication layer ships with a considered response for each situation a user can meet."
              icon={<ShieldAlert className="h-6 w-6" aria-hidden />}
              narrow
            >
              <ul className="grid gap-2.5 border-t border-line pt-6">
                {[
                  ["Loading", "Session restore and route guards", "/auth/loading"],
                  ["Session expired", "Refresh token no longer accepted", "/session-expired"],
                  ["Unauthorized", "Role does not permit the route", "/unauthorized"],
                  ["Authentication error", "Expired or misused link", "/auth/error?reason=invalid_link"],
                  ["Success", "Verified, password set, signed in", "/auth/success?type=verified"],
                ].map(([label, detail, to]) => (
                  <li key={label}>
                    <Link
                      to={to}
                      className="group flex items-center justify-between gap-4 border border-line-soft bg-paper px-3.5 py-3 transition-colors hover:border-indigo-ai/40 hover:bg-indigo-soft/40"
                    >
                      <span>
                        <span className="block text-[13.5px] font-semibold text-ink">{label}</span>
                        <span className="block text-[12.5px] text-muted">{detail}</span>
                      </span>
                      <span
                        aria-hidden
                        className="text-muted transition-transform duration-300 group-hover:translate-x-1 group-hover:text-indigo-ai"
                      >
                        →
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </StateScreen>
          </div>
        </div>
      </main>
    </div>
  );
}
