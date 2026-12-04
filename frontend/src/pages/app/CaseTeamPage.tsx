import { useEffect, useState, type FormEvent } from "react";
import { Globe, Lock, ShieldCheck, Trash2, UserPlus, UserRound, Users } from "lucide-react";
import { casesApi, type CaseAccessMember } from "@/api/cases";
import { describeError } from "@/api/client";
import type { CaseSecurityLevel } from "@/api/types";
import { useAuth } from "@/hooks/useAuth";
import { useCase } from "@/components/layout/CaseWorkspaceLayout";
import { PageHeader, SectionTitle } from "@/components/layout/PageHeader";
import { PrivacyBadge } from "@/components/legal/Badges";
import { Button } from "@/components/ui/Button";
import { InlineNotice } from "@/components/ui/States";
import { AuthLoading } from "@/components/auth/states/AuthLoading";
import { WorkingIndicator } from "@/components/ui/States";
import { cn } from "@/utils/cn";
import { getKnownCaseAccess } from "@/utils/caseTeamAccess";
import { formatDate } from "@/utils/format";

const SECURITY_TIERS: Array<{
  value: CaseSecurityLevel;
  title: string;
  subtitle: string;
  description: string;
  icon: typeof Lock;
  activeClass: string;
  accentText: string;
  iconBg: string;
}> = [
  {
    value: "PRIVATE",
    title: "Private",
    subtitle: "Lead Counsel Only",
    description: "Confidential client-attorney matter for the case owner only. Existing collaborator grants are revoked when you switch to this tier.",
    icon: Lock,
    activeClass: "border-brass bg-brass/10 ring-1 ring-brass",
    accentText: "text-brass",
    iconBg: "bg-brass/10 text-brass",
  },
  {
    value: "RESTRICTED",
    title: "Restricted",
    subtitle: "Chamber Team / Firm",
    description: "Shared with assigned advocates and chamber juniors with explicit viewer or editor access.",
    icon: Users,
    activeClass: "border-indigo-ai bg-indigo-ai/10 ring-1 ring-indigo-ai",
    accentText: "text-indigo-ai",
    iconBg: "bg-indigo-ai/10 text-indigo-ai",
  },
  {
    value: "PUBLIC",
    title: "Public",
    subtitle: "Open Legal Docket",
    description: "Open docket matter readable by all authenticated advocates in the workspace.",
    icon: Globe,
    activeClass: "border-emerald-600 bg-emerald-50 ring-1 ring-emerald-600",
    accentText: "text-emerald-700",
    iconBg: "bg-emerald-100 text-emerald-700",
  },
];

function resolveSecurityLevel(value?: string | null): CaseSecurityLevel {
  if (value === "PUBLIC" || value === "RESTRICTED") return value;
  return "PRIVATE";
}

export default function CaseTeamPage() {
  const caseRecord = useCase();
  const { user } = useAuth();
  const access = getKnownCaseAccess(caseRecord.ownerId ?? undefined, user);
  const isOwner = Boolean(access.currentUser?.isCaseOwner);

  const [securityLevel, setSecurityLevel] = useState<CaseSecurityLevel>(() =>
    resolveSecurityLevel(caseRecord.securityLevel || caseRecord.security_level)
  );
  const [savingTier, setSavingTier] = useState(false);
  const [tierMessage, setTierMessage] = useState<{ tone: "success" | "warning"; text: string } | null>(null);

  const [members, setMembers] = useState<CaseAccessMember[]>([]);
  const [loadingMembers, setLoadingMembers] = useState(true);
  const [rosterError, setRosterError] = useState<string | null>(null);

  const [inviteTarget, setInviteTarget] = useState("");
  const [inviteRole, setInviteRole] = useState<"VIEWER" | "EDITOR">("VIEWER");
  const [inviting, setInviting] = useState(false);
  const [revokingId, setRevokingId] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<{ tone: "success" | "warning"; text: string } | null>(null);

  useEffect(() => {
    setSecurityLevel(resolveSecurityLevel(caseRecord.securityLevel || caseRecord.security_level));
  }, [caseRecord.id, caseRecord.securityLevel, caseRecord.security_level]);

  useEffect(() => {
    const controller = new AbortController();
    setLoadingMembers(true);
    setRosterError(null);
    casesApi
      .listAccess(caseRecord.id, controller.signal)
      .then((rows) => {
        if (!controller.signal.aborted) setMembers(rows);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setRosterError(describeError(err, "loading collaborators").detail || "Unable to load collaborator roster.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingMembers(false);
      });
    return () => controller.abort();
  }, [caseRecord.id]);

  if (!access.currentUser) return <AuthLoading label="Loading access details" fullScreen={false} />;

  const handleSelectTier = async (nextTier: CaseSecurityLevel) => {
    if (!isOwner || savingTier || nextTier === securityLevel) return;
    const prevTier = securityLevel;
    if ((prevTier === "PRIVATE" || nextTier === "PRIVATE") && members.length > 0) {
      if (!window.confirm("Changing to or from PRIVATE revokes all current collaborator grants. Continue?")) return;
    }
    setSecurityLevel(nextTier);
    setSavingTier(true);
    setTierMessage(null);
    try {
      const updated = await casesApi.update(caseRecord.id, { securityLevel: nextTier });
      setSecurityLevel(resolveSecurityLevel(updated.securityLevel || updated.security_level));
      if (prevTier === "PRIVATE" || nextTier === "PRIVATE") setMembers([]);
      setTierMessage({
        tone: "success",
        text: `Security tier updated to ${nextTier}.${prevTier === "PRIVATE" || nextTier === "PRIVATE" ? " Existing collaborator grants were revoked." : ""}`,
      });
    } catch (err) {
      setSecurityLevel(prevTier);
      setTierMessage({
        tone: "warning",
        text: describeError(err, "updating security tier").detail || "Could not update security tier.",
      });
    } finally {
      setSavingTier(false);
    }
  };

  const handleGrantAccess = async (e: FormEvent) => {
    e.preventDefault();
    const target = inviteTarget.trim();
    if (!isOwner || !target || inviting) return;
    setInviting(true);
    setActionMessage(null);
    try {
      const member = await casesApi.grantAccess(caseRecord.id, target, inviteRole);
      setMembers((prev) => {
        const filtered = prev.filter((item) => item.userId !== member.userId);
        return [...filtered, member];
      });
      setInviteTarget("");
      setActionMessage({
        tone: "success",
        text: `Granted ${member.accessRole} access to ${member.fullName || member.email}.`,
      });
    } catch (err) {
      setActionMessage({
        tone: "warning",
        text: describeError(err, "granting collaborator access").detail || "Could not grant collaborator access.",
      });
    } finally {
      setInviting(false);
    }
  };

  const handleRevokeAccess = async (targetUserId: string, label: string) => {
    if (!isOwner || revokingId) return;
    setRevokingId(targetUserId);
    setActionMessage(null);
    try {
      await casesApi.revokeAccess(caseRecord.id, targetUserId);
      setMembers((prev) => prev.filter((item) => item.userId !== targetUserId));
      setActionMessage({ tone: "success", text: `Revoked access for ${label}.` });
    } catch (err) {
      setActionMessage({
        tone: "warning",
        text: describeError(err, "revoking collaborator access").detail || "Could not revoke collaborator access.",
      });
    } finally {
      setRevokingId(null);
    }
  };

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Case access"
        title="Team and access"
        description="Manage workspace confidentiality tiers and collaborator permissions for this case."
        meta={<PrivacyBadge level={securityLevel} />}
      />

      <section aria-labelledby="security-tier-heading" className="space-y-4">
        <SectionTitle
          title={<span id="security-tier-heading">Security Mode &amp; Confidentiality Tier</span>}
          description={
            isOwner
              ? "Select who can discover and open this case workspace."
              : "Read-only view. Only the case owner can change the confidentiality tier."
          }
          action={<PrivacyBadge level={securityLevel} />}
        />

        <div role="radiogroup" aria-label="Case security tier" className="grid gap-3 sm:grid-cols-3">
          {SECURITY_TIERS.map((tier) => {
            const Icon = tier.icon;
            const active = securityLevel === tier.value;
            return (
              <button
                key={tier.value}
                type="button"
                role="radio"
                aria-checked={active}
                aria-busy={savingTier && active || undefined}
                data-loop-loader={savingTier && active ? "true" : undefined}
                disabled={!isOwner || savingTier}
                onClick={() => void handleSelectTier(tier.value)}
                className={cn(
                  "flex flex-col items-start gap-2.5 rounded border p-4 text-left transition-all",
                  active ? tier.activeClass : "border-line bg-paper",
                  isOwner && !savingTier && !active && "hover:border-brass/40",
                  (!isOwner || savingTier) && "cursor-default opacity-85"
                )}
              >
                <div className="flex w-full items-center justify-between">
                  <span className={cn("inline-flex h-8 w-8 items-center justify-center rounded-full", tier.iconBg)}>
                    <Icon className="h-4 w-4" aria-hidden />
                  </span>
                  {active && (
                    <span className={cn("text-[11px] font-semibold uppercase tracking-wider", tier.accentText)}>
                      {savingTier ? "Saving…" : "Active"}
                    </span>
                  )}
                </div>
                <div>
                  <h3 className="font-serif text-[15px] font-bold text-ink">{tier.title}</h3>
                  <p className={cn("mt-0.5 text-[11px] font-medium", tier.accentText)}>{tier.subtitle}</p>
                </div>
                <p className="text-[12px] leading-relaxed text-muted">{tier.description}</p>
              </button>
            );
          })}
        </div>

        {tierMessage && <InlineNotice tone={tierMessage.tone}>{tierMessage.text}</InlineNotice>}
      </section>

      <section aria-labelledby="collaborators-heading" className="space-y-4">
        <SectionTitle
          title={<span id="collaborators-heading">Case Collaborators &amp; Access Roster</span>}
          description="Collaborators can be invited for RESTRICTED and PUBLIC cases. PRIVATE cases are accessible only to the case owner."
        />

        {isOwner && securityLevel !== "PRIVATE" && (
          <form onSubmit={(e) => void handleGrantAccess(e)} className="flex flex-col gap-3 rounded border border-line bg-paper p-4 sm:flex-row sm:items-end">
            <div className="min-w-0 flex-1">
              <label htmlFor="invite-collaborator" className="field-label">
                Collaborator email or account ID
              </label>
              <input
                id="invite-collaborator"
                type="text"
                value={inviteTarget}
                onChange={(e) => setInviteTarget(e.target.value)}
                placeholder="advocate@chambers.in or user UUID"
                className="field-input"
                disabled={inviting}
              />
            </div>
            <div className="sm:w-40">
              <label htmlFor="invite-role" className="field-label">
                Role
              </label>
              <select
                id="invite-role"
                value={inviteRole}
                onChange={(e) => setInviteRole(e.target.value as "VIEWER" | "EDITOR")}
                className="field-input"
                disabled={inviting}
              >
                <option value="VIEWER">Viewer</option>
                <option value="EDITOR">Editor</option>
              </select>
            </div>
            <Button
              type="submit"
              size="sm"
              loading={inviting}
              disabled={!inviteTarget.trim()}
              leadingIcon={<UserPlus className="h-3.5 w-3.5" aria-hidden />}
            >
              Grant access
            </Button>
          </form>
        )}

        {actionMessage && <InlineNotice tone={actionMessage.tone}>{actionMessage.text}</InlineNotice>}
        {securityLevel === "PRIVATE" && members.length > 0 && (
          <InlineNotice tone="warning">
            These legacy grant records do not provide access while this case is PRIVATE. Changing tiers revokes them.
          </InlineNotice>
        )}
        {rosterError && <InlineNotice tone="warning">{rosterError}</InlineNotice>}

        <ul className="divide-y divide-line">
          {access.caseOwner && (
            <li className="flex items-start gap-4 py-4">
              <span className="grid h-9 w-9 shrink-0 place-items-center border border-line bg-paper text-brass" aria-hidden>
                <ShieldCheck className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-[13.5px] font-semibold text-ink">
                  {access.caseOwner.isCurrentUser ? `${access.caseOwner.fullName ?? "You"} (you)` : "Case owner"}
                </p>
                {access.caseOwner.email && <p className="mt-0.5 text-[12.5px] text-muted">{access.caseOwner.email}</p>}
                <p className="mt-1 break-all font-mono text-[11.5px] text-muted">Account ID: {access.caseOwner.id}</p>
                <p className="mt-1 text-[12px] text-walnut">Owner · Full workspace &amp; access control</p>
              </div>
            </li>
          )}

          {loadingMembers ? (
            <li className="py-5"><WorkingIndicator label="Loading collaborators" /></li>
          ) : members.length === 0 ? (
            <li className="py-5 text-[13px] text-muted">
              No additional collaborators have been granted access to this case.
            </li>
          ) : (
            members.map((member) => {
              const displayName = member.fullName?.trim() || member.email;
              const isSelf = member.userId === access.currentUser?.id;
              return (
                <li key={member.userId} className="flex items-start justify-between gap-4 py-4">
                  <div className="flex min-w-0 items-start gap-4">
                    <span className="grid h-9 w-9 shrink-0 place-items-center border border-line bg-paper text-muted" aria-hidden>
                      <UserRound className="h-4 w-4" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-[13.5px] font-semibold text-ink">
                        {displayName}
                        {isSelf ? " (you)" : ""}
                      </p>
                      <p className="mt-0.5 text-[12.5px] text-muted">{member.email}</p>
                      <p className="mt-1 break-all font-mono text-[11.5px] text-muted">Account ID: {member.userId}</p>
                      <p className="mt-1 text-[12px] text-walnut">
                        {securityLevel === "PRIVATE"
                          ? `Inactive grant · Recorded ${formatDate(member.grantedAt)}`
                          : `Role: ${member.accessRole} · Granted ${formatDate(member.grantedAt)}`}
                      </p>
                    </div>
                  </div>
                  {isOwner && (
                    <Button
                      size="sm"
                      variant="ghost"
                      loading={revokingId === member.userId}
                      onClick={() => void handleRevokeAccess(member.userId, displayName)}
                      leadingIcon={<Trash2 className="h-3.5 w-3.5" aria-hidden />}
                      aria-label={`Revoke access for ${displayName}`}
                    >
                      Remove
                    </Button>
                  )}
                </li>
              );
            })
          )}
        </ul>
      </section>
    </div>
  );
}
