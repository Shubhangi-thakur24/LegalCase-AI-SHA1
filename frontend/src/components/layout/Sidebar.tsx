import { useEffect, useState, type ComponentType, type RefObject } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  BookOpen,
  FileText,
  FolderOpen,
  HelpCircle,
  History,
  Home,
  Landmark,
  Library,
  LogOut,
  MessageSquareText,
  PenTool,
  Plus,
  Settings2,
  ShieldCheck,
  UserRound,
  X,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useAvatarSrc } from "@/hooks/useAvatarSrc";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { useTranslation } from "@/context/LanguageContext";
import type { TranslationKey } from "@/i18n/translations";
import { legalEditorApi, type LegalDocumentSummary } from "@/api/legalEditor";
import { dataServiceConnected } from "@/api/client";
import { hasRole } from "@/auth/authorization";
import { BRAND } from "@/content/brand";
import { cn } from "@/utils/cn";
import { initialsOf } from "@/utils/format";
import { Wordmark } from "@/components/Navbar";
import { Button } from "@/components/ui/Button";
import { isNavItemActive, resolveCaseSubroute, type NavItemId } from "./navigation";

interface NavItemDef {
  id: NavItemId;
  key: TranslationKey;
  to: string;
  Icon: ComponentType<{ className?: string }>;
  badge?: string;
}

const ROLE_LABEL: Record<string, string> = {
  member: "Member",
  admin: "Administrator",
  super_admin: "Super Administrator",
  reviewer: "Reviewer",
  advocate: "Advocate",
  researcher: "Legal Researcher",
  counsel: "Legal Counsel",
  individual: "Individual",
};

function DrawerNavLink({
  item,
  active,
  onNavigate,
}: {
  item: NavItemDef;
  active: boolean;
  onNavigate?: () => void;
}) {
  const { t } = useTranslation();
  const { Icon } = item;

  return (
    <Link
      to={item.to}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "group relative flex items-center gap-3 rounded-[4px] px-3 py-2.5 text-[13.5px] transition-colors duration-150",
        active
          ? "bg-paper font-semibold text-ink shadow-[inset_0_0_0_1px_var(--color-line-soft)]"
          : "font-medium text-ink/75 hover:bg-paper/70 hover:text-ink"
      )}
    >
      <span
        aria-hidden
        className={cn(
          "absolute bottom-1.5 left-0 top-1.5 w-[3px] rounded-r-full bg-brass transition-opacity duration-150",
          active ? "opacity-100" : "opacity-0"
        )}
      />
      <Icon
        className={cn(
          "h-4 w-4 shrink-0 transition-colors duration-150",
          active ? "text-brass" : "text-muted group-hover:text-ink"
        )}
        aria-hidden
      />
      <span className="min-w-0 flex-1 truncate">{t(item.key)}</span>
      {item.badge && (
        <span className="shrink-0 rounded-[2px] border border-line bg-ivory px-1.5 py-0.5 text-[10px] font-medium text-muted">
          {item.badge}
        </span>
      )}
    </Link>
  );
}

export function Sidebar({
  onNavigate,
  onClose,
  closeButtonRef,
}: {
  onNavigate?: () => void;
  onClose?: () => void;
  closeButtonRef?: RefObject<HTMLButtonElement | null>;
}) {
  const { user, signOut } = useAuth();
  const avatarSrc = useAvatarSrc(user?.avatarUrl);
  const { activeCaseId, activeCase, cases } = useActiveMatter();
  const { t } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();
  const [recentDrafts, setRecentDrafts] = useState<LegalDocumentSummary[]>([]);

  useEffect(() => {
    if (!dataServiceConnected || !user) return;
    const controller = new AbortController();
    legalEditorApi
      .listRecentDocuments({ pageSize: 3, signal: controller.signal })
      .then((res) => {
        if (!controller.signal.aborted) setRecentDrafts(res.items.slice(0, 3));
      })
      .catch(() => {
        /* Keep drawer resilient if editor service is unavailable */
      });
    return () => controller.abort();
  }, [user]);

  const handleSignOut = async () => {
    onNavigate?.();
    await signOut();
    navigate("/login", { replace: true });
  };

  const caseChatRoute = resolveCaseSubroute(activeCaseId, cases, "chat");
  const caseAnalysisRoute = resolveCaseSubroute(activeCaseId, cases, "analysis");
  const boundCaseHint = !activeCaseId && cases.length === 0 ? "Select case" : undefined;

  const primaryNav: NavItemDef[] = [
    { id: "home", key: "nav_home", to: "/dashboard", Icon: Home },
    { id: "case_chat", key: "nav_case_chat", to: caseChatRoute, Icon: MessageSquareText, badge: boundCaseHint },
    { id: "research", key: "nav_legal_research", to: "/research", Icon: Library },
    { id: "library", key: "nav_legal_library", to: "/library", Icon: BookOpen },
    { id: "editor", key: "nav_drafting_studio", to: "/drafting", Icon: PenTool },
    { id: "courtroom", key: "nav_courtroom", to: "/courtroom", Icon: Landmark },
    { id: "case_analysis", key: "nav_case_analysis", to: caseAnalysisRoute, Icon: BarChart3, badge: boundCaseHint },
  ];

  const matterNav: NavItemDef[] = [
    { id: "cases", key: "nav_cases", to: "/cases", Icon: FolderOpen },
    { id: "documents", key: "nav_documents", to: "/documents", Icon: FileText },
    { id: "history", key: "nav_history", to: "/history", Icon: History },
  ];

  const isSuperAdmin = hasRole(user, ["super_admin"]);
  const recentCases = cases.slice(0, 3);

  return (
    <aside className="flex h-full flex-col border-r border-line bg-ivory text-ink">
      {/* Top section */}
      <div className="flex h-[64px] shrink-0 items-center justify-between border-b border-line bg-paper/75 px-4 sm:px-5">
        <div className="min-w-0" onClick={onNavigate}>
          <Wordmark to="/dashboard" />
          <p className="mt-0.5 truncate pl-[42px] text-[10px] font-semibold uppercase tracking-[0.16em] text-muted">
            {BRAND.name} Workspace
          </p>
        </div>
        {onClose && (
          <Button
            ref={closeButtonRef}
            variant="ghost"
            size="sm"
            iconOnly
            aria-label={t("close_navigation")}
            onClick={onClose}
            className="border border-line/80 bg-paper text-ink hover:border-brass"
          >
            <X className="h-4 w-4" aria-hidden />
          </Button>
        )}
      </div>

      {/* Scrollable navigation + workspace */}
      <nav aria-label="Application navigation" className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
        <div>
          <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-muted">
            {t("nav_intelligence")}
          </p>
          <ul className="space-y-0.5">
            {primaryNav.map((item) => (
              <li key={item.id}>
                <DrawerNavLink
                  item={item}
                  active={isNavItemActive(location.pathname, item.id)}
                  onNavigate={onNavigate}
                />
              </li>
            ))}
          </ul>
        </div>

        <div>
          <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-muted">
            {t("nav_matters")}
          </p>
          <ul className="space-y-0.5">
            {matterNav.map((item) => (
              <li key={item.id}>
                <DrawerNavLink
                  item={item}
                  active={isNavItemActive(location.pathname, item.id)}
                  onNavigate={onNavigate}
                />
              </li>
            ))}
          </ul>
        </div>

        {/* Workspace section */}
        <div className="border-t border-line-soft pt-5">
          <div className="flex items-center justify-between px-3 pb-2.5">
            <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-muted">
              {t("nav_workspace")}
            </p>
            <Link
              to="/cases/new"
              onClick={onNavigate}
              className="inline-flex items-center gap-1 rounded-[3px] border border-brass/40 bg-paper px-2 py-0.5 text-[11px] font-semibold text-walnut transition-colors hover:border-brass hover:bg-parchment/40 hover:text-ink"
            >
              <Plus className="h-3 w-3" aria-hidden />
              {t("new_case")}
            </Link>
          </div>

          {activeCase && (
            <Link
              to={`/cases/${activeCase.id}`}
              onClick={onNavigate}
              className="mx-1 mb-2.5 block rounded-[4px] border border-brass/35 bg-paper px-3 py-2 transition-colors hover:border-brass"
            >
              <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-brass">
                {t("active_matter")}
              </p>
              <p className="mt-0.5 truncate text-[13px] font-semibold text-ink">{activeCase.title}</p>
            </Link>
          )}

          {recentCases.length > 0 && (
            <div className="mt-1">
              <p className="px-3 pb-1 text-[10px] font-medium uppercase tracking-[0.14em] text-muted">
                {t("nav_recent_cases")}
              </p>
              <ul className="space-y-0.5">
                {recentCases.map((c) => {
                  const isCurrent = location.pathname.startsWith(`/cases/${c.id}`);
                  return (
                    <li key={c.id}>
                      <Link
                        to={`/cases/${c.id}`}
                        onClick={onNavigate}
                        className={cn(
                          "flex items-center gap-2.5 rounded-[4px] px-3 py-1.5 text-[12.5px] transition-colors",
                          isCurrent
                            ? "bg-paper font-semibold text-ink"
                            : "text-ink/75 hover:bg-paper/65 hover:text-ink"
                        )}
                      >
                        <span
                          aria-hidden
                          className={cn(
                            "h-1.5 w-1.5 shrink-0 rounded-full",
                            activeCaseId === c.id ? "bg-brass" : "bg-line"
                          )}
                        />
                        <span className="min-w-0 flex-1 truncate">{c.title}</span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}

          {recentDrafts.length > 0 && (
            <div className="mt-3">
              <p className="px-3 pb-1 text-[10px] font-medium uppercase tracking-[0.14em] text-muted">
                {t("nav_saved_drafts")}
              </p>
              <ul className="space-y-0.5">
                {recentDrafts.map((doc) => (
                  <li key={doc.id}>
                    <Link
                      to={`/drafting/doc/${encodeURIComponent(doc.id)}`}
                      onClick={onNavigate}
                      className="flex items-center gap-2.5 rounded-[4px] px-3 py-1.5 text-[12.5px] text-ink/75 transition-colors hover:bg-paper/65 hover:text-ink"
                    >
                      <FileText className="h-3.5 w-3.5 shrink-0 text-muted" aria-hidden />
                      <span className="min-w-0 flex-1 truncate">{doc.title}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {isSuperAdmin && (
          <div className="border-t border-line-soft pt-4">
            <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-muted">
              {t("nav_admin")}
            </p>
            <DrawerNavLink
              item={{ id: "admin", key: "nav_admin", to: "/workspace/admin", Icon: ShieldCheck }}
              active={isNavItemActive(location.pathname, "admin")}
              onNavigate={onNavigate}
            />
          </div>
        )}
      </nav>

      {/* Bottom section */}
      <div className="shrink-0 border-t border-line bg-paper/75 p-3">
        <div className="mb-2 grid grid-cols-2 gap-1.5">
          <Link
            to="/settings"
            onClick={onNavigate}
            aria-current={isNavItemActive(location.pathname, "settings") ? "page" : undefined}
            className={cn(
              "flex items-center gap-2 rounded-[4px] border px-2.5 py-2 text-[12.5px] font-medium transition-colors",
              isNavItemActive(location.pathname, "settings")
                ? "border-brass/45 bg-ivory font-semibold text-ink"
                : "border-line-soft bg-paper text-ink/80 hover:border-brass/50 hover:text-ink"
            )}
          >
            <Settings2 className="h-3.5 w-3.5 shrink-0 text-brass" aria-hidden />
            <span className="truncate">{t("nav_settings")}</span>
          </Link>
          <Link
            to="/#faq"
            onClick={onNavigate}
            className="flex items-center gap-2 rounded-[4px] border border-line-soft bg-paper px-2.5 py-2 text-[12.5px] font-medium text-ink/80 transition-colors hover:border-brass/50 hover:text-ink"
          >
            <HelpCircle className="h-3.5 w-3.5 shrink-0 text-brass" aria-hidden />
            <span className="truncate">{t("nav_help_support")}</span>
          </Link>
        </div>

        {user && (
          <div className="flex items-center gap-2.5 rounded-[4px] border border-line bg-paper p-2.5">
            <Link
              to="/profile"
              onClick={onNavigate}
              className="flex min-w-0 flex-1 items-center gap-2.5 rounded-[3px] transition-opacity hover:opacity-85"
            >
              {avatarSrc ? (
                <img
                  src={avatarSrc}
                  alt=""
                  width={34}
                  height={34}
                  className="h-[34px] w-[34px] shrink-0 rounded-full border border-line object-cover"
                  loading="lazy"
                  decoding="async"
                />
              ) : (
                <span
                  aria-hidden
                  className="grid h-[34px] w-[34px] shrink-0 place-items-center rounded-full border border-line bg-navy font-serif text-[13px] font-semibold text-ivory"
                >
                  {initialsOf(user.fullName)}
                </span>
              )}
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px] font-semibold text-ink">{user.fullName}</p>
                <p className="truncate text-[11px] text-muted">
                  {ROLE_LABEL[user.role] ?? user.role}
                </p>
              </div>
            </Link>
            <Link
              to="/profile"
              onClick={onNavigate}
              aria-label={t("nav_profile")}
              title={t("nav_profile")}
              className="grid h-8 w-8 shrink-0 place-items-center rounded-[3px] text-muted transition-colors hover:bg-ivory hover:text-ink"
            >
              <UserRound className="h-4 w-4" aria-hidden />
            </Link>
            <Button
              variant="ghost"
              size="sm"
              iconOnly
              aria-label="Sign out"
              title="Sign out"
              onClick={() => void handleSignOut()}
              className="text-muted hover:text-danger"
            >
              <LogOut className="h-4 w-4" aria-hidden />
            </Button>
          </div>
        )}
      </div>
    </aside>
  );
}
