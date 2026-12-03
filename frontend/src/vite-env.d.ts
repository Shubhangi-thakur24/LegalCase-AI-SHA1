/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the LegalCase FastAPI service. Leave empty to use local secure mode. */
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_API_URL?: string;
  /** Optional override for the authentication provider: "http" or "local". */
  readonly VITE_AUTH_PROVIDER?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
