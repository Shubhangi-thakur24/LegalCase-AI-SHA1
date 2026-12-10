import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { KeyRound, LogOut, Trash2 } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useLanguage } from "@/services/preferences";
import type { DeliveryPreview } from "@/services/authService";
import { cn } from "@/utils/cn";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { InlineNotice } from "@/components/ui/States";
import { AuthAlert } from "@/components/auth/AuthAlert";
import { DeliveryPreviewPanel } from "@/components/auth/DeliveryPreview";
import { AuthLoading } from "@/components/auth/states/AuthLoading";
import { PrivacyBadge } from "@/components/legal/Badges";
import { apiRequest } from "@/services/apiClient";

const SECTIONS = [
  { id: "account", label: "Account" },
  { id: "security", label: "Security" },
  { id: "privacy", label: "Privacy" },
  { id: "language", label: "Language" },
  { id: "data", label: "Session & data" },
];

function Section({ id, title, description, children }: { id: string; title: string; description?: string; children: React.ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-24 grid gap-5 border-t border-line py-8 md:grid-cols-12 md:gap-8">
      <div className="md:col-span-4">
        <h2 id={`${id}-title`} className="font-serif text-[1.4rem] font-medium leading-tight text-ink">
          {title}
        </h2>
        {description && <p className="mt-2 text-[13px] leading-relaxed text-muted">{description}</p>}
      </div>
      <div className="min-w-0 space-y-5 md:col-span-8">{children}</div>
    </section>
  );
}

export default function SettingsPage() {
  const { user, providerMode, signOut, requestPasswordReset, wipeLocalData, busy, toAuthError } = useAuth();
  const [language, setLanguage] = useLanguage();
  const navigate = useNavigate();
  const location = useLocation();
  const [reset, setReset] = useState<{ delivery?: DeliveryPreview } | null>(null);
  const [resetError, setResetError] = useState<string | null>(null);
  const [signOutError, setSignOutError] = useState<string | null>(null);
  const [confirmWipe, setConfirmWipe] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deletePhrase, setDeletePhrase] = useState("");
  const [deletePassword, setDeletePassword] = useState("");
  const [deleteError, setDeleteError] = useState("");
  const [deletingAccount, setDeletingAccount] = useState(false);

  useEffect(() => {
    if (!location.hash) return;
    document.getElementById(location.hash.slice(1))?.scrollIntoView({ block: "start" });
  }, [location.hash]);

  if (!user) return <AuthLoading label="Loading settings" fullScreen={false} />;

  const sendReset = async () => {
    setResetError(null);
    setReset(null);
    try {
      const result = await requestPasswordReset(user.email);
      setReset({ delivery: result.delivery });
    } catch (error) {
      setResetError(toAuthError(error, "We could not start a password change. Please try again.").message);
    }
  };

  const handleSignOut = async () => {
    setSignOutError(null);
    try {
      await signOut();
      navigate("/", { replace: true });
    } catch (error) {
      setSignOutError(error instanceof Error ? error.message : "Sign out failed. Check your connection and try again.");
    }
  };

  const handleWipe = async () => {
    await wipeLocalData();
    navigate("/", { replace: true });
  };

  const handleDeleteAccount = async () => {
    setDeleteError("");
    setDeletingAccount(true);
    try {
      await apiRequest<void>("/auth/me", { method: "DELETE", body: { confirmation: deletePhrase, password: deletePassword || undefined } });
      await signOut();
      navigate("/", { replace: true });
    } catch (error) {
      setDeleteError(error instanceof Error ? error.message : "Account deletion could not be completed.");
    } finally {
      setDeletingAccount(false);
    }
  };

  return (
    <ContentContainer>
      <PageHeader eyebrow="Settings" title="Account, security and preferences." description="Only settings the platform can act on are shown here." />

      <div className="mt-2 grid gap-8 lg:grid-cols-12 lg:gap-12">
        <nav aria-label="Settings sections" className="min-w-0 lg:col-span-3">
          <ul className="no-scrollbar flex gap-4 overflow-x-auto border-b border-line py-4 lg:sticky lg:top-24 lg:flex-col lg:gap-0 lg:border-0">
            {SECTIONS.map((section) => (
              <li key={section.id}>
                <a href={`#${section.id}`} className="block whitespace-nowrap py-1.5 text-[13px] font-medium text-muted transition-colors hover:text-ink lg:border-l-2 lg:border-transparent lg:pl-4 lg:hover:border-brass">
                  {section.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="min-w-0 lg:col-span-9">
          <Section id="account" title="Account" description="Your identity across the workspace.">
            <dl className="grid gap-4 sm:grid-cols-2">
              {[
                ["Name", user.fullName],
                ["E-mail", user.email],
                ["Email status", user.emailVerified ? "Verified" : "Pending verification"],
                ["Phone", user.phone || "Not verified"],
                ["Organisation", user.organisation || "Not provided"],
                ["Role", user.rawRole || user.role],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted">{label}</dt>
                  <dd className="mt-1 break-words text-[14.5px] capitalize text-ink">{value}</dd>
                </div>
              ))}
            </dl>
            <InlineNotice>Name and e-mail changes are not yet supported by the account service.</InlineNotice>
          </Section>

          <Section id="security" title="Security" description="Passwords are changed through a single-use link, so the current password is never re-entered here.">
            <div className="flex flex-wrap items-center gap-3">
              <Button variant="secondary" size="sm" onClick={() => void sendReset()} loading={busy && !reset} leadingIcon={<KeyRound className="h-3.5 w-3.5" aria-hidden />}>
                Change password
              </Button>
              <Button variant="secondary" size="sm" onClick={() => navigate(`/verify-account?email=${encodeURIComponent(user.email)}`)}>
                Verify email code
              </Button>
              <Button variant="secondary" size="sm" onClick={() => navigate("/verify-otp")}>
                {user.phone ? "Update phone OTP" : "Verify phone OTP"}
              </Button>
              <span className="text-[12.5px] text-muted">Sends a reset link to {user.email}. Setting a new password ends every other session.</span>
            </div>
            <AuthAlert tone="error" show={Boolean(resetError)} title="Password change not started">
              {resetError}
            </AuthAlert>
            <AuthAlert tone="success" show={Boolean(reset)} title={reset?.delivery ? "Your reset link is ready." : "Check your e-mail."}>
              {reset?.delivery ? "Use the link below within sixty minutes." : "If the address is registered, a reset link is on its way. It expires in sixty minutes."}
            </AuthAlert>
            {reset?.delivery && <DeliveryPreviewPanel delivery={reset.delivery} kind="reset" />}
            <p className="text-[13px] leading-relaxed text-muted">
              Access tokens are signed, short-lived and held in memory only.
            </p>
          </Section>

          <Section id="privacy" title="Privacy" description="How case material and public sources are kept apart.">
            <div className="flex flex-wrap items-center gap-3 text-[13px] leading-relaxed text-muted">
              <PrivacyBadge level="private" />
              <span>Documents, questions and analyses belong to their case and are never used as public legal sources or shown to other accounts unless the case is shared.</span>
            </div>
            <div className="flex flex-wrap items-center gap-3 text-[13px] leading-relaxed text-muted">
              <PrivacyBadge level="public" />
              <span>Legal research searches public judgments, statutes and commentary only.</span>
            </div>
          </Section>

          <Section id="language" title="Language" description="Applies to the interface and is sent with every request so answers arrive in the language you read in.">
            <div role="radiogroup" aria-label="Interface language" className="grid gap-3 sm:grid-cols-2">
              {(
                [
                  { value: "en", title: "English", note: "Interface and explanations in English." },
                  { value: "hi", title: "हिन्दी", note: "इंटरफ़ेस और व्याख्याएँ हिन्दी में।" },
                ] as const
              ).map((option) => (
                <button
                  key={option.value}
                  type="button"
                  role="radio"
                  aria-checked={language === option.value}
                  onClick={() => setLanguage(option.value)}
                  className={cn("border px-4 py-4 text-left transition-colors duration-300", language === option.value ? "border-navy bg-paper" : "border-line bg-ivory hover:border-brass")}
                >
                  <p className={cn("font-serif text-[17px] text-ink", option.value === "hi" && "font-devanagari")}>{option.title}</p>
                  <p className={cn("mt-0.5 text-[12.5px] text-muted", option.value === "hi" && "font-devanagari")}>{option.note}</p>
                </button>
              ))}
            </div>
          </Section>

          <Section id="data" title="Session & data" description="Control this device's session and, in local secure mode, the accounts stored here.">
            <div className="flex flex-wrap items-center gap-3">
              {signOutError && <p role="alert" className="w-full text-sm text-danger">{signOutError}</p>}
              <Button variant="secondary" size="sm" onClick={() => void handleSignOut()} disabled={busy} leadingIcon={<LogOut className="h-3.5 w-3.5" aria-hidden />}>
                Log out of this device
              </Button>
              <span className="text-[12.5px] text-muted">Ends the current session and clears the access token.</span>
            </div>

            {providerMode === "local" && (
              <div className="border border-line bg-ivory p-4">
                <p className="text-[13px] font-semibold text-ink">Local accounts</p>
                <p className="mt-1 text-[12.5px] leading-relaxed text-muted">Remove every account and session stored in this browser. This cannot be undone.</p>
                {confirmWipe ? (
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button variant="destructive" size="sm" onClick={() => void handleWipe()} disabled={busy} leadingIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden />}>
                      Yes, remove everything
                    </Button>
                    <Button variant="secondary" size="sm" onClick={() => setConfirmWipe(false)}>
                      Keep my data
                    </Button>
                  </div>
                ) : (
                  <Button variant="secondary" size="sm" className="mt-3 !text-danger" onClick={() => setConfirmWipe(true)} leadingIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden />}>
                    Remove local accounts
                  </Button>
                )}
              </div>
            )}

            {providerMode === "http" && (
              <div className="border border-red-200 bg-red-50/40 p-4">
                <p className="text-[13px] font-semibold text-red-900">Delete account and data</p>
                <p className="mt-1 text-[12.5px] leading-relaxed text-red-900/80">Permanently deletes your account, owned cases, uploaded documents, saved library notes and highlights, and active sessions. Shared case uploads and access you granted may also be removed. This cannot be undone.</p>
                {confirmDelete ? (
                  <div className="mt-4 max-w-md space-y-3">
                    {deleteError && <p role="alert" className="text-sm text-red-800">{deleteError}</p>}
                    <label className="block text-xs font-medium text-ink">Type <span className="font-mono">DELETE MY ACCOUNT</span> to confirm<input value={deletePhrase} onChange={(event) => setDeletePhrase(event.target.value)} autoComplete="off" className="mt-1 w-full border border-line bg-white px-3 py-2 text-sm" /></label>
                    {!user.hasFirebaseLogin && <label className="block text-xs font-medium text-ink">Confirm your password<input type="password" value={deletePassword} onChange={(event) => setDeletePassword(event.target.value)} autoComplete="current-password" className="mt-1 w-full border border-line bg-white px-3 py-2 text-sm" /></label>}
                    <div className="flex flex-wrap gap-2">
                      <Button variant="destructive" size="sm" onClick={() => void handleDeleteAccount()} disabled={deletePhrase !== "DELETE MY ACCOUNT" || (!user.hasFirebaseLogin && !deletePassword) || deletingAccount} loading={deletingAccount} leadingIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden />}>Delete my account</Button>
                      <Button variant="secondary" size="sm" onClick={() => { setConfirmDelete(false); setDeleteError(""); }}>Cancel</Button>
                    </div>
                  </div>
                ) : <Button variant="secondary" size="sm" className="mt-3 !text-danger" onClick={() => setConfirmDelete(true)} leadingIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden />}>Delete account</Button>}
              </div>
            )}
          </Section>
        </div>
      </div>
    </ContentContainer>
  );
}
