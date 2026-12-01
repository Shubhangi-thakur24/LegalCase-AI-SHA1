import { NavLink, useNavigate } from "react-router-dom";
import { BookOpen, FileText, FolderOpen, History, Landmark, LayoutDashboard, Library, LogOut, PenTool, Settings2, ShieldCheck, UserRound, X } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useAvatarSrc } from "@/hooks/useAvatarSrc";
import { useTranslation } from "@/context/LanguageContext";
import type { TranslationKey } from "@/i18n/translations";
import { cn } from "@/utils/cn";
import { initialsOf } from "@/utils/format";
import { Wordmark } from "@/components/Navbar";
import { Button } from "@/components/ui/Button";

interface NavItemDef {
  key: TranslationKey;
  to: string;
  Icon: React.ComponentType<{ className?: string }>;
}

const MATTERS: NavItemDef[] = [
  { key: "nav_home", to: "/dashboard", Icon: LayoutDashboard },
  { key: "nav_cases", to: "/cases", Icon: FolderOpen },
  { key: "nav_documents", to: "/documents", Icon: FileText },
];

const INTELLIGENCE: NavItemDef[] = [
  { key: "nav_legal_research", to: "/research", Icon: Library },
  { key: "nav_legal_library", to: "/library", Icon: BookOpen },
];

const PRACTICE: NavItemDef[] = [
  { key: "nav_drafting_studio", to: "/drafting", Icon: PenTool },
  { key: "nav_courtroom", to: "/courtroom", Icon: Landmark },
  { key: "nav_history", to: "/history", Icon: History },
];

const ACCOUNT: NavItemDef[] = [
  { key: "nav_profile", to: "/profile", Icon: UserRound },
  { key: "nav_settings", to: "/settings", Icon: Settings2 },
];

const ADMIN: NavItemDef[] = [
  { key: "nav_admin", to: "/workspace/admin", Icon: ShieldCheck },
];

const ROLE_LABEL: Record<string, string> = { member: "Member", admin: "Administrator", super_admin: "Super Administrator", reviewer: "Reviewer" };

function NavGroup({ groupKey, items, onNavigate }: { groupKey: TranslationKey; items: NavItemDef[]; onNavigate?: () => void }) {
  const { t } = useTranslation();
  return (
    <div>
      <p className="px-5 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-muted">{t(groupKey)}</p>
      <ul className="space-y-0.5 px-2.5">
        {items.map(({ key: itemKey, to, Icon }) => (
          <li key={to}>
            <NavLink
              to={to}
              onClick={onNavigate}
              className={({ isActive }) =>
                cn(
                  "group relative flex items-center gap-3 rounded-[4px] px-3 py-2 text-[13px] transition-all duration-200",
                  isActive
                    ? "bg-paper font-semibold text-ink shadow-[inset_0_0_0_1px_var(--color-line-soft)]"
                    : "font-medium text-ink/70 hover:bg-paper/55 hover:text-ink"
                )
              }
            >
              {({ isActive }) => (
                <>
                  <span aria-hidden className={cn("absolute bottom-1.5 left-0 top-1.5 w-[2.5px] rounded-r-full bg-brass transition-opacity duration-200", isActive ? "opacity-100" : "opacity-0")} />
                  <Icon className={cn("h-4 w-4 shrink-0 transition-colors duration-200", isActive ? "text-brass" : "text-muted group-hover:text-ink")} aria-hidden />
                  <span>{t(itemKey)}</span>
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
        <NavGroup groupKey="nav_matters" items={MATTERS} onNavigate={onNavigate} />
        <NavGroup groupKey="nav_intelligence" items={INTELLIGENCE} onNavigate={onNavigate} />
        <NavGroup groupKey="nav_practice" items={PRACTICE} onNavigate={onNavigate} />
        {user?.role === "super_admin" && <NavGroup groupKey="nav_admin" items={ADMIN} onNavigate={onNavigate} />}
        <NavGroup groupKey="nav_account" items={ACCOUNT} onNavigate={onNavigate} />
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
