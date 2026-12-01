/** Access tokens stay in memory; the refresh token is an httpOnly backend cookie. */
type Listener = (token: string | null) => void;
const ACCESS_TOKEN_KEY = "legalcase_access_token";
try {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  sessionStorage.removeItem(ACCESS_TOKEN_KEY);
} catch {
  // Storage may be disabled.
}

let accessToken: string | null = null;
const listeners = new Set<Listener>();

export const tokenStorage = {
  get(): string | null { return accessToken; },
  set(token: string | null) {
    accessToken = token;
    listeners.forEach((listener) => listener(token));
  },
  clear() { this.set(null); },
  subscribe(listener: Listener) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
};
