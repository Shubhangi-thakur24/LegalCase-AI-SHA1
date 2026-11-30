import { useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { StateScreen } from "./StateScreen";

const ROLE_LABEL: Record<string, string> = {
  member: "Member",
  admin: "Administrator",
  super_admin: "Super Administrator",
  reviewer: "Reviewer",
};

export function Unauthorized() {
  const location = useLocation();
  const state = location.state as { required?: string[]; permissions?: string[] } | null;
  const required = state?.required;
  const permissions = state?.permissions;
  const { user } = useAuth();

  return (
    <StateScreen
      eyebrow="Access restricted"
      tone="error"
      title="You do not have access to this area."
      description={
        permissions?.length
          ? "Your account does not have the permission required for this area. If you believe this is incorrect, ask your organisation's administrator to review your access."
          : required?.length
          ? `This part of the workspace is limited to ${required.map((r) => ROLE_LABEL[r] ?? r).join(" and ")} accounts. If you believe you should have access, ask your organisation's administrator to update your role.`
          : "This part of the workspace is not available to your account. If you believe you should have access, ask your organisation's administrator to review your role."
      }
      icon={<ShieldAlert className="h-6 w-6" aria-hidden />}
      primary={{ label: "Return to workspace", to: "/dashboard" }}
      secondary={{ label: "Back to home", to: "/" }}
    >
      <div className="border-t border-line pt-6">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">Signed in as</p>
        <p className="mt-2 font-serif text-[1.15rem] text-ink">{user?.fullName ?? "Unknown account"}</p>
        <p className="text-[13.5px] text-muted">
          {user?.email}
          {user?.role && ` · ${ROLE_LABEL[user.role] ?? user.role}`}
        </p>
        <p className="mt-5 text-[13px] leading-relaxed text-muted">Contact your organisation&apos;s administrator if this access should be reviewed.</p>
      </div>
    </StateScreen>
  );
}
