# Module 9 Audit Report: Frontend Web Application

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Security/XSS/CSRF/Auth, Backend API Contracts, TypeScript Build, React Lifecycle & Quality)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Local Build & Type-Check Baseline

- **`npx tsc --noEmit -p tsconfig.json` (in `frontend/`):** **FAILED (exit 1)** with 2 TypeScript errors:
  1. `src/pages/VerifyOTPPage.tsx(1,21): error TS6133: 'useRef' is declared but its value is never read.`
  2. `src/services/firebase.ts(255,3): error TS2322: Type 'null' is not assignable to type 'ConfirmationResult'.`
- **`npm run build` (`vite build`):** **PASSED** (`dist/index.html` single-file bundle `2,076.97 kB` built in 34.82s; Vite does not invoke `tsc`).

---

## 2. Scope & Files Reviewed

- **Config & Entry (`frontend/`):** `package.json`, `vite.config.ts`, `tsconfig.json`, `index.html`, `.env`, `.env.example`, `src/main.tsx`, `App.tsx`, `AppRoutes.tsx`
- **API Layer (`frontend/src/api/` — all 13 files):** `analysis.ts`, `cases.ts`, `chat.ts`, `client.ts`, `courtroom.ts`, `documents.ts`, `history.ts`, `legalSources.ts`, `qa.ts`, `research.ts`, `search.ts`, `similarCases.ts`, `types.ts`
- **Auth, Firebase & Services (`src/auth/`, `src/firebase/`, `src/services/`):** `authorization.ts`, `firebase/*`, `apiClient.ts`, `apiErrors.ts`, `authService.ts`, `firebase.ts`, `firebaseAuth.ts`, `localWorkspace.ts`, `preferences.ts`, `tokenStorage.ts`, `auth/{types,crypto,httpProvider,firebaseProvider,localProvider}.ts`
- **Hooks, Utils, Validation, Components & Pages:** all hooks (`useAuth.tsx`, `useResource.ts`, etc.), `validation/authSchemas.ts`, `utils/*`, `components/*`, and `pages/*`.

---

## 3. Findings

### Critical

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M9-01** | React Lifecycle / Crash | `frontend/src/pages/app/ProfilePage.tsx:46-51`, `frontend/src/components/documents/DocumentTextViewer.tsx:9-25` | **Fatal React Rules-of-Hooks violations.** Both components return early (`if (!user)` / `if (!document)`) *before* calling `useState`/`useEffect`. Transitioning between loading and loaded states crashes the UI with React's hooks-order invariant error. | Move all `useState` and `useEffect` calls unconditionally above early `return`s. |
| **M9-02** | API Contract / Crash | `frontend/src/api/search.ts:6`, `api/client.ts:46,55-65`, `pages/app/LegalResearchWorkspacePage.tsx:252,278,483,578-634` | **CamelCase key transformation breaks `LegalResearchWorkspacePage` search.** `searchApi.search` omits `raw: true`, so `camelizeKeys()` rewrites `match_terms`/`unsupported_filters`/`case_id`/`document_id`; the page reads snake_case (`r.match_terms`, `results.unsupported_filters.length`), throwing `TypeError` on every search hit and breaking `openDoc()`. | Pass `{ raw: true }` in `searchApi.search()` (or migrate page & types to camelCase consistently). |

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M9-03** | Security / DOM XSS | `frontend/src/pages/app/LegalResearchWorkspacePage.tsx:121-130, 602` | **Stored/Reflected DOM XSS via `dangerouslySetInnerHTML` in `Highlight`.** Regex-escapes search terms, then injects unescaped `text` (`item.excerpt`) with `<mark>$1</mark>` into `dangerouslySetInnerHTML`. Any HTML/JS in document excerpts executes in the browser. | Replace `dangerouslySetInnerHTML` with pure React JSX splitting (`text.split(re)` + `<mark>` nodes). |
| **M9-04** | Security / Auth & CSRF | `frontend/src/services/apiClient.ts:147-155, 178-197, 209`, `auth/httpProvider.ts:82-86` | **CSRF header omitted on refresh + credentials omitted on `httpAuthProvider.refreshSession()`.** `requestRefresh()` omits `X-CSRF-Token`, causing `403` on `/auth/refresh`; `httpProvider.refreshSession()` passes `auth: false`, sending `credentials: "same-origin"` instead of `"include"` on cross-origin dev setups; and cross-origin cookie scoping blocks `document.cookie` reads of `csrf_token`. | Send `X-CSRF-Token` in `requestRefresh()`, pass `credentials: "include"` on refresh calls, and configure same-origin proxy / `Path=/` CSRF cookie. |
| **M9-05** | Security / Role Contract | `frontend/src/types/auth.ts:3`, `AppRoutes.tsx:141`, `Sidebar.tsx:85`, `authorization.ts:4-6`, `httpProvider.ts:11`, `useAuth.tsx:210` vs `backend/api/auth.py:152` | **Role casing mismatch (`"ADMIN"`/`"USER"` vs `"admin"`/`"member"`) locks out backend admins.** Backend emits uppercase `"ADMIN"`/`"USER"`, while `ProtectedRoute` and `Sidebar` require lowercase `"admin"`. | Normalize incoming backend roles in `toAuthUser` (`httpProvider.ts`) and `useAuth.tsx` (`"ADMIN"`/`"SUPERADMIN"` -> `"admin"`, `"USER"` -> `"member"`). |
| **M9-06** | API Contract / 404 | `frontend/src/api/history.ts:10` | **Calls nonexistent `GET /api/v1/history`.** `HistoryPage`, `DashboardPage`, and `CaseActivityOverview` always 404 against the FastAPI backend. | Implement `/api/v1/history` on backend or guard/remove the client call. |
| **M9-07** | API Contract / 404 | `frontend/src/api/documents.ts:110-116` | **Calls nonexistent `GET /api/v1/documents` (`listAcrossCases`).** `DocumentsIndexPage` and `DashboardPage` always 404 against the FastAPI backend. | Implement authenticated paginated `GET /api/v1/documents` on backend or aggregate case-scoped routes. |
| **M9-08** | API Contract / 404+422 | `frontend/src/api/qa.ts:4, 11-14`, `services/apiClient.ts:13, 208` vs `backend/main.py:225`, `AppRoutes.tsx` | **`qaApi` double `/api/v1/api/qa` prefix + double `JSON.stringify` + unrouted page.** Requests hit `/api/v1/api/qa/*` (404), `qaApi.run` double-encodes JSON (422), and `QADashboardPage.tsx` isn't wired into `AppRoutes.tsx`. | Align `/api/v1/qa` mount path, pass raw object body to `request()`, and wire the route if active. |
| **M9-09** | API Contract / Crash | `frontend/src/api/research.ts:19-55, 68-81`, `SupremeCourtJudgementsPage.tsx:143, 151-165, 244` | **`researchApi.search` snake-case mapping breaks after `camelizeKeys()`.** `mapResults()` reads `result.source_document_id` / `result.source_url` (all `undefined`); "Import to case" crashes on `undefined.split(":")`, and external URLs disappear. `court` filter is also ignored. | Pass `raw: true` in `researchApi.search()` or read camelCase fields in `mapResults()`, and forward `court`. |
| **M9-10** | Correctness / Reliability | `frontend/src/services/apiClient.ts:134-143, 222-227` | **`fetchWithTimeout` drops caller `AbortSignal` & 401 refresh lacks retry limit.** `init.signal ? undefined : controller.signal` discards *both* signals, disabling unmount aborts and 60–180s endpoint timeouts; 401 retry recursion has no `_retried` guard. | Use `init.signal ?? controller.signal` (only arming default timeout if no custom signal) and guard 401 retry with `_retried` once. |

### Medium & Medium-High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M9-11** | Security / XSS URI | `safeMarkdown.tsx:34-40`, `Badges.tsx:115-120`, `SourceCard.tsx:46-50`, `CaseAnalysisPage.tsx:105-108`, `CourtroomPage.tsx:312`, `LegalContentExplorerPage.tsx:269-273`, `LegalDocumentReaderPage.tsx:48-50`, `ResearchPage.tsx:139-145`, `SimilarCasesPage.tsx:79-89,138-150`, `SupremeCourtJudgementsPage.tsx:244-248` | **10 `<a href={...}>` sinks render backend/external URLs without `isSafeHttpUrl()` validation.** Allows `javascript:`/`data:` URI execution if poisoned data is returned. | Gate every external `<a href={...}>` through `isSafeHttpUrl()` (`http:`/`https:` only). |
| **M9-12** | API Contract | `frontend/src/api/cases.ts:76-91`, `api/client.ts:68-87` vs `backend/api/cases.py:183-211` | **`casesApi.list` passes `q`, `status`, `page`, `page_size` ignored by backend; `listAll` can duplicate unpaginated arrays.** | Implement server-side filtering/pagination or handle unpaginated arrays without looping in `listAll`. |
| **M9-13** | API Contract | `ProfilePage.tsx:53,123`, `Sidebar.tsx:93` vs `backend/api/auth.py:851,866` | **Bare avatar filename passed to `<img src>` causes 404.** Backend returns `<uuid>.png`, not `/api/v1/auth/avatars/<uuid>.png`. | Resolve avatar filenames to `${BASE_URL}/auth/avatars/${name}` (or return full path from backend). |
| **M9-14** | Build / TypeScript | `VerifyOTPPage.tsx:1`, `services/firebase.ts:255` | **`tsc --noEmit` fails with 2 compile errors** (unused `useRef`, `null` assigned to `ConfirmationResult`). | Remove unused `useRef` and type `ConfirmationResult \| null`. |
| **M9-15** | Correctness / UI | `frontend/src/components/documents/DocumentProcessingDetails.tsx:39-53` | **Reads snake_case `qualityMetrics` keys after `camelizeKeys()`**, hiding all 5 quality metrics. | Switch to camelCase property names. |
| **M9-16** | Correctness / UI | `frontend/src/components/chat/safeMarkdown.tsx:10-12, 24-30, 52-76` | **`escapeHtml` maps `"<"` to `"&gt;"` and double-escapes JSX text nodes**, rendering literal HTML entities and corrupted `<` comparisons. | Remove `escapeHtml` when rendering React JSX text nodes. |
| **M9-17** | Reliability / Lifecycle | `VerifyOTPPage.tsx:82-90,272,287`, `useAuth.tsx:128-143,185-246`, `CourtroomReportPage.tsx:151`, `CourtroomQualityPage.tsx:103-134`, `ProfilePage.tsx:35,68` | **Unhandled async rejections on social sign-in buttons, leaked `setInterval`, `tokenStorage.clear()` missing on `resetPassword`, unguarded optional chains, dynamic Tailwind classes, and unrevoked `URL.createObjectURL`.** | Add `try/catch` handlers, clear interval on unmount, clear tokens on reset, add optional chaining, use static Tailwind classes, and revoke object URLs. |

### Low & Low-Medium

- **`frontend/.env.example:1-5`:** Contains live Firebase project config (`AIzaSy...`, `myloginpage-6a278`) instead of placeholders.
- **`VerifyOTPPage.tsx:16-17,37,61,78,123`:** Stores `kd-register-phone` and `kd-phone-proof` in persistent `localStorage` rather than route state or `sessionStorage`.
- **`LegalDocumentReaderPage.tsx:20,23`:** Interpolates `sourceId` without `encodeURIComponent()`.
- **`frontend/vite.config.ts:19-28`:** Sets `"Cross-Origin-Opener-Policy": "unsafe-none"` (prefer `same-origin-allow-popups`).
- **`httpProvider.ts:103-137` & `RegisterForm.tsx:150-154`:** Anonymous auth calls omit `auth: false`; `RegisterForm` drops selected role.
- **Encoding / Mojibake:** `Topbar.tsx:66` (`??????`), `CaseManualCreationForm.tsx` / `CasesPage.tsx` (`â€¦`, `Â·`), and `LegalResearchWorkspacePage.tsx:602,617` / `SupremeCourtJudgementsPage.tsx:258` (literal `\u201c`/`\u201d`/`\u2014` in JSX text).

