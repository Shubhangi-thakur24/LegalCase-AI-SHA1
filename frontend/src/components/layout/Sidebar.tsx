import { NavLink, useNavigate } from "react-router-dom";
import { BookOpen, FileText, FolderOpen, History, Landmark, LayoutDashboard, Library, LogOut, PenTool, Settings2, ShieldCheck, UserRound, X } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useAvatarSrc } from "@/hooks/useAvatarSrc";
import { cn } from "@/utils/cn";
import { initialsOf } from "@/utils/format";
import { Wordmark } from "@/components/Navbar";
import { Button } from "@/components/ui/Button";

const MATTERS = [
  { label: "Home", to: "/dashboard", Icon: LayoutDashboard },
  { label: "Cases", to: "/cases", Icon: FolderOpen },
  { label: "Documents", to: "/documents", Icon: FileText },
];

const INTELLIGENCE = [
  { label: "Legal Research", to: "/research", Icon: Library },
  { label: "Legal Library", to: "/library", Icon: BookOpen },
];

const PRACTICE = [
  { label: "Drafting Studio", to: "/drafting", Icon: PenTool },
  { label: "Courtroom", to: "/courtroom", Icon: Landmark },
  { label: "History", to: "/history", Icon: History },
];

const ACCOUNT = [
  { label: "Profile", to: "/profile", Icon: UserRound },
  { label: "Settings", to: "/settings", Icon: Settings2 },
];

const ADMIN: typeof MATTERS = [
  { label: "Administration", to: "/workspace/admin", Icon: ShieldCheck },
];

const ROLE_LABEL: Record<string, string> = { member: "Member", admin: "Administrator", reviewer: "Reviewer" };

function NavGroup({ label, items, onNavigate }: { label: string; items: typeof MATTERS; onNavigate?: () => void }) {
  return (
    <div>
      <p className="px-5 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-muted">{label}</p>
      <ul>
        {items.map(({ label: itemLabel, to, Icon }) => (
          <li key={to}>
            <NavLink
              to={to}
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  "group relative flex items-center gap-3 px-5 py-2 text-[13px] font-medium transition-colors duration-300",
                  isActive ? "text-ink" : "text-ink/65 hover:text-ink"
                )
              }
            >
              {({ isActive }) => (
                <>
                  <span aria-hidden className={cn("absolute bottom-1.5 left-0 top-1.5 w-[2px] bg-brass transition-opacity duration-300", isActive ? "opacity-100" : "opacity-0")} />
                  <Icon className={cn("h-4 w-4 shrink-0 transition-colors duration-300", isActive ? "text-brass" : "text-muted group-hover:text-ink")} aria-hidden />
                  <span>{itemLabel}</span>
                </>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function Sidebar({ onNavigate, onClose }: { onNavigate?: () => void; onClose?: () => void }) {
  const { user, signOut } = useAuth();
  const avatarSrc = useAvatarSrc(user?.avatarUrl);
  const navigate = useNavigate();

  const handleSignOut = async () => {
    onNavigate?.();
    await signOut();
    navigate("/login", { replace: true });
  };

  return (
    <aside className="flex h-full flex-col border-r border-line bg-ivory">
      <div className="flex h-[60px] items-center justify-between border-b border-line px-5">
        <Wordmark to="/dashboard" />
        {onClose && (
          <Button variant="ghost" size="sm" iconOnly aria-label="Close navigation" onClick={onClose}>
            <X className="h-4 w-4" aria-hidden />
          </Button>
        )}
      </div>

      <nav aria-label="Application" className="flex-1 space-y-6 overflow-y-auto py-5">
        <NavGroup label="Matters" items={MATTERS} onNavigate={onNavigate} />
        <NavGroup label="Research & Laws" items={INTELLIGENCE} onNavigate={onNavigate} />
        <NavGroup label="Practice" items={PRACTICE} onNavigate={onNavigate} />
        {user?.role === "admin" && <NavGroup label="Administration" items={ADMIN} onNavigate={onNavigate} />}
        <NavGroup label="Account" items={ACCOUNT} onNavigate={onNavigate} />
      </nav>

      {user && (
        <div className="border-t border-line p-4">
          <div className="flex items-center gap-3">
            {avatarSrc ? (
              <img src={avatarSrc} alt="" width={32} height={32} className="rounded-full border border-line object-cover" loading="lazy" decoding="async" />
            ) : (
              <span aria-hidden className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-line bg-navy font-serif text-[13px] font-semibold text-ivory">
                {initialsOf(user.fullName)}
              </span>
            )}
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-semibold text-ink">{user.fullName}</p>
              <p className="truncate text-[11.5px] text-muted">{ROLE_LABEL[user.role] ?? user.role}</p>
            </div>
            <Button variant="ghost" size="sm" iconOnly aria-label="Sign out" onClick={() => void handleSignOut()}>
              <LogOut className="h-4 w-4" aria-hidden />
            </Button>
          </div>
        </div>
      )}
    </aside>
  );
}

