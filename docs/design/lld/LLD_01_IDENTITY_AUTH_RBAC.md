# LLD-01: Identity, Authentication, CSRF & RBAC Engine

**Maps to Audit Findings:** `M1-01..M1-18`, `M2-01`, `M2-16`, `M3-02`, `M9-04`, `M9-05`

---

## 1. Security Invariants

1. **Public Registration Never Accepts Roles:** `RegisterRequest` forbids `role` (`extra="forbid"`); server unconditionally sets `User.role = "USER"`. Admin promotion occurs only via DB migration/CLI or superadmin-only internal endpoints.
2. **Zero Out-of-Band Token Leakage:** Verification codes/tokens and password-reset tokens are **never** returned in HTTP responses unless `environment == "development"` **and** explicit `auth_preview_delivery_enabled == True` (default `False`). All endpoints return uniform responses on `/forgot-password` and `/resend-verification` and uniform `401` on `/login` to eliminate account enumeration.
3. **Verified Identity Linking Only:** `firebase-login` looks up solely by `firebase_uid` first. Email-based linking to an existing local `User` runs **only** when `claims["email_verified"] is True` and `user.firebase_uid is None`.
4. **Fail-Closed Firebase Verification:** `FIREBASE_ADMIN_PROJECT_ID` is mandatory; fallback `google_id_token.verify_firebase_token` runs only when Admin SDK initialization failed (never on `RevokedIdTokenError` / `ExpiredIdTokenError` / `InvalidIdTokenError`), and `verify_oauth2_token` is separated from Firebase UID auth.
5. **Distributed Replay & Brute-Force State in Redis:** Replaces process-local globals in `backend/core/auth_tokens.py`.

---

## 2. Redis Key Schema (Auth & Rate Limiting)

| Purpose | Key Pattern | Value / Type | TTL | Atomic Operation |
|---|---|---|---|---|
| Email Verification OTP | `auth:verify:code:{user_id}` | JSON `{hash, attempts}` | `900s` (15m) | `GET` / Lua `INCR` attempts (lock at 10; do **not** reset attempts across frequent resends—apply resend cooldown `auth:verify:cooldown:{user_id}` = `60s`) |
| Consumed Verify/Reset JTI | `auth:jti:used:{sha256(jti)}` | `"1"` | Remaining JWT `exp - now` | `SET key "1" EX ttl NX` (returns `None` on replay -> reject `400/401`) |
| SlowAPI Rate Limits | `ratelimit:{route}:{ip_or_user}` | Counter | Window | Redis backend (`storage_uri=settings.redis_url`) |

---

## 3. Authentication & Refresh Sequence

```mermaid
sequenceDiagram
    participant SPA as "React SPA (Origin /)"
    participant Proxy as "Same-Origin Proxy"
    participant API as "FastAPI /api/v1/auth"
    participant Redis as "Redis 7"
    participant PG as "PostgreSQL"

    SPA->>Proxy: "POST /api/v1/auth/login (email, password)"
    Proxy->>API: "Forward + Origin"
    API->>PG: "SELECT user WHERE email=?"
    API->>API: "Argon2id verify (dummy hash if user missing)"
    API->>PG: "INSERT refresh_sessions (sha256(token), family_id)"
    API-->>SPA: "200 {access_token, user} + Set-Cookie: refresh_token (HttpOnly, Path=/api/v1/auth) + csrf_token (Path=/)"

    Note over SPA,API: "Silent Refresh Flow (on 401)"
    SPA->>SPA: "Read csrf_token from document.cookie (Path=/)"
    SPA->>Proxy: "POST /api/v1/auth/refresh + Cookie + X-CSRF-Token"
    Proxy->>API: "Forward"
    API->>API: "validate_csrf (Origin allowlist + hmac.compare_digest)"
    API->>PG: "SELECT refresh_sessions WHERE token_hash=? FOR UPDATE"
    alt "Token already used (revoked_at IS NOT NULL)"
        API->>PG: "Revoke entire family_id + COMMIT"
        API-->>SPA: "JSONResponse 401 + clear_refresh_cookie"
    else "Valid active token"
        API->>PG: "Mark old revoked, insert rotated token + COMMIT"
        API-->>SPA: "200 {access_token} + rotated cookies"
    end
```

---

## 4. Unified RBAC & Case Permission Matrix

| Layer | Canonical Values | Normalization Rule | Enforcement Point |
|---|---|---|---|
| **Global Account Role (`User.role`)** | `"USER"`, `"ADMIN"`, `"SUPERADMIN"` | Backend stores uppercase; Frontend `toAuthUser()` maps `"ADMIN"`/`"SUPERADMIN"` → `"admin"`, `"USER"` → `"member"`. | `require_admin()` dependency (`(user.role or "").upper() in {"ADMIN", "SUPERADMIN"}`) on `/qa/*` and `/legal-sources/*/settings`. |
| **Case Role (`CaseAccess.access_role`)** | `"VIEWER"`, `"EDITOR"` (plus `Case.owner_id == user.id`) | `case_permission.py` normalizes `(access.access_role or "").upper()`. | `get_authorized_case(case_id, user, db, allowed_roles=...)` mandatory on **all** case-scoped endpoints (including `GET /knowledge-graph/cases/{case_id}`, `/kg/build/*`, `/cases/{id}/search`, `/cases/{id}/analysis`). |

### Endpoint Role Enforcement Rules
- **Read-only (`{"VIEWER", "EDITOR"}`):** `GET /cases/{id}`, `GET /documents`, `POST /cases/{id}/chat`, `POST /cases/{id}/search`, `GET /cases/{id}/analysis`, `GET /cases/{id}/similar`, `GET /knowledge-graph/cases/{id}`.
- **Mutating (`{"EDITOR"}` only):** `PATCH/DELETE /cases/{id}`, `POST /documents`, `POST /documents/{id}/process`, `POST /cases/{id}/analysis`, `POST /knowledge-graph/build/*`, `POST /legal-sources/*/import`, `POST /courtroom/*`.

---

## 5. Cookie, CSRF & Avatar Storage Spec

- **CSRF Cookie:** `key="csrf_token"`, `httponly=False`, `path="/"`, `samesite=settings.cookie_samesite`, `secure=settings.cookie_secure`.
- **Refresh Cookie:** `key=settings.cookie_name`, `httponly=True`, `path="/api/v1/auth"`, `samesite=settings.cookie_samesite`, `secure=settings.cookie_secure`.
- **On Refresh Error:** Return `JSONResponse(status_code=401, content=...)` with `clear_refresh_cookie(response)` applied directly to the returned `JSONResponse` (never mutate injected `Response` before raising `HTTPException`).
- **Avatars Isolation:**
  - Save avatars to `STORAGE_DIR / "avatars" / f"{uuid4().hex}{ext}"`.
  - `GET /api/v1/auth/avatars/{filename}` requires `Depends(get_current_user)` (or serves via dedicated public avatar bucket/prefix containing **only** `.png`/`.jpg`/`.jpeg` files, never `STORAGE_DIR` root).
  - Return servable relative path `/api/v1/auth/avatars/{filename}` in `UserResponse.avatar_url` and delete replaced avatar files after DB commit.

---

## 6. Startup Configuration Validation (`backend/core/config.py`)

```python
@model_validator(mode="after")
def validate_production_security(self) -> "Settings":
    env = self.environment.strip().lower()
    if self.cookie_samesite.lower() == "none" and not self.cookie_secure:
        raise ValueError("COOKIE_SAMESITE=none requires COOKIE_SECURE=true")
    if self.jwt_algorithm not in {"HS256", "HS384", "HS512"}:
        raise ValueError("Unsupported JWT algorithm")
    if env == "production":
        if not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true in production")
        if len(self.jwt_secret_key) < 32:
            raise ValueError("JWT_SECRET_KEY must be >= 32 chars in production")
        if "*" in [o.strip() for o in self.cors_origins.split(",")]:
            raise ValueError("CORS_ORIGINS cannot contain '*' in production")
        if not self.firebase_admin_project_id:
            raise ValueError("FIREBASE_ADMIN_PROJECT_ID must be set in production")
    return self
```

