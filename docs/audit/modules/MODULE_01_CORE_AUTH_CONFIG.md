# Module 1 Audit Report: Core, Auth, Config & Secrets

**Date:** 2026-11-11  
**Audit Scope:** Combined Audit (Security, Correctness, Configuration & Secrets Hygiene, Code Quality)  
**Depth / Profile:** Deep  
**Target Snapshot:** Commit `d72d0af` (dirty working tree)

---

## 1. Scope & Files Reviewed

- **Entrypoint & Core (`backend/core/`, `backend/main.py`):**
  - `backend/main.py`
  - `backend/core/__init__.py`, `auth_tokens.py`, `case_permission.py`, `config.py`, `csrf.py`, `dependencies.py`, `exceptions.py`, `firebase_admin.py`, `jwt_service.py`, `logging.py`, `rate_limit.py`, `redis_client.py`, `refresh_tokens.py`, `security.py`
- **Auth & Health Routers:**
  - `backend/api/auth.py`
  - `backend/api/health.py`
- **Schemas, Env & Credential Artifacts Checked (structure/tracking only — no secret values recorded):**
  - `backend/schemas/auth.py`, `.gitignore`
  - `.env.example` (git-tracked), `backend/.env.example`, `frontend/.env.example`
  - `backend/.env` (gitignored, untracked), `frontend/.env` (gitignored, untracked)
  - `credentials.json` & `backend/credentials/client_secret.json` (both gitignored, untracked; verified via `git ls-files`)

---

## 2. Trust Boundaries & Positive Controls

- **Unauthenticated Internet Client → Auth/Health Endpoints:** `register`, `login`, `firebase-login`, `refresh`, `verify-email`, `resend-verification`, `forgot-password`, `reset-password`, `avatars/{filename}`, and `/health*` sit on the public trust boundary.
- **Authenticated User → Protected Endpoints:** `get_current_user` (`backend/core/dependencies.py:18-42`) validates signed JWTs (`sub`, `exp`, `iat`, `type == "access"`) and reloads active users from PostgreSQL (`user.is_active`).
- **Verified Positive Controls:**
  - Password hashing uses Argon2id (`pwdlib.PasswordHash.recommended()`, `backend/core/security.py:5`).
  - Refresh tokens use 48-byte `secrets.token_urlsafe`, SHA-256 hashing before DB storage, `httponly=True` cookies, row-level `.with_for_update()` locking, rotation, and reuse family revocation (`backend/core/refresh_tokens.py`, `backend/api/auth.py:477-528`).
  - Constant-time comparisons use `hmac.compare_digest` (`backend/core/csrf.py:60`, `backend/core/auth_tokens.py:134`).
  - Case access helper (`backend/core/case_permission.py:11-50`) checks owner or non-revoked `CaseAccess` and returns uniform `404` for missing/unauthorized cases.
  - `.env`, `credentials.json`, `*client_secret*.json`, and `backend/credentials/` are ignored by `.gitignore:3-13` and confirmed untracked via `git ls-files`.

---

## 3. Findings

### Critical

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M1-01** | Security / Secrets | `.env.example:6,11,21,31,34-35,39-42,49,67-68` | **Live secrets committed in git-tracked `.env.example`.** Contains populated API keys/tokens (`ECOURTSINDIA_API_KEY`, `ELEVEN_LABS_API_KEY`, `FIREBASE_API_KEY`, `QDRANT_API_KEY`, `NEO4J_AUTH_TOKEN`, `HUGGINGFACE_API_KEY`, and a `curl` `Authorization: Bearer` header on lines 67–68). Anyone with repo read access gains unauthorized access to external services and data stores. | Revoke and rotate every exposed key/token, scrub `.env.example` to placeholders, remove lines 67–68, and purge from git history. |
| **M1-02** | Security / Authz | `backend/api/auth.py:152-157`, `backend/schemas/auth.py:37` | **Arbitrary role mass-assignment on public registration.** `RegisterRequest.role` accepts arbitrary strings (`max_length=50`) and `register()` sets `assigned_role = str(payload.role or "USER").upper()` directly on `User.role`. Any unauthenticated caller can register as `ADMIN` or `SUPERADMIN` and bypass `_require_admin()` in `backend/api/legal_sources.py:71-84` (and `qa.py` once casing is fixed). | Remove `role` from `RegisterRequest` and hardcode `role="USER"` in `backend/api/auth.py:152-157`. |
| **M1-03** | Security / Auth | `backend/api/auth.py:672-680, 706-714` | **Verification & password-reset token disclosure in HTTP JSON responses.** `/resend-verification` and `/forgot-password` return `"delivery": {"channel": "preview", "token": ...}` / `code` directly in the HTTP response instead of sending out-of-band email. Any attacker can request a password reset for a victim email and immediately call `/reset-password` for full account takeover (plus account enumeration via conditional `"delivery"`/`"alreadyVerified"` fields). | Never return verification codes or reset tokens in HTTP responses outside an explicit dev-only preview flag; deliver out-of-band and return a uniform response regardless of account existence. |
| **M1-04** | Security / Auth & Bug | `backend/api/auth.py:320-388` | **Authentication bypass & account takeover in `firebase-login`.** Lines 324–327 look up `User` by `email` without requiring `email_verified=True`, making the linking and `firebase_uid` mismatch check at lines 363–388 (`if user is None and email:`) unreachable dead code. A Firebase token with an unverified matching email or mismatched `firebase_uid` logs into the victim's account. | Remove the pre-check email lookup at lines 324–327; only match/link by email when `email_verified is True`, and enforce `user.firebase_uid == firebase_uid` when already set. |

### High

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M1-05** | Security / Access Control | `backend/api/auth.py:848-851, 866-881`, `backend/documents/storage.py:18,98` | **Unauthenticated access to `private_storage/` via `/api/v1/auth/avatars/{filename}`.** Both confidential case documents and avatars are stored flat in `STORAGE_DIR` (`private_storage/`), and `get_avatar` has no `Depends(get_current_user)`, no image-extension allowlist, and no check that `filename` belongs to `User.avatar_url`. Any unauthenticated caller knowing/guessing a `<uuid32>.<ext>` filename can read confidential case documents. | Store avatars in `STORAGE_DIR / "avatars"`, require `Depends(get_current_user)` (or validate against `User.avatar_url`), and restrict `get_avatar` to `{".png", ".jpg", ".jpeg"}`. |
| **M1-06** | Security / Auth | `backend/core/firebase_admin.py:68-100, 120-136` | **Firebase audience validation bypass & Google OAuth2 token confusion.** When `FIREBASE_ADMIN_PROJECT_ID` is unset, `audience=None` skips `aud` validation and line 93 skips the manual check, accepting tokens from any Firebase project (and `verify_firebase_phone_token` lacks lines 93–99 completely). Additionally, falling back on *any* `Exception` (including revoked/expired errors) to `verify_oauth2_token` mixes Google numeric `sub` values into `User.firebase_uid`. | Fail closed when `firebase_admin_project_id` is unset; only fall back if Admin SDK init failed (not on `InvalidIdTokenError`/`ExpiredIdTokenError`/`RevokedIdTokenError`); enforce `aud` in phone verification; remove `verify_oauth2_token` fallback from Firebase verification. |
| **M1-07** | Security / Correctness | `backend/core/csrf.py:23,35` vs `frontend/src/services/apiClient.ts:178-197` | **CSRF cookie `Path=/api/v1/auth` breaks SPA double-submit CSRF flow.** `set_csrf_cookie` scopes `csrf_token` to `path="/api/v1/auth"`, so `document.cookie` on SPA pages (`/`, `/cases`, `/profile`) cannot read it; `X-CSRF-Token` is omitted and `/refresh`, `/logout`, and `/avatar` fail with `403`. | Change cookie `path="/"` in `set_csrf_cookie` and `clear_csrf_cookie` (`backend/core/csrf.py:23,35`). |
| **M1-08** | Security / Auth | `backend/core/auth_tokens.py:14-15, 41-55, 72-138` | **Volatile in-memory token/code store enables multi-worker replay & lockout bypass.** `_verification_codes` and `_used_tokens` are process-local globals: consumed reset JWTs can be replayed on other workers/after restarts; `verify_verification_token` never records `jti` as used; `issue_verification_credentials` resets `attempts: 0` on `/resend-verification`, bypassing the 10-attempt brute-force cap; and unbounded structures grow indefinitely. | Persist verification codes, attempt counters, and consumed `jti` hashes in Redis (atomic `SET NX EX` / `INCR`) or PostgreSQL. |

### Medium

| ID | Category | Location | Finding & Concrete Impact | Smallest Effective Fix |
|---|---|---|---|---|
| **M1-09** | Security / Auth | `backend/api/auth.py:227-245` | **User enumeration on `/login`.** Returns `404 account_not_found` for unknown emails vs `401 Incorrect password`, allowing email enumeration. | Return uniform `401` (`"Invalid email or password"`) with constant-time dummy hash check when user is missing (if UX contract allows). |
| **M1-10** | Correctness / Auth | `backend/api/auth.py:484,498,504,514` | **`clear_refresh_cookie(response)` discarded on `HTTPException`.** FastAPI discards header mutations on `response` when raising `HTTPException`, leaving stale/revoked refresh cookies in the browser. | Return `JSONResponse(..., status_code=401)` with `clear_refresh_cookie` applied (or attach cookie deletion headers). |
| **M1-11** | Security / Auth | `backend/api/auth.py:742-797` | **`reset_password` bypasses `user.is_active` check.** Deactivated users can reset their password and obtain active access + refresh tokens. | Enforce `if not user.is_active: raise HTTPException(403, ...)` in `reset_password`. |
| **M1-12** | Correctness / Concurrency | `backend/api/auth.py:131-140, 164-172` | **TOCTOU race on `phone_verification_proof` & misleading `409`.** Query lacks `.with_for_update()`, and duplicate `User.phone` `IntegrityError` returns `"Email is already registered"`. | Add `.with_for_update()` to `PhoneVerification` query and distinguish email vs phone constraint errors on `IntegrityError`. |
| **M1-13** | Security / Health | `backend/api/health.py:26-32, 53-143` | **Health endpoints leak raw exception strings & `/health/db` crashes with 500.** `/redis` and `/qdrant` expose `_truncate(str(exc))`; `/llm` exposes model/provider internals and instantiates an LLM client per unauthenticated request; `/health/db` lacks `try/except`. | Catch DB errors in `/health/db`, redact raw exception strings from `/redis` and `/qdrant`, rate-limit `/health/llm`, and restrict detailed health diagnostics if needed. |
| **M1-14** | Configuration / Security | `backend/core/config.py:17-18,21,74-75,110-122`, `backend/main.py:142-145,157-163` | **Missing production validation on JWT secret, algorithm, CORS wildcard, and OpenAPI exposure.** `environment` check is case-sensitive (`"production"`), `jwt_secret_key` has no min length, `jwt_algorithm` has no allowlist, `cors_origins="*"` isn't blocked with `allow_credentials=True`, and `/docs`/`/redoc` stay enabled in production. | Normalize `environment`, require `len(jwt_secret_key) >= 32` in prod, allowlist HS256/384/512, validate `cookie_samesite` + reject `"*"` CORS with credentials, and disable Swagger/OpenAPI in prod. |
| **M1-15** | Configuration / Contract | `backend/core/config.py:24,56,76-77,85,133`, `backend/core/rate_limit.py:6`, `.env.example:11` | **Env key mismatch (`ELEVEN_LABS_API_KEY` vs `elevenlabs_api_key`) & dead config fields.** `.env.example` / `backend/.env.example` use `ELEVEN_LABS_API_KEY`, silently ignored by `Settings.elevenlabs_api_key`. `rate_limit_per_minute`, `cookie_http_only`, `cookie_name`, `google_oauth_credentials_path`, and `google_client_secret` are unused/ignored; `Limiter` uses in-memory storage instead of `redis_url`. | Rename env examples to `ELEVENLABS_API_KEY`, wire Redis storage & defaults into `Limiter`, and use `settings.cookie_name` or remove dead config fields. |
| **M1-16** | Correctness / Authz | `backend/api/qa.py:229`, `backend/api/legal_sources.py:71-77`, `backend/core/case_permission.py:44` | **Role casing mismatch across routers.** `auth.py` stores uppercase (`"ADMIN"`), `legal_sources.py` checks `{"ADMIN", "SUPERADMIN"}`, while `qa.py` checks lowercase `"admin"`, and `case_permission.py:44` does a case-sensitive check against `access.access_role`. | Normalize `.upper()` in `case_permission.py:44` and `qa.py`. |

### Low / Code Quality

| ID | Category | Location | Finding | Smallest Effective Fix |
|---|---|---|---|---|
| **M1-17** | Correctness | `backend/core/security.py:12-13` | `verify_password()` crashes with `TypeError`/`UnknownHashError` if `User.password_hash` is `None` or malformed. | Guard `if not hashed_password: return False` and catch `UnknownHashError`. |
| **M1-18** | Code Quality | `backend/api/auth.py:29,52-53,111,802,848`, `backend/core/firebase_admin.py:3,26,43,58`, `backend/core/exceptions.py`, `backend/core/logging.py`, `backend/main.py:50,159,170-222` | Dead imports/vars (`FirebaseLinkRequest`, `_verification_codes`, `_reset_tokens`, duplicate `_now()`, `QdrantStore`, `lru_cache`), orphan avatar files on re-upload, empty `exceptions.py`/`logging.py` modules, `os.environ` mutation in `firebase_admin.py`, and unlocked `get_case_chat_service()` lazy init. | Clean up dead code, delete replaced avatar files safely, add locking around lazy singletons, and configure central redacting logging. |

---

## 4. Needs Validation (Runtime / Deployment)
- **Reverse-Proxy / Cross-Origin Cookie Topology:** Whether production serves frontend and API on the same site/origin (required for `document.cookie` CSRF readability) and terminates TLS (`COOKIE_SECURE=true`, `COOKIE_SAMESITE`).
- **OAuth / Firebase Console Settings:** Verify whether rotated credentials have been issued for all keys exposed in `.env.example` and whether `backend/.env` values are environment-scoped.

---

## 5. Verification Status
- `git ls-files .env backend/.env frontend/.env credentials.json backend/credentials/client_secret.json` confirmed none of the local secret/credential files are tracked; however `.env.example` IS git-tracked and contains live secrets (`M1-01`).
- Offline Python syntax check (`compileall backend`) passed (`exit 0`). HTTP auth integration tests are currently missing (see Module 10 report).

