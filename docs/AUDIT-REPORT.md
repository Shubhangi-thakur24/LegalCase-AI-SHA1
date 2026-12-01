# Backend and Frontend Audit

**Date:** 2026-10-25  
**Scope:** Current backend and frontend working-tree snapshot, including staged and unstaged changes.  
**Status:** The frontend production build remains blocked. Backend test configuration and stale backend test expectations were fixed in a follow-up; the full backend suite now passes.

## Executive summary

The backend has explicit bearer-token authentication, case-level role checks, and document-upload validation. The main release blocker found is in the frontend important-facts API addition: malformed TypeScript prevents both the frontend build and type check from completing. The authentication flow also has two distinct refresh/session-restoration defects, and the dashboard's cross-case document listing calls a backend route that is not implemented. Backend test setup and expectations were corrected after the initial audit; all 363 backend tests now pass against an isolated PostgreSQL database.

This is a source review and local validation, not a penetration test or a complete review of deployed infrastructure and dependency advisories. The worktree contains numerous pre-existing staged and unstaged changes; this report assesses the current snapshot and does not attribute unrelated changes to this audit.

## Findings

| ID | Severity | Area | Evidence | Finding and impact | Recommended action |
|---|---|---|---|---|---|
| F-01 | **High** | Frontend correctness / release blocker | [frontend/src/api/documents.ts:123](./frontend/src/api/documents.ts#L123) | `importantFactsApi.extract` contains `/cases/ + /documents/ + /important-facts` as unquoted expressions. The frontend build reports an unterminated regular expression at line 124, and TypeScript reports TS1161. Even after fixing the syntax, the method currently does not use `caseId` or `documentId`, so it would not call the backend route for the requested case/document. | Build the URL with the encoded case and document IDs, matching the backend route `/api/v1/cases/{case_id}/documents/{document_id}/important-facts`, then rerun the build and type check. |
| F-02 | **High** | Frontend authentication / session restoration | [frontend/src/hooks/useAuth.tsx:85](./frontend/src/hooks/useAuth.tsx#L85), [frontend/src/services/auth/httpProvider.ts:105](./frontend/src/services/auth/httpProvider.ts#L105) | On initial app load, the provider calls `getSession()`, which makes an authenticated `GET /auth/me`. The access token is memory-only, so after a browser reload there is no bearer token; the valid HTTP-only refresh cookie is not used by this startup path. The user is therefore treated as unauthenticated instead of having the session restored. | For the HTTP provider, restore through the refresh-cookie flow first, then fetch `/auth/me`; retain the local-provider restore behavior. |
| F-03 | **High** | Frontend/backend authentication | [frontend/src/services/apiClient.ts:127](./frontend/src/services/apiClient.ts#L127), [frontend/src/services/auth/httpProvider.ts:110](./frontend/src/services/auth/httpProvider.ts#L110), [backend/core/csrf.py:47](./backend/core/csrf.py#L47) | Both frontend refresh flows issue `POST /auth/refresh` without an `X-CSRF-Token` header. The backend requires an allowed `Origin` plus a header value matching the readable `csrf_token` cookie, so refresh is rejected with 403. This breaks recovery after the access token expires and also prevents any direct refresh-session call from succeeding. | Read the CSRF cookie and send its value in `X-CSRF-Token` for every refresh request; add tests covering the refresh flow and CSRF rejection. |
| F-04 | **Medium** | Frontend/backend API contract | [frontend/src/api/documents.ts:110](./frontend/src/api/documents.ts#L110), [backend/api/documents.py:90](./backend/api/documents.py#L90), [frontend/src/pages/app/DashboardPage.tsx:37](./frontend/src/pages/app/DashboardPage.tsx#L37), [frontend/src/pages/app/DocumentsIndexPage.tsx:9](./frontend/src/pages/app/DocumentsIndexPage.tsx#L9) | `listAcrossCases()` requests `/documents`, and is used by the dashboard and documents index. The backend document router exposes case-scoped `/{case_id}/documents` endpoints; no cross-case `GET /documents` endpoint is implemented. These views will receive a 404 instead of document processing states/list results. | Add an authenticated, paginated cross-case endpoint with per-case authorization, or change the client to an existing endpoint that provides the required data. |
| F-05 | **Medium** | Backend security configuration | [backend/core/config.py:13](./backend/core/config.py#L13), [backend/core/config.py:51](./backend/core/config.py#L51), [backend/api/auth.py:43](./backend/api/auth.py#L43) | `cookie_secure` defaults to `False`, and the refresh-token cookie copies that setting into its `Secure` attribute. If a production deployment omits `COOKIE_SECURE=true`, browsers may send the refresh token over an unencrypted HTTP connection. This is a deployment-configuration risk; the deployment environment was not inspected. | Make secure cookies the production default and validate at startup that production cannot run with `cookie_secure=False`; keep an explicit development-only override if needed. |
| F-06 | **Resolved** | Backend test contract | [tests/test_courtroom_api.py:231](./tests/test_courtroom_api.py#L231), [tests/test_courtroom_api.py:269](./tests/test_courtroom_api.py#L269) | Courtroom tests expected an older response shape that omitted the intentional hypothetical-witness turn and the default empty `source_references` list. Assertions now cover the current response contract. | Verified by the full backend suite. |
| F-07 | **Resolved** | Backend test setup | [tests/conftest.py:28](./tests/conftest.py#L28), [tests/test_case_intake_batch_api.py:33](./tests/test_case_intake_batch_api.py#L33) | Database test setup used URL-prefix matching to decide whether TLS was needed, which misclassified localhost URLs containing credentials. Once the isolated database ran, multipart tests also exposed form fields passed as a tuple list, which the installed HTTP client omitted when files were present. The setup now parses the URL hostname and tests send multipart form data as a mapping. | Verified by the full backend suite. |

## Validation

| Check | Result |
|---|---|
| `npm run build` (from `frontend`) | **Failed** — unterminated regular expression in `frontend/src/api/documents.ts:124` (F-01). |
| `npx tsc --noEmit -p tsconfig.json` (from `frontend`) | **Failed** — TS1161 at the same source line (F-01). |
| `python -m pytest -q` (with a temporary PostgreSQL cluster and current Alembic migrations) | **363 passed**. The temporary database was shut down and removed after the run. |
| `python -m compileall -q backend` | Passed. |

## Positive observations

- Authenticated routes resolve active users from signed access tokens.
- Case and document routes use a shared case-access check with role restrictions.
- Uploads are constrained by file type, MIME type, size, and content signature before storage.
- The backend has focused tests for authentication/security and API behaviors, although the current full suite is not green.

## Scope limitations

- The local database was unreachable during the backend test run; database-backed integration behavior remains unverified.
- The frontend cannot be type-checked or bundled until F-01 is corrected.
- This review does not establish whether production deployments set `COOKIE_SECURE`, nor does it assess live infrastructure, browser behavior, or third-party dependency advisories.
- The code knowledge graph index predates this working-tree snapshot; relevant source was read directly where the index reported changed metadata.
