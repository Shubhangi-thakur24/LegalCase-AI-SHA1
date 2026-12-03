export type NavItemId =
  | "home"
  | "cases"
  | "case_chat"
  | "case_analysis"
  | "documents"
  | "research"
  | "library"
  | "editor"
  | "courtroom"
  | "history"
  | "admin"
  | "profile"
  | "settings";

/** Resolve a case-scoped shortcut (chat or analysis) to the active or most recent case. */
export function resolveCaseSubroute(
  activeCaseId: string | null | undefined,
  cases: ReadonlyArray<{ id: string }>,
  subroute: "chat" | "analysis"
): string {
  const targetId = activeCaseId || cases[0]?.id;
  return targetId ? `/cases/${encodeURIComponent(targetId)}/${subroute}` : "/cases";
}

/** Determine whether a navigation item matches the current pathname. */
export function isNavItemActive(pathname: string, id: NavItemId): boolean {
  switch (id) {
    case "home":
      return pathname === "/dashboard" || pathname === "/workspace";
    case "case_chat":
      return /^\/cases\/[^/]+\/chat(?:\/|$)/.test(pathname);
    case "case_analysis":
      return /^\/cases\/[^/]+\/analysis(?:\/|$)/.test(pathname);
    case "editor":
      return pathname.startsWith("/drafting") || /^\/cases\/[^/]+\/editor(?:\/|$)/.test(pathname);
    case "courtroom":
      return pathname.startsWith("/courtroom") || /^\/cases\/[^/]+\/courtroom(?:\/|$)/.test(pathname);
    case "cases":
      return (
        pathname === "/cases"
        || pathname === "/cases/new"
        || (pathname.startsWith("/cases/")
          && !/^\/cases\/[^/]+\/(chat|analysis|editor|courtroom)(?:\/|$)/.test(pathname))
      );
    case "documents":
      return pathname.startsWith("/documents");
    case "research":
      return pathname.startsWith("/research");
    case "library":
      return (
        pathname.startsWith("/library")
        || pathname.startsWith("/legal-content")
        || pathname.startsWith("/laws")
        || pathname.startsWith("/supreme-court-judgements")
      );
    case "history":
      return pathname.startsWith("/history");
    case "admin":
      return pathname.startsWith("/workspace/admin") || pathname === "/admin";
    case "profile":
      return pathname.startsWith("/profile");
    case "settings":
      return pathname.startsWith("/settings");
  }
}
