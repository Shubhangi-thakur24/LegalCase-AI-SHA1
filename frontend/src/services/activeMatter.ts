const STORAGE_KEY = "legalcase.active_matter_id";
const listeners = new Set<() => void>();

function normalizeId(id: string | null | undefined): string | null {
  const trimmed = id?.trim();
  return trimmed ? trimmed : null;
}

function readStored(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return normalizeId(window.localStorage.getItem(STORAGE_KEY));
  } catch {
    return null;
  }
}

let currentActiveMatterId: string | null = readStored();

export const activeMatterService = {
  getActiveMatterId(): string | null {
    return currentActiveMatterId;
  },

  setActiveMatterId(id: string | null): void {
    const next = normalizeId(id);
    if (next === currentActiveMatterId) return;
    currentActiveMatterId = next;

    if (typeof window !== "undefined") {
      try {
        if (next) {
          window.localStorage.setItem(STORAGE_KEY, next);
        } else {
          window.localStorage.removeItem(STORAGE_KEY);
        }
      } catch {
        /* ignore storage write failures */
      }
    }

    listeners.forEach((listener) => listener());
  },

  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
};
