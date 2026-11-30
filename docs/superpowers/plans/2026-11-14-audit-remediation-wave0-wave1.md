# Audit Remediation Plan: Wave 0 & Wave 1 (Security Containment & Core Stability)

> **Date:** 2026-11-14  
> **Source Specs:** `docs/audit/modules/` (Modules 01–10) & `docs/design/` (HLD + LLD 01–07)  
> **Approach:** Inline TDD Execution per `executing-plans`, applying Ponytail Engineering (minimal code, high safety, zero dead weight)

---

## Task Overview

- **Task 1: Wave 0 - Emergency Security Containment**
  - Scrub committed keys and raw curl headers in `.env.example`
  - Forbid `role` in `RegisterRequest` schema and enforce hardcoded `role = "USER"` in registration
  - Guard `preview_token` disclosure in `resend-verification` and `forgot-password` endpoints
  - Fix Firebase login: require `email_verified == True` for email linking and verify `firebase_uid` matching
  - Remove fallback external AI URL (`api.ai.kodekloud.com`) from config
  - Restrict `/api/v1/auth/avatars/{filename}` to sanitized avatar storage only with path traversal protection
  - Enforce `get_authorized_case` on `/api/v1/knowledge-graph/cases/{case_id}` to prevent cross-tenant IDOR

- **Task 2: Wave 1 - Backend Core Stability & API Fixes**
  - Fix missing import `SearchResultSource` in `backend/api/cases.py`
  - Fix async scalar query syntax error `(await db.scalars(...)).all()` in `backend/legal_sources/settings.py`
  - Remove duplicate API router from `backend/schemas/important_facts.py` and ensure pure Pydantic models
  - Fix role casing in `backend/api/qa.py` (`(user.role or "").upper() == "ADMIN"`) and apply locks to status/history routes
  - Enforce `path="/"` on CSRF token cookie in `backend/core/csrf.py`

- **Task 3: Wave 1 - Frontend Stability, Security & TypeScript Cleanliness**
  - Fix React Rules of Hooks violations in `frontend/src/pages/app/ProfilePage.tsx` and `frontend/src/components/documents/DocumentTextViewer.tsx`
  - Fix DOM XSS in `Highlight` component in `frontend/src/pages/app/LegalResearchWorkspacePage.tsx`
  - Fix TypeScript errors in `VerifyOTPPage.tsx` and `firebase.ts`
  - Fix API client refresh to attach `X-CSRF-Token` header

- **Task 4: Verification Gate**
  - Run TypeScript compile check (`npx tsc --noEmit`)
  - Run frontend test suite (`node --test`)
  - Run targeted backend unit test suite (`pytest`)

---

## Execution Ledger

| Step | State | Notes / Rulings |
| --- | --- | --- |
| Task 1 | Completed | Wave 0 Security Containment: `auth_delivery_preview_enabled` strict check, knowledge-graph IDOR authorization on `/cases/{case_id}`, scrubbed placeholders, strict user role assignment, avatar isolated storage. |
| Task 2 | Completed | Wave 1 Backend Core Stability: imported `SearchResultSource`, verified query syntax, pure Pydantic schemas in `important_facts`, case-insensitive role check & mutex on QA, root path `/` on CSRF cookie, added multi-tenant `GET /api/v1/documents`. |
| Task 3 | Completed | Wave 1 Frontend Fixes & TS Cleanliness: fixed stateful regex in `Highlight` component, fixed `fetchWithTimeout` abort signal preservation, attached `_retried` guard on 401 refresh, wired `/qa` route, cleaned unused imports, fixed calendar export and case timeline types. |
| Task 4 | Completed | Verification Gate: `npx tsc --noEmit` exits with 0 errors across frontend; 23/23 frontend node unit tests pass; 11/11 auth direct tests pass; 5/5 wave 0 & 1 backend assertions pass. |
