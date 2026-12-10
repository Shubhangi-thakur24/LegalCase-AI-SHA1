import type { AuthStatus, AuthUser } from "@/types/auth";

const INTRO_SEEN_KEY = "legalcase.landing-intro.seen.v1";
type IntroStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;

function browserStorage(): IntroStorage | null {
  try { return typeof window === "undefined" ? null : window.localStorage; }
  catch { return null; }
}

export function hasSeenLandingIntro(storage = browserStorage()): boolean {
  try { return storage?.getItem(INTRO_SEEN_KEY) === "1"; }
  catch { return false; }
}

export function markLandingIntroSeen(storage = browserStorage()): void {
  try { storage?.setItem(INTRO_SEEN_KEY, "1"); }
  catch { /* Storage can be disabled; the in-memory intro guard still applies. */ }
}

export function clearLandingIntroSeen(storage = browserStorage()): void {
  try { storage?.removeItem(INTRO_SEEN_KEY); }
  catch { /* The caller can still replay the intro for this visit. */ }
}

export function resolveHomeEntry(status: AuthStatus, user: AuthUser | null) {
  if (status === "restoring" || (status === "authenticated" && !user)) return "loading" as const;
  if (status === "expired") return "expired" as const;
  return status === "authenticated" ? "authenticated" as const : "landing" as const;
}

export function protectedLoginState(pathname: string, search = "") {
  return { from: pathname + search, reason: "authentication-required" as const };
}

export function accountExit(switchAccount: boolean, pathname = "/dashboard", search = "") {
  return switchAccount ? { path: "/login", state: { from: pathname + search } } : { path: "/", state: undefined };
}

export function isTransientSessionFailure(error: unknown): boolean {
  if (!error || typeof error !== "object") return false;
  const failure = error as { code?: string; name?: string; status?: number };
  return failure.code === "network_error" || failure.name === "TimeoutError" || (failure.status ?? 0) >= 500;
}
