import { useCallback, useSyncExternalStore } from "react";

let locked = false;
try { locked = typeof window !== "undefined" && window.sessionStorage.getItem("legalcase_workspace_lock") === "locked"; } catch { /* Storage may be disabled by the browser. */ }
const listeners = new Set<() => void>();
const subscribe = (listener: () => void) => { listeners.add(listener); return () => listeners.delete(listener); };
const publish = (next: boolean) => {
  locked = next;
  try { if (typeof window !== "undefined") window.sessionStorage.setItem("legalcase_workspace_lock", next ? "locked" : "unlocked"); } catch { /* The in-memory lock still applies for this page. */ }
  listeners.forEach((listener) => listener());
};
const getLocked = () => locked;

export function usePrivacyLock() {
  const isLocked = useSyncExternalStore(subscribe, getLocked, () => false);
  const lock = useCallback(() => publish(true), []);
  const unlock = useCallback(() => publish(false), []);

  return { enabled: true, isLocked, lock, unlock };
}

export default usePrivacyLock;
