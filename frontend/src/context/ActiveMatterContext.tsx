import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";
import { casesApi } from "@/api/cases";
import type { CaseDetail, CaseSummary } from "@/api/types";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/services/apiClient";
import { activeMatterService } from "@/services/activeMatter";

export interface ActiveMatterContextValue {
  activeCaseId: string | null;
  activeCase: CaseDetail | null;
  cases: CaseSummary[];
  loadingCases: boolean;
  setActiveMatter: (caseId: string | null) => void;
  refreshCases: () => Promise<void>;
}

const ActiveMatterContext = createContext<ActiveMatterContextValue | null>(null);

export function ActiveMatterProvider({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const isAuthenticated = status === "authenticated";

  const activeCaseId = useSyncExternalStore(
    activeMatterService.subscribe,
    activeMatterService.getActiveMatterId,
    () => null
  );

  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [loadingCases, setLoadingCases] = useState(false);
  const [activeCase, setActiveCase] = useState<CaseDetail | null>(null);

  const refreshCases = useCallback(async () => {
    if (!isAuthenticated) {
      setCases([]);
      return;
    }
    setLoadingCases(true);
    try {
      const page = await casesApi.list({ pageSize: 50 });
      setCases(page.items);
    } catch {
      /* ignore transient fetch failure in global shell */
    } finally {
      setLoadingCases(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (!isAuthenticated) {
      setCases([]);
      setActiveCase(null);
      setLoadingCases(false);
      return;
    }

    const controller = new AbortController();
    setLoadingCases(true);
    casesApi
      .list({ pageSize: 50, signal: controller.signal })
      .then((page) => {
        if (!controller.signal.aborted) setCases(page.items);
      })
      .catch(() => {
        /* ignore aborted or transient shell list errors */
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingCases(false);
      });

    return () => controller.abort();
  }, [isAuthenticated]);

  useEffect(() => {
    if (!isAuthenticated || !activeCaseId) {
      setActiveCase(null);
      return;
    }

    const controller = new AbortController();
    casesApi
      .get(activeCaseId, controller.signal)
      .then((detail) => {
        if (!controller.signal.aborted) setActiveCase(detail);
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setActiveCase(null);
        if (
          error instanceof ApiError &&
          (error.status === 404 || error.status === 403 || error.code === "not_found")
        ) {
          activeMatterService.setActiveMatterId(null);
        }
      });

    return () => controller.abort();
  }, [isAuthenticated, activeCaseId]);

  const setActiveMatter = useCallback((caseId: string | null) => {
    const normalized = caseId?.trim() || null;
    if (normalized !== activeMatterService.getActiveMatterId()) {
      setActiveCase(null);
    }
    activeMatterService.setActiveMatterId(normalized);
  }, []);

  const value = useMemo<ActiveMatterContextValue>(
    () => ({
      activeCaseId,
      activeCase,
      cases,
      loadingCases,
      setActiveMatter,
      refreshCases,
    }),
    [activeCaseId, activeCase, cases, loadingCases, setActiveMatter, refreshCases]
  );

  return <ActiveMatterContext.Provider value={value}>{children}</ActiveMatterContext.Provider>;
}

export function useActiveMatter(): ActiveMatterContextValue {
  const context = useContext(ActiveMatterContext);
  if (!context) {
    throw new Error("useActiveMatter must be used inside <ActiveMatterProvider>.");
  }
  return context;
}
