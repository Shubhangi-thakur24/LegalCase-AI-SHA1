const rawEnv = (
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  ""
).trim();
const rawBase = (rawEnv || "/api/v1").replace(/\/+$/, "");

export const API_V1_BASE = rawBase.endsWith("/api/v1")
  ? rawBase
  : rawBase === "/api"
    ? "/api/v1"
    : `${rawBase}/api/v1`;

export const API_ORIGIN = API_V1_BASE.replace(/\/api\/v1$/, "");

export function apiUrl(path: string): string {
  const clean = path.startsWith("/") ? path : `/${path}`;
  return clean.startsWith("/api/v1")
    ? `${API_V1_BASE}${clean.slice("/api/v1".length)}`
    : `${API_V1_BASE}${clean}`;
}
