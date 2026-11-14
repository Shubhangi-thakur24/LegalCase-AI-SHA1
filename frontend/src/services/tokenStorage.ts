/**
 * Access-token storage.
 *
 * The short-lived access token is held in memory only (never localStorage), so a
 * stolen script payload cannot read a long-lived credential. The refresh token is
 * expected to be issued by the FastAPI backend as an httpOnly, Secure, SameSite
 * cookie and is therefore never touched here.
 */

type Listener = (token: string | null) => void;

let accessToken: string | null = null;
const listeners = new Set<Listener>();

export const tokenStorage = {
  get(): string | null {
    return accessToken;
  },
  set(token: string | null) {
    accessToken = token;
    listeners.forEach((listener) => listener(token));
  },
  clear() {
    this.set(null);
  },
  subscribe(listener: Listener) {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
};
