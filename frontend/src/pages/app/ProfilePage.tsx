import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useAvatarSrc } from "@/hooks/useAvatarSrc";
import { formatDate, initialsOf } from "@/utils/format";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader, SectionTitle } from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { AuthLoading } from "@/components/auth/states/AuthLoading";
import { ApiError, uploadAvatar } from "@/services/apiClient";

const ROLE_LABEL: Record<string, string> = { member: "Member", admin: "Administrator", super_admin: "Super Administrator", reviewer: "Reviewer" };
const PROFESSIONAL_ROLE_LABEL: Record<string, string> = { ADVOCATE: "Advocate / Litigator", RESEARCHER: "Legal Researcher / Student", COUNSEL: "In-house Legal Counsel", INDIVIDUAL: "Individual / Litigant" };

export default function ProfilePage() {
  const { user, providerMode, updateProfile } = useAuth();
  const [saving, setSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState("");
  const [saveError, setSaveError] = useState("");
  const [fullName, setFullName] = useState(user?.fullName ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [avatarProgress, setAvatarProgress] = useState<number | null>(null);
  const [avatarError, setAvatarError] = useState("");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const avatarSrc = useAvatarSrc(user?.avatarUrl);
  if (!user) return <AuthLoading label="Loading your profile" fullScreen={false} />;

  const saveProfile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    setSaving(true); setSaveMessage(""); setSaveError(""); setFieldErrors({});
    try {
      await updateProfile({
        ...(fullName.trim() !== user.fullName ? { full_name: fullName.trim() } : {}),
        ...(email.trim().toLowerCase() !== user.email.toLowerCase() ? { email: email.trim() } : {}),
        professional_role: String(values.get("professionalRole") || ""),
        platform_goal: String(values.get("platformGoal") || ""),
        role_detail: String(values.get("roleDetail") || ""),
        linkedin_url: String(values.get("linkedinUrl") || ""),
      });
      setSaveMessage("Profile preferences saved.");
    } catch (error) {
      if (error instanceof ApiError) setFieldErrors(error.fieldErrors);
      setSaveError(error instanceof Error ? error.message : "Profile could not be saved. Please try again.");
    } finally { setSaving(false); }
  };

  const rows = [
    ["Full name", user.fullName],
    ["E-mail address", user.email],
    ["Organisation, chamber or institution", user.organisation || "Not provided"],
    ["Role", ROLE_LABEL[user.role] ?? user.role],
    ["Professional role", PROFESSIONAL_ROLE_LABEL[user.professionalRole ?? ""] || "Not provided"],
    ["Primary use", user.platformGoal || "Not provided"],
    ["Role details", user.roleDetail || "Not provided"],
    ["LinkedIn", user.linkedinUrl || "Not provided"],
    ["Member since", user.createdAt ? formatDate(user.createdAt) : "—"],
  ];

  return (
    <ContentContainer>
      <PageHeader
        eyebrow="Profile"
        title="Your account."
        description="The identity attached to your cases, documents and hearings."
        actions={
          <div className="flex flex-wrap gap-2">
            {user.role === "super_admin" && (
              <ButtonLink to="/workspace/admin" size="sm" variant="primary" className="bg-navy text-ivory">
                Admin Control Center
              </ButtonLink>
            )}
            <ButtonLink to="/settings#security" size="sm" variant="secondary">Security settings</ButtonLink>
            <a href="#personal-information" className="inline-flex items-center rounded border border-line px-3 py-2 text-xs font-medium hover:border-brass">Edit permitted details</a>
          </div>
        }
      />

      <div className="mt-8 grid gap-10 lg:grid-cols-12 lg:gap-12">
        <div className="min-w-0 lg:col-span-8">
          <div className="flex items-center gap-5">
            {avatarSrc ? <img src={avatarSrc} alt={`${user.fullName} profile`} className="h-16 w-16 shrink-0 rounded-full border border-line object-cover" /> : <span aria-hidden className="grid h-16 w-16 shrink-0 place-items-center rounded-full bg-navy font-serif text-[1.4rem] font-semibold text-ivory">{initialsOf(user.fullName)}</span>}
            <div className="min-w-0">
              <p className="truncate font-serif text-[1.6rem] font-medium leading-tight text-ink">{user.fullName}</p>
              <p className="mt-1 flex items-center gap-1.5 text-[13px] text-success">
                <ShieldCheck className="h-4 w-4" aria-hidden />
                {user.emailVerified ? "E-mail address verified" : "Verification pending"}
              </p>
            </div>
          </div>

          <section id="personal-information" className="mt-8 border-y border-line py-5">
            <SectionTitle title="Personal information" />
            <form onSubmit={saveProfile} className="mt-4 grid gap-4 sm:grid-cols-2">
              <label className="text-xs font-medium text-muted">Full name<input name="fullName" required minLength={1} maxLength={255} value={fullName} onChange={(event) => setFullName(event.target.value)} className="mt-1 block w-full rounded border border-line bg-paper px-3 py-2.5 text-sm text-ink" aria-label="Full name" aria-invalid={Boolean(fieldErrors.full_name)} />{fieldErrors.full_name && <span className="text-walnut" role="alert">{fieldErrors.full_name}</span>}</label>
              <label className="text-xs font-medium text-muted">E-mail address<input name="email" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} className="mt-1 block w-full rounded border border-line bg-paper px-3 py-2.5 text-sm text-ink" aria-label="E-mail address" aria-invalid={Boolean(fieldErrors.email)} />{fieldErrors.email && <span className="text-walnut" role="alert">{fieldErrors.email}</span>}{user.pendingEmail && <span className="mt-1 block text-amber-800">Verification sent to {user.pendingEmail}; your sign-in e-mail remains unchanged until verified.</span>}</label>
              <div className="flex gap-2 sm:col-span-2"><button type="submit" disabled={saving} aria-busy={saving || undefined} data-loop-loader={saving ? "true" : undefined} className="rounded bg-navy px-4 py-2 text-sm font-semibold text-ivory disabled:opacity-60">{saving ? "Saving…" : "Save changes"}</button><button type="button" onClick={() => { setFullName(user.fullName); setEmail(user.email); setSaveError(""); setSaveMessage(""); }} className="rounded border border-line px-4 py-2 text-sm">Cancel</button>{saveMessage && <span role="status" className="self-center text-sm text-success">{saveMessage}</span>}{saveError && <span role="alert" className="self-center text-sm text-walnut">{saveError}</span>}</div>
            </form>
            <dl className="mt-4 divide-y divide-line-soft">
            {rows.map(([label, value]) => (
              <div key={label} className="grid gap-1 py-4 sm:grid-cols-12 sm:gap-6">
                <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted sm:col-span-4 sm:pt-1">{label}</dt>
                <dd className="break-words text-[15px] text-ink sm:col-span-8">{value}</dd>
              </div>
            ))}
            </dl>
          </section>

          <section className="mt-6 flex items-center gap-4 rounded border border-line bg-paper p-4">
            {avatarSrc ? <img src={avatarSrc} alt="" className="h-12 w-12 rounded-full border border-line object-cover" /> : <span className="grid h-12 w-12 place-items-center rounded-full bg-navy font-serif font-semibold text-ivory">{initialsOf(user.fullName)}</span>}
            <div><h2 className="font-serif text-lg text-ink">Profile picture</h2><p className="text-xs text-muted">PNG or JPEG image.</p><label className="mt-2 inline-flex cursor-pointer rounded border border-line px-3 py-1.5 text-xs">Choose picture<input type="file" accept="image/png,image/jpeg" className="sr-only" onChange={async (event) => { const input = event.currentTarget; const file = input.files?.[0]; if (!file) return; setAvatarError(""); if (!/^image\/(png|jpeg)$/.test(file.type)) { setAvatarError("Choose a PNG or JPEG image."); input.value = ""; return; } setAvatarProgress(0); try { await uploadAvatar(file, setAvatarProgress); await updateProfile({}); setSaveMessage("Profile picture updated."); } catch (error) { setAvatarError(error instanceof Error ? error.message : "Picture upload failed."); } finally { setAvatarProgress(null); input.value = ""; } }} /></label>{avatarProgress !== null && <span className="ml-3 text-xs" role="status">Uploading {avatarProgress}%</span>}{avatarError && <p role="alert" className="mt-1 text-xs text-walnut">{avatarError}</p>}</div>
          </section>

          <section className="mt-7 border-b border-line pb-6">
            <SectionTitle title="Application profile" />
            <p className="mt-2 text-sm text-muted">These permitted fields are saved through your authenticated account service.</p>
            <form onSubmit={saveProfile} className="mt-4 grid gap-4 sm:grid-cols-2">
              <label className="text-xs font-medium text-muted">Professional role<select name="professionalRole" defaultValue={user.professionalRole ?? ""} className="mt-1 block w-full rounded border border-line bg-paper px-3 py-2.5 text-sm text-ink"><option value="">Select a role</option><option value="ADVOCATE">Advocate / Litigator</option><option value="RESEARCHER">Legal Researcher / Student</option><option value="COUNSEL">In-house Legal Counsel</option><option value="INDIVIDUAL">Individual / Litigant</option></select></label>
              <label className="text-xs font-medium text-muted">Primary use<input name="platformGoal" defaultValue={user.platformGoal ?? ""} maxLength={160} className="mt-1 block w-full rounded border border-line bg-paper px-3 py-2.5 text-sm text-ink" /></label>
              <label className="text-xs font-medium text-muted">Role details<input name="roleDetail" defaultValue={user.roleDetail ?? ""} maxLength={160} className="mt-1 block w-full rounded border border-line bg-paper px-3 py-2.5 text-sm text-ink" /></label>
              <label className="text-xs font-medium text-muted">LinkedIn profile<input name="linkedinUrl" type="url" defaultValue={user.linkedinUrl ?? ""} placeholder="https://www.linkedin.com/in/…" className="mt-1 block w-full rounded border border-line bg-paper px-3 py-2.5 text-sm text-ink" /></label>
              <div className="flex flex-wrap items-center gap-3 sm:col-span-2"><button type="submit" disabled={saving} aria-busy={saving || undefined} data-loop-loader={saving ? "true" : undefined} className="rounded bg-navy px-4 py-2 text-sm font-semibold text-ivory disabled:opacity-60">{saving ? "Saving…" : "Save profile"}</button>{saveMessage && <span role="status" className="text-sm text-success">{saveMessage}</span>}{saveError && <span role="alert" className="text-sm text-walnut">{saveError}</span>}</div>
            </form>
          </section>
        </div>

        <aside className="lg:col-span-4">
          <SectionTitle title="Account & security" />
          <p className="mt-4 text-[13.5px] leading-relaxed text-muted">
            {providerMode === "local"
              ? "This account is stored on this device only. Removing site data removes the account."
              : "Your profile, matters, and research history are synced securely across sessions."}
          </p>
          <div className="mt-5">
            <Link to="/settings#data" className="link-brass">
              Session &amp; data settings
            </Link>
          </div>
          <div className="mt-4 space-y-2 text-sm"><Link to="/settings#security" className="block link-brass">Security and sessions</Link><Link to="/settings#privacy" className="block link-brass">Notification and privacy preferences</Link><Link to="/settings#language" className="block link-brass">Application preferences</Link></div>

          {user.role === "super_admin" && (
            <div className="mt-6 border-2 border-navy/20 bg-paper p-5 shadow-sm">
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center rounded bg-navy px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-ivory">
                  Level 3 Authority
                </span>
                <span className="font-serif text-sm font-semibold text-ink">Super Administrator</span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-muted">
                You have exclusive platform privileges to view real-time data analytics, test working APIs, inspect core infrastructure services, and manage customers.
              </p>
              <div className="mt-4">
                <ButtonLink to="/workspace/admin" size="sm" variant="primary" className="w-full justify-center">
                  Launch Admin Control Center →
                </ButtonLink>
              </div>
            </div>
          )}
        </aside>
      </div>
    </ContentContainer>
  );
}
