import { useState, useCallback } from "react";

export function usePrivacyLock() {
  const [isLocked, setIsLocked] = useState(false);
  const lock = useCallback(() => setIsLocked(true), []);
  const unlock = useCallback(() => setIsLocked(false), []);

  return { enabled: true, isLocked, lock, unlock };
}

export default usePrivacyLock;
