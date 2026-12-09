import { useEffect, useState, type ComponentType, type RefObject } from "react";
import { Link, useLocation } from "react-router-dom";
import { FileText, HelpCircle, LockKeyhole, Plus, Settings2, X } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useActiveMatter } from "@/context/ActiveMatterContext";
import { useTranslation } from "@/context/LanguageContext";
import type { TranslationKey } from "@/i18n/translations";
import { legalEditorApi, type LegalDocumentSummary } from "@/api/legalEditor";
import { dataServiceConnected } from "@/api/client";
import { hasRole } from "@/auth/authorization";
import { BRAND } from "@/content/brand";
import { cn } from "@/utils/cn";
import { Wordmark } from "@/components/Navbar";
import { Button } from "@/components/ui/Button";
import { AuthStatus } from "@/components/auth/AuthStatus";
import { usePrivacyLock } from "@/hooks/usePrivacyLock";
import { isNavItemActive, resolveCaseSubroute, type NavItemId } from "./navigation";
import { SERVICE_REGISTRY } from "./serviceRegistry";

interface NavItemDef {
  id: NavItemId;
  key: TranslationKey;
  to: string;
  Icon: ComponentType<{ className?: string }>;
  badge?: string;
}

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
  const { user } = useAuth();
  const { activeCaseId, activeCase, cases, setActiveMatter } = useActiveMatter();
  const { t } = useTranslation();
  const { enabled: privacyLockEnabled, isLocked, lock: lockWorkspace } = usePrivacyLock();
  const location = useLocation();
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

  const caseChatRoute = resolveCaseSubroute(activeCaseId, cases, "chat");
  const caseAnalysisRoute = resolveCaseSubroute(activeCaseId, cases, "analysis");
  const boundCaseHint = !activeCaseId && cases.length === 0 ? (t("lang_toggle_en") === "Switch to English" ? "वाद चुनें" : "Select case") : undefined;

  const serviceKeys: Record<string, TranslationKey> = {
    home: "nav_home", case_chat: "nav_case_chat", research: "nav_legal_research",
    library: "nav_legal_library", editor: "nav_drafting_studio", courtroom: "nav_courtroom",
    case_analysis: "nav_case_analysis", cases: "nav_cases", documents: "nav_documents",
    history: "nav_history", admin: "nav_admin",
  };
  const serviceItem = (serviceId: string, to?: string, badge?: string): NavItemDef => {
    const service = SERVICE_REGISTRY.find((item) => item.id === serviceId);
    if (!service) throw new Error(`Missing service registration: ${serviceId}`);
    return { id: serviceId as NavItemId, key: serviceKeys[serviceId]!, to: to ?? service.to, Icon: service.Icon, badge };
  };
  const primaryNav = [
    serviceItem("home"), serviceItem("case_chat", caseChatRoute, boundCaseHint),
    serviceItem("research"), serviceItem("library"), serviceItem("editor"),
    serviceItem("courtroom"), serviceItem("case_analysis", caseAnalysisRoute, boundCaseHint),
  ];
  const matterNav = [serviceItem("cases"), serviceItem("documents"), serviceItem("history")];

  const isSuperAdmin = hasRole(user, ["super_admin"]);
  const recentCases = cases.slice(0, 3);

  return (
    <aside className="flex h-full flex-col border-r border-line bg-ivory text-ink">
      {/* Top section */}
      <div className="flex h-[64px] shrink-0 items-center justify-between border-b border-line bg-paper/75 px-4 sm:px-5">
        <div className="min-w-0" onClick={onNavigate}>
          <Wordmark to="/dashboard" />
          <p className="mt-0.5 truncate pl-[36px] text-[9.5px] font-semibold uppercase tracking-[0.12em] text-muted sm:pl-[42px] sm:text-[10px] sm:tracking-[0.16em]">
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

          {cases.length > 0 && (
            <div className="mx-1 mb-2.5 sm:hidden">
              <label htmlFor="drawer-active-matter" className="sr-only">
                {t("active_matter")}
              </label>
              <select
                id="drawer-active-matter"
                aria-label={t("active_matter")}
                value={activeCaseId ?? ""}
                onChange={(e) => setActiveMatter(e.target.value || null)}
                className="h-9 w-full rounded-[4px] border border-line bg-paper px-2.5 text-[12.5px] font-medium text-ink outline-none focus:border-brass"
              >
                <option value="">{activeCaseId ? t("clear_active_matter") : t("no_active_matter")}</option>
                {cases.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title}
                  </option>
                ))}
              </select>
            </div>
          )}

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
              item={serviceItem("admin")}
              active={isNavItemActive(location.pathname, "admin")}
              onNavigate={onNavigate}
            />
          </div>
        )}
      </nav>

      {/* Bottom section */}
      <div className="shrink-0 border-t border-line bg-paper/75 p-3">
        {privacyLockEnabled && !isLocked && (
          <button
            type="button"
            onClick={() => {
              onClose?.();
              lockWorkspace();
            }}
            className="mb-2 flex w-full items-center justify-center gap-2 rounded-[4px] border border-line-soft bg-paper px-2.5 py-2 text-[12px] font-medium text-ink/85 transition-colors hover:border-brass/50 hover:text-ink sm:hidden"
          >
            <LockKeyhole className="h-3.5 w-3.5 shrink-0 text-brass" aria-hidden />
            <span>{t("lang_toggle_en") === "Switch to English" ? "कार्यक्षेत्र लॉक करें" : "Lock workspace"}</span>
          </button>
        )}
        <div className="mb-2 grid grid-cols-2 gap-1.5">
          <Link
            to="/settings"
            onClick={onNavigate}
            aria-current={isNavItemActive(location.pathname, "settings") ? "page" : undefined}
            className={cn(
              "flex items-center gap-1.5 rounded-[4px] border px-2 py-2 text-[12px] font-medium transition-colors sm:px-2.5 sm:text-[12.5px]",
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
            className="flex items-center gap-1.5 rounded-[4px] border border-line-soft bg-paper px-2 py-2 text-[12px] font-medium text-ink/80 transition-colors hover:border-brass/50 hover:text-ink sm:px-2.5 sm:text-[12.5px]"
          >
            <HelpCircle className="h-3.5 w-3.5 shrink-0 text-brass" aria-hidden />
            <span className="truncate">{t("nav_help_support")}</span>
          </Link>
        </div>

        {user && (
          <div className="rounded-[4px] border border-line bg-paper p-2.5"><AuthStatus onNavigate={onNavigate} /></div>
        )}
      </div>
    </aside>
  );
}
