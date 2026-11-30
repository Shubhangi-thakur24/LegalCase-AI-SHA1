/**
 * Privacy Protection Password Service.
 *
 * Provides an optional local privacy lock to protect sensitive legal workspace
 * data, case files, client notes, and chats.
 *
 * If disabled by the user (default), it is completely inactive.
 * If enabled, the workspace locks until the protection password is provided.
 */

const STORAGE_KEY = "legalcase_privacy_protection";
const SESSION_LOCK_KEY = "legalcase_workspace_is_locked";

interface ProtectionRecord {
  enabled: boolean;
  salt: string;
  hash: string;
  updatedAt: string;
}

type Listener = () => void;
const listeners = new Set<Listener>();

function notify() {
  listeners.forEach((fn) => {
    try {
      fn();
    } catch {
      /* ignore */
    }
  });
}

function getStoredRecord(): ProtectionRecord | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as ProtectionRecord;
    return parsed?.enabled && parsed?.salt && parsed?.hash ? parsed : null;
  } catch {
    return null;
  }
}

async function sha256Hex(text: string): Promise<string> {
  const data = new TextEncoder().encode(text);
  const buffer = await crypto.subtle.digest("SHA-256", data);
  const bytes = new Uint8Array(buffer);
  return Array.from(bytes)
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function generateRandomSalt(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return Array.from(bytes)
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export const privacyLockService = {
  isEnabled(): boolean {
    const record = getStoredRecord();
    return Boolean(record?.enabled);
  },

  isLocked(): boolean {
    if (!this.isEnabled()) return false;
    if (typeof window === "undefined") return false;
    const sessionVal = window.sessionStorage.getItem(SESSION_LOCK_KEY);
    // When enabled, default to locked if not explicitly unlocked in current session
    return sessionVal !== "unlocked";
  },

  lock(): void {
    if (!this.isEnabled()) return;
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem(SESSION_LOCK_KEY, "locked");
    }
    notify();
  },

  async unlock(password: string): Promise<boolean> {
    const isValid = await this.verify(password);
    if (isValid && typeof window !== "undefined") {
      window.sessionStorage.setItem(SESSION_LOCK_KEY, "unlocked");
      notify();
    }
    return isValid;
  },

  async verify(password: string): Promise<boolean> {
    const record = getStoredRecord();
    if (!record?.enabled) return true;
    const computed = await sha256Hex(`${record.salt}:${password}`);
    return computed === record.hash;
  },

  async enable(password: string): Promise<boolean> {
    if (!password || password.trim().length < 4) {
      throw new Error("Protection password must be at least 4 characters.");
    }
    const salt = generateRandomSalt();
    const hash = await sha256Hex(`${salt}:${password.trim()}`);
    const record: ProtectionRecord = {
      enabled: true,
      salt,
      hash,
      updatedAt: new Date().toISOString(),
    };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(record));
    window.sessionStorage.setItem(SESSION_LOCK_KEY, "unlocked");
    notify();
    return true;
  },

  async changePassword(oldPass: string, newPass: string): Promise<boolean> {
    const valid = await this.verify(oldPass);
    if (!valid) {
      throw new Error("Current protection password is incorrect.");
    }
    return this.enable(newPass);
  },

  async disable(password: string): Promise<boolean> {
    const valid = await this.verify(password);
    if (!valid) {
      throw new Error("Incorrect protection password.");
    }
    window.localStorage.removeItem(STORAGE_KEY);
    window.sessionStorage.removeItem(SESSION_LOCK_KEY);
    notify();
    return true;
  },

  subscribe(listener: Listener): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
};
