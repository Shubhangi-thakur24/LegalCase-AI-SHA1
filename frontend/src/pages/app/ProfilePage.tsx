import { Link } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { formatDate, initialsOf } from "@/utils/format";
import { ContentContainer } from "@/components/layout/ContentContainer";
import { PageHeader, SectionTitle } from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { InlineNotice } from "@/components/ui/States";
import { AuthLoading } from "@/components/auth/states/AuthLoading";

const ROLE_LABEL: Record<string, string> = { member: "Member", admin: "Administrator", super_admin: "Super Administrator", reviewer: "Reviewer" };
const PROFESSIONAL_ROLE_LABEL: Record<string, string> = { ADVOCATE: "Advocate / Litigator", RESEARCHER: "Legal Researcher / Student", COUNSEL: "In-house Legal Counsel", INDIVIDUAL: "Individual / Litigant" };

export default function ProfilePage() {
  const { user, providerMode } = useAuth();
  if (!user) return <AuthLoading label="Loading your profile" fullScreen={false} />;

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
          <div className="flex gap-2">
            {user.role === "super_admin" && (
              <ButtonLink to="/workspace/admin" size="sm" variant="primary" className="bg-navy text-ivory">
                Admin Control Center
              </ButtonLink>
            )}
            <ButtonLink to="/settings#security" size="sm" variant="secondary">Security settings</ButtonLink>
            {(!user.professionalRole || !user.platformGoal || !user.roleDetail) && (
              <ButtonLink to="/onboarding" size="sm">Complete your profile</ButtonLink>
            )}
          </div>
        }
      />

      <div className="mt-8 grid gap-10 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-8">
          <div className="flex items-center gap-5">
            <span aria-hidden className="grid h-16 w-16 shrink-0 place-items-center bg-navy font-serif text-[1.4rem] font-semibold text-ivory">
              {initialsOf(user.fullName)}
            </span>
            <div className="min-w-0">
              <p className="truncate font-serif text-[1.6rem] font-medium leading-tight text-ink">{user.fullName}</p>
              <p className="mt-1 flex items-center gap-1.5 text-[13px] text-success">
                <ShieldCheck className="h-4 w-4" aria-hidden />
                {user.emailVerified ? "E-mail address verified" : "Verification pending"}
              </p>
            </div>
          </div>

          <dl className="mt-8 divide-y divide-line-soft border-y border-line">
            {rows.map(([label, value]) => (
              <div key={label} className="grid gap-1 py-4 sm:grid-cols-12 sm:gap-6">
                <dt className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-muted sm:col-span-4 sm:pt-1">{label}</dt>
                <dd className="break-words text-[15px] text-ink sm:col-span-8">{value}</dd>
              </div>
            ))}
          </dl>

          <InlineNotice className="mt-6">
            Profile details are managed by your account service and are read-only here. Changing your e-mail address or name will be available once the account service supports it.
          </InlineNotice>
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
