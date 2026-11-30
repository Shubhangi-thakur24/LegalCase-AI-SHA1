# Backend Security & Quality Audit Report — LegalCase AI

**Project:** LegalCase AI — Explainable Bilingual Multi-Agent Legal Intelligence Platform  
**Component audited:** Backend (FastAPI) — `backend/`  
**Audit date:** 2026-10-31  
**Auditor:** Automated source-code review (static analysis + manual inspection)  
**Report status:** Draft — source review only, not a penetration test

---

## 1. Executive summary

The backend is a FastAPI application (`backend/main.py`) with routers under `backend/api/`, shared services under `backend/services/`, agent orchestration under `backend/agents/`, RAG + retrieval under `backend/rag/`, and a knowledge-graph / legal-sources / web-research stack. Persistence uses PostgreSQL (asyncpg) via SQLAlchemy async sessions, with Redis, Qdrant (vector), and Neo4j as secondary stores. Authentication is session/cookie-based (refresh token in an HTTP-only cookie, short-lived JWT access token in the Authorization header) with CSRF protection, Firebase identity linking, and per-case role-based access control.

**Overall impression:** The backend has a well-considered security surface for an early-stage product: refresh-token rotation with family revocation on reuse, CSRF validation on state-changing auth endpoints, Argon2 password hashing, strict upload validation (extension + MIME + magic-signature + PIL decode), a production cookie-security guardrail, and a 363-test suite that passes against an isolated PostgreSQL cluster.

**Primary concerns:**
1. Password-reset and email-verification tokens are returned directly in API responses (`forgot-password`, `resend-verification`) and held in in-memory dictionaries — this bypasses out-of-band delivery and is unsafe if the same code path runs in production.
2. Single-document upload calls `store_upload()` without the explicit `validate_upload_file()` gate that the batch and avatar paths use.
3. No per-account lockout or failed-attempt tracking on login/verification (only a coarse IP-based rate limit).
4. `cookie_secure` defaults to `False` (production is guarded by a startup validator, but the default is insecure).
5. Dead / unreachable code in `core/config.py` and `api/documents.py`.

No Critical findings were identified. The full list of findings is in Section 5.

---

## 2. Scope & methodology

**In scope:**
- All Python source under `backend/` (routers, core, services, agents, documents, database, vectorstore, knowledge_graph, ml).
- Configuration: `backend/core/config.py`, `backend/.env`, `backend/.env.example`.
- Application wiring: `backend/main.py` (lifespan, middleware, CORS, rate limiting).
- Tests: `tests/` (pytest; `testpaths = ["backend"]` in `pyproject.toml`).

**Out of scope:**
- Frontend (`frontend/`) — covered by a separate audit.
- Deployed infrastructure, live cloud Qdrant/Neo4j instances, firewall/TLS termination, CI/CD pipelines.
- Penetration testing, dynamic fuzging, dependency vulnerability scanning (e.g., `safety`, `pip-audit`), and third-party SAST.
- The ML/inference providers (Hugging Face, LocalAI, Bharat-GGUF) runtime behavior.

**Method:** Read key source files end-to-end (`main.py`, `core/config.py`, `core/csrf.py`, `core/dependencies.py`, `core/security.py`, `core/jwt_service.py`, `core/rate_limit.py`, `core/case_permission.py`, `api/auth.py`, `api/documents.py`, `documents/validator.py`, `database/models/`, `.env.example`), cross-referenced against the prior audit notes in `docs/AUDIT-REPORT.md` and `docs/architecture_audit.md`. No database or network was probed.

---

## 3. Architecture overview

| Layer | Location | Notes |
|---|---|---|
| Entry point / app wiring | `backend/main.py` | FastAPI app; lifespan manages Redis, Qdrant, Firebase Admin; CORS + SlowAPI rate-limit middleware; 18 routers mounted under `/api/v1` |
| Configuration | `backend/core/config.py` | Pydantic `BaseSettings` from `backend/.env`; `lru_cache` on `get_settings()` |
| Auth | `backend/api/auth.py`, `backend/core/dependencies.py`, `backend/core/jwt_service.py`, `backend/core/csrf.py`, `backend/core/refresh_tokens.py` | JWT access (15 min), refresh token (7 days) in HTTP-only cookie, CSRF token cookie, Firebase linking, refresh rotation + family revocation |
| Case access control | `backend/core/case_permission.py` | Owner-or-CaseAccess role gate (`VIEWER`/`EDITOR`), 404 for unauthorized (obfuscates existence) |
| Documents | `backend/api/documents.py`, `backend/documents/` | Upload (single + batch), process, classify, precedents, canonical payload; upload validation in `documents/validator.py` |
| Storage | `backend/documents/storage.py` | Filesystem storage under `private_storage` |
| DB / migrations | `backend/database/`, `alembic.ini` | SQLAlchemy async, PostgreSQL only (`validate_database_url` rejects SQLite), Alembic |
| Caching / vector / graph | `backend/core/redis_client.py`, `backend/vectorstore/qdrant_*.py`, `backend/knowledge_graph/` | Redis, Qdrant (`legal_document_chunks`), Neo4j |
| Agents / RAG | `backend/agents/`, `backend/rag/` | Multi-agent (Saar summarization, etc.), hybrid retrieval (semantic + keyword) |
| LLM providers | `backend/rag/llm_providers/` | Hugging Face API, LocalAI, Ollama, Bharat-GGUF, Claude-compatible |

---

## 4. Positive observations

| # | Observation | Evidence |
|---|---|---|
| P-1 | Refresh-token rotation with reuse detection (family revocation) | `backend/api/auth.py:411–422` (rotate), `:383–393` (revoke family on reuse/theft) |
| P-2 | CSRF validation on state-changing auth endpoints (refresh, logout, resend-verification, forgot-password, reset-password, avatar) | `backend/core/csrf.py:39–65`; `auth.py` calls `validate_csrf` on `/refresh`, `/logout`, `/resend-verification`, `/forgot-password`, `/reset-password`, `/avatar` |
| P-3 | Password hashing via `pwdlib` recommended hasher (Argon2-family) | `backend/core/security.py:2–12` |
| P-4 | Short-lived JWT access tokens (15 min) with `type` claim enforcement | `backend/core/jwt_service.py:13–27`, `:28–39` (`require: ["sub","exp","iat","type"]`) |
| P-5 | Upload defense-in-depth: extension + MIME + magic signature + PIL image verify + decompression-bomb guard + size + null-byte check | `backend/documents/validator.py:38–148` |
| P-6 | Path-traversal protection on avatar serving | `backend/api/auth.py:767–769` (`Path(filename).name`) |
| P-7 | Privacy-preserving password reset / resend (does not reveal whether an email is registered) | `backend/api/auth.py:600–601`, `:559–561` |
| P-8 | Rate limiting on auth endpoints via SlowAPI | `backend/api/auth.py` (`@limiter.limit(...)` on register/login/refresh/resend/forgot/reset), `backend/core/rate_limit.py` |
| P-9 | Database URL validator rejects SQLite; PostgreSQL/asyncpg required | `backend/core/config.py:143–150` |
| P-10 | Startup guard refuses to run production with insecure cookies | `backend/core/config.py:104–117` |
| P-11 | Full backend suite passes (363 tests) against isolated PostgreSQL; `python -m compileall backend` passes | `docs/AUDIT-REPORT.md` validation table |

---

## 5. Findings

Severity key: **Critical** / **High** / **Medium** / **Low** / **Info** / **Resolved**.

### F-01 — High — Reset/verification tokens returned in API response (out-of-band delivery bypassed)

**Files:** `backend/api/auth.py:564–578` (`resend-verification`), `:604–617` (`forgot-password`)

**Finding:** `resend-verification` returns the 6-digit code and `forgot-password` returns the raw reset token in the JSON body under `delivery.code` / `delivery.token`. Both stores (`_verification_codes`, `_reset_tokens`) are plain in-memory dictionaries (`auth.py:90–91`), single-process and cleared on restart.

**Impact:** A password-reset token is normally delivered out-of-band (email/SMS) so only the legitimate recipient can use it. Returning it directly through the API means anyone able to invoke `forgot-password` for an address obtains the token immediately and can reset the account's password. In-memory storage also means tokens are lost on restart and cannot survive multi-process deployments.

**Recommendation:** Do not return raw tokens/codes in the API response. Trigger an out-of-band delivery (email via SMTP/SendGrid/SES, SMS) and return only `{"accepted": true}` or `{"sent": true}`. Persist codes/tokens in the database (or Redis with TTL) rather than in-memory dicts, add per-email attempt tracking with lockout, and expire codes after a short window.

---

### F-02 — Medium — Single-document upload bypasses explicit upload validation

**File:** `backend/api/documents.py:375–413` (`upload_document`)

**Finding:** `upload_document` calls `store_upload(file)` directly (`:391`) without calling `validate_upload_file(file)`. The batch endpoint (`upload_document_batch`, `:463`) and avatar endpoint (`upload_avatar`, `auth.py:730`) both invoke `validate_upload_file`. It is unclear whether `store_upload` repeats validation internally (not reviewed in full).

**Impact:** If `store_upload` does not independently validate file type, MIME, magic signature, and size, an attacker could upload arbitrary file types (e.g., scripts, large bombs) to case storage. While documents are not directly served by a generic endpoint, stored files could be reached through other processing paths or if a static/serve route is added later.

**Recommendation:** Call `validate_upload_file(file)` in `upload_document` before `store_upload`, matching the batch/avatar pattern, or confirm `store_upload` performs equivalent validation and document it.

---

### F-03 — Medium — No per-account lockout or failed-attempt tracking

**Files:** `backend/api/auth.py:170–227` (`login`), `:482–538` (`verify-email`), `backend/core/rate_limit.py`

**Finding:** Login is rate-limited only coarsely at `5/minute` per remote IP. There is no per-account failed-attempt counter, no progressive delay, and no lockout. `verify-email` checks a code with no per-email failure tracking, so a 6-digit code can be brute-forced subject only to the endpoint rate limit.

**Impact:** Credential-stuffing / brute-force against a known email is feasible, particularly from distributed IP pools that bypass a per-IP limit. Verification codes (6 digits, 10^6 space) are guessable at scale if the endpoint is not additionally protected per recipient.

**Recommendation:** Add per-account (email) failed-attempt tracking with lockout after N failures (e.g., 5), a cooldown, and CAPTCHA or MFA step-up. Track verification-code failures per email/address and invalidate after repeated misses.

---

### F-04 — Medium — `cookie_secure` defaults to `False`

**File:** `backend/core/config.py:74`, guard at `:104–117`

**Finding:** `cookie_secure` defaults to `False`; the refresh-token and CSRF cookies inherit this. A startup validator raises only when `ENVIRONMENT=production`, but the default environment is `development` and nothing prevents a misconfigured production deploy from running with insecure cookies.

**Impact:** If production is deployed without `COOKIE_SECURE=true` and `ENVIRONMENT=production` is not set (or the guard is bypassed), refresh and CSRF cookies may be transmitted over cleartext HTTP and intercepted.

**Recommendation:** Default `cookie_secure` to `True` with an explicit, clearly-named development-only override (e.g., `COOKIE_SECURE=false` only allowed when `ENVIRONMENT=development`), and keep the startup hard-fail for production. Set `cookie_samesite="strict"` or `"lax"` deliberately per cookie purpose.

---

### F-05 — Low — Verification/reset state held in memory only

**File:** `backend/api/auth.py:90–91` (`_verification_codes`, `_reset_tokens`)

**Finding:** Token stores are module-level dicts. They do not survive restarts and are not shared across workers/processes.

**Impact:** Tokens are lost on redeploy; multi-worker deployments (e.g., gunicorn with multiple workers) would have inconsistent state.

**Recommendation:** Persist to Redis (already in the stack) with TTL, or to the PostgreSQL `PhoneVerification`-style table pattern already used elsewhere.

---

### F-06 — Low — JWT settings captured at import time

**File:** `backend/core/jwt_service.py:10` (`settings = get_settings()` at module load)

**Finding:** `settings` is bound once when the module is imported. If configuration is reloaded or overridden at runtime, the JWT service continues using the original values.

**Impact:** Minimal in a single-deploy process, but inconsistent with dynamic config patterns and surprising if settings are ever patched in tests or hot-reloaded.

**Recommendation:** Call `get_settings()` lazily inside `create_access_token` / `decode_access_token`.

---

### F-07 — Low — Rate limit keyed only by remote address

**File:** `backend/core/rate_limit.py:6` (`key_func=get_remote_address`)

**Finding:** SlowAPI limiter uses `get_remote_address`. Behind a reverse proxy/load balancer, all clients may share one IP.

**Impact:** Rate limits can be bypassed by anyone behind the same NAT/proxy, and one abusive user can exhaust the limit for all users behind the same gateway.

**Recommendation:** Use `X-Forwarded-For` (trusted proxies only) or an authenticated-user key where a session/identity exists, with proxy-trust configuration.

---

### F-08 — Low — Weak Neo4j defaults

**File:** `backend/core/config.py:118–122`; `backend/.env.example:32–35`

**Finding:** `neo4j_password` defaults to `""` (empty); `.env.example` shows `NEO4J_PASSWORD=` blank and a cloud Neo4j URI.

**Impact:** If Neo4j is exposed without the password set, the graph database is accessible without authentication.

**Recommendation:** Require a non-empty Neo4j password via a validator (analogous to `validate_database_url`), and do not commit real cloud credentials to `.env.example`.

---

### F-09 — Low — Code quality: unreachable / dead code

**Files:** `backend/core/config.py:157–166` (module-level assignments after `return` in `get_settings`); `backend/api/documents.py:163–203` (`_canonical_document_payload` returns `{}` at `:168`, followed by dead code at `:186–203`)

**Finding:** `get_settings()` returns at `:155`, yet `:157–166` declare `claude_api_key` / `claude_model` at module level (unused, unrelated to the `Settings` class). `_canonical_document_payload` has an early `return {}` at `:168`, making `:186–203` unreachable.

**Impact:** Maintenance confusion; dead code may drift from reality and mislead future editors. Low functional risk.

**Recommendation:** Remove the unreachable blocks.

---

### F-10 — Info — No global standardized error handler / request tracing

**Files:** `backend/main.py`; `backend/api/auth.py`, `backend/api/documents.py`

**Finding:** Errors are handled per-endpoint with ad-hoc `try/except` blocks returning generic 500s. There is no global exception handler shaping error responses, no request-id middleware, and no structured (JSON) logging configured — `logging.getLogger(__name__)` only.

**Impact:** Harder to debug production incidents, correlate logs across services, and present consistent error contracts to clients.

**Recommendation:** Add a global exception handler for unhandled errors, a request-ID middleware, and JSON-structured logging (e.g., `structlog` or `python-json-logger`) keyed by environment.

---

### (Resolved from prior audit) — F-R1 Resolved — Backend test contract & setup

Prior findings F-06/F-07 (courtroom response shape; conftest database URL + multipart handling) are marked resolved in `docs/AUDIT-REPORT.md`; the full backend suite (363 tests) passes.

---

## 6. Validation performed

| Check | Result | Evidence |
|---|---|---|
| Source inspection of auth, documents, config, security core | Complete | Files listed in §3 |
| `python -m compileall -q backend` | Passed | `docs/AUDIT-REPORT.md` |
| `python -m pytest -q` (isolated PostgreSQL, current Alembic) | 363 passed | `docs/AUDIT-REPORT.md` |
| Penetration test / dynamic scan | Not performed | Out of scope (§2) |
| Dependency vulnerability scan (`safety`/`pip-audit`) | Not performed | Out of scope (§2) |
| Deployed infrastructure review | Not performed | Out of scope (§2) |

---

## 7. Remediation roadmap (suggested priority)

| Priority | Finding | Effort |
|---|---|---|
| 1 | F-01 — Remove token leakage from reset/verify responses; out-of-band delivery + persistent store | Medium |
| 2 | F-02 — Add `validate_upload_file` to single-document upload | Low |
| 3 | F-03 — Per-account lockout + verification failure tracking | Medium |
| 4 | F-04 — Default `cookie_secure=True`; dev-only override | Low |
| 5 | F-05 — Move codes/tokens to Redis/DB | Low |
| 6 | F-06 — Lazy `get_settings()` in JWT service | Low |
| 7 | F-07 — Trusted-proxy rate-limit key | Low |
| 8 | F-08 — Require non-empty Neo4j password | Low |
| 9 | F-09 — Remove dead code | Low |
| 10 | F-10 — Global error handler, request ID, structured logging | Medium |

---

## 8. Scope limitations

- This is a static source-code review and local validation; it is not a penetration test and does not assess live infrastructure, TLS termination, network segmentation, browser behavior, or third-party dependency advisories.
- The deployment environment (whether production sets `COOKIE_SECURE`, uses a reverse proxy, runs multiple workers) was not inspected.
- ML/inference provider runtime behavior was not tested.
- `.env` (actual secrets) was not reviewed for committed credentials beyond `.env.example`.

---

## Appendix A — Key file references

- `backend/main.py` — app factory, lifespan, CORS, rate-limit middleware, router mounts
- `backend/core/config.py` — settings, production cookie guard, DB URL validator
- `backend/core/csrf.py` — CSRF token generation/validation
- `backend/core/dependencies.py` — `get_current_user`, bearer extraction
- `backend/core/security.py` — Argon2 password hashing (`pwdlib`)
- `backend/core/jwt_service.py` — JWT encode/decode, `type` claim enforcement
- `backend/core/rate_limit.py` — SlowAPI limiter (IP-keyed)
- `backend/core/case_permission.py` — owner / CaseAccess role gate
- `backend/api/auth.py` — register/login/firebase-login/refresh/logout/verify/reset/avatar
- `backend/api/documents.py` — document CRUD, upload, process, classify, precedents
- `backend/documents/validator.py` — upload validation (extension, MIME, signature, PIL, size)
- `backend/database/` — SQLAlchemy models + Alembic migrations
- `tests/test_security.py` — password, JWT, refresh, CSRF, case-access unit tests
- `docs/AUDIT-REPORT.md` — prior combined backend/frontend audit (2026-10-25)
- `docs/architecture_audit.md` — architecture overview
