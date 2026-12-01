# LLD-07: Frontend-Backend API Contract & Client Architecture

**Maps to Audit Findings:** `M9-01..M9-17`, `M1-07`, `M3-01`, `M10-09`

---

## 1. Single-Source OpenAPI & API Contract Alignment

Eliminate manual snake_case/camelCase drift and 404 mismatches by generating TypeScript request/response types from FastAPI's OpenAPI schema (`openapi-typescript`) in CI and enforcing exact endpoint parity:

| Frontend Client | Current Defect | Production Contract Fix |
|---|---|---|
| `searchApi.search()` (`src/api/search.ts`) | Calls `request()` without `raw: true`, breaking `LegalResearchWorkspacePage` snake_case reads | Pass `raw: true` (or migrate page + types cleanly via generated OpenAPI types) + fix missing `SearchResultSource` import in `backend/api/cases.py:35` |
| `researchApi.search()` (`src/api/research.ts`) | `mapResults()` reads `source_document_id`/`source_url` on camelized objects; ignores `court` state | Align casing (either `raw: true` or camelCase `mapResults`), forward `court`, derive import ID from `result.id` |
| `historyApi` (`src/api/history.ts`) | Calls nonexistent `GET /api/v1/history` (404) | Implement paginated `GET /api/v1/history` backed by `AuditLog` + case activity, or feature-flag until implemented |
| `documentsApi.listAcrossCases()` (`src/api/documents.ts`) | Calls nonexistent `GET /api/v1/documents` (404) | Implement `GET /api/v1/documents` scoped to cases where `owner_id == user.id` or active `CaseAccess` exists, with pagination |
| `qaApi` (`src/api/qa.ts`) | Double `/api/v1/api/qa` prefix + double `JSON.stringify` + unrouted page | Mount backend `qa_router` under `/api/v1/qa` (or use origin-relative `/api/qa`), pass raw object body (not pre-stringified), and restrict to admin in non-prod/ops mode |
| `casesApi.list` / `listAll` (`src/api/cases.ts`) | Backend ignores `q`, `status`, `page`, `page_size`; `listAll` can loop on unpaginated array | Implement `q`, `status`, `limit`, `offset` on `GET /api/v1/cases` and return `{ items, total, page, page_size }` |
| `avatarUrl` (`ProfilePage`, `Sidebar`) | Bare filename `<uuid>.png` causes `<img src>` 404 | Backend returns `/api/v1/auth/avatars/<uuid>.png` (auth-gated or dedicated avatar prefix) |
| `DocumentProcessingDetails` | Reads snake_case `qualityMetrics` after `camelizeKeys` | Read `usablePagePercentage`, `emptyPageCount`, `ocrFailurePageCount`, `nativeTextPageCount`, `ocrPageCount` |

---

## 2. `apiClient.ts` Session Refresh, CSRF & Abort Lifecycle

```mermaid
sequenceDiagram
    participant Caller as "useResource / Component"
    participant Client as "apiRequest()"
    participant Fetch as "fetchWithTimeout()"
    participant API as "Backend /api/v1"

    Caller->>Client: "apiRequest(path, { signal, timeoutMs, _retried: false })"
    Client->>Fetch: "Compose AbortSignal (init.signal + timeout controller)"
    Fetch->>API: "Request + Authorization: Bearer"
    alt "401 Unauthorized and !_retried"
        Client->>Client: "Await shared refreshInFlight singleton"
        Client->>API: "POST /auth/refresh (credentials: include, X-CSRF-Token: readCsrfToken())"
        alt "Refresh 200 OK"
            Client->>Client: "Retry apiRequest(..., _retried: true) ONCE"
        else "Refresh failed"
            Client-->>Caller: "Dispatch SESSION_EXPIRED_EVENT & reject"
        end
    end
```

### Specific Client Fixes
1. **Compose `AbortSignal`s Properly:** Replace `signal: init.signal ? undefined : controller.signal` with `AbortSignal.any([init.signal, controller.signal])` (or clear internal timer and attach abort listener to `init.signal`) so unmount cancellations and 60s–180s research timeouts actually work.
2. **Prevent 401 Infinite Recursion:** Add `_retried?: boolean` on internal `apiRequest` options; never attempt a second refresh if `_retried` is already `true`.
3. **CSRF & Credentials on Refresh:** Attach `X-CSRF-Token: readCsrfToken()` inside `requestRefresh()`, and ensure `httpAuthProvider.refreshSession()` sends `credentials: "include"`. Set `auth: false` on anonymous endpoints (`verifyEmail`, `resendVerification`, `requestPasswordReset`, `resetPassword`).
4. **Role Normalization (`toAuthUser` & `useAuth`):** Map backend `"ADMIN"`/`"SUPERADMIN"` → `"admin"` and `"USER"` → `"member"` consistently so `ProtectedRoute allow={["admin"]}` and `Sidebar` function for backend administrators.

---

## 3. React Lifecycle, XSS Defense & Build Hygiene

1. **Hooks Ordering Rules (Zero Conditional Hooks):**
   - `ProfilePage.tsx`: Move `useState` hooks above `if (!user) return ...`.
   - `DocumentTextViewer.tsx`: Move `useState` and `useEffect` above `if (!document) return ...`.
2. **Zero `dangerouslySetInnerHTML` XSS (`LegalResearchWorkspacePage.tsx`):**
   - Rewrite `Highlight` using pure React `text.split(re)` returning JSX text nodes and `<mark key={i}>{part}</mark>`.
3. **Strict URL Allowlisting (`isSafeHttpUrl`):**
   - Route every `<a href={...}>` rendering backend/scraped/AI URLs across all 10 affected components/pages (`safeMarkdown.tsx`, `Badges.tsx`, `SourceCard.tsx`, `CaseAnalysisPage`, `CourtroomPage`, `LegalContentExplorerPage`, `LegalDocumentReaderPage`, `ResearchPage`, `SimilarCasesPage`, `SupremeCourtJudgementsPage`) through `isSafeHttpUrl()` (`http:` / `https:` only).
   - Remove buggy `escapeHtml()` from `safeMarkdown.tsx` (React escapes JSX text nodes natively; `"<": "&gt;"` currently corrupts text).
4. **Sensitive Storage & Encoding:**
   - Move `kd-register-phone` and `kd-phone-proof` out of `localStorage` into Router navigation state / `sessionStorage` cleared immediately on submit.
   - Encode `sourceId` with `encodeURIComponent(sourceId)` in `LegalDocumentReaderPage.tsx`.
   - Add `try/catch` around `signInWithProvider` in `VerifyOTPPage.tsx`, clear `setInterval` on unmount, call `tokenStorage.clear()` on `resetPassword`, revoke `URL.createObjectURL` in `ProfilePage`, and fix encoding/mojibake (`Topbar.tsx:66`, `CasesPage.tsx`, `CaseManualCreationForm.tsx`, literal `\u201c`/`\u2014` in JSX).
5. **TypeScript & Test Hygiene:**
   - Fix the 2 `tsc --noEmit` errors (`VerifyOTPPage.tsx:1` unused `useRef`; `services/firebase.ts:255` `ConfirmationResult | null`).
   - Add `"test": "node --test tests/*.test.mjs"` to `frontend/package.json`, fix hardcoded Windows path in `firebaseAuth.test.mjs`, clean `.tmp-firebase-*.mjs` in `finally`, and set `Cross-Origin-Opener-Policy` to `same-origin-allow-popups` instead of `unsafe-none`.

