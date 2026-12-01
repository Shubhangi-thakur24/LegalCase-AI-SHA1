# LegalCase AI  Firebase Integration Audit Report

**Date:** 2026-10-26  
**Scope:** Firebase client SDK, Firebase Admin SDK, frontend auth providers, backend auth routes, environment configuration, database schema.  
**Status:** Read-only audit  no files modified during this phase.

---

## 1. Firebase Client SDK (Frontend)

### 1.1 Files
| File | Purpose |
|------|---------|
| `frontend/src/services/firebase.ts` | Firebase app init, Google/Apple providers, `signInWithPopup`, phone OTP, redirect result |
| `frontend/src/services/firebaseAuth.ts` | Alternative Firebase wrapper with error classification (`classifyError`), `signInWithFirebase` returning ID token |
| `frontend/src/hooks/useAuth.tsx` | Auth context, `signInWithProvider` calls Firebase then `/api/v1/auth/firebase-login` |

### 1.2 Configuration
- Environment variable: `VITE_FIREBASE_CONFIG` (JSON string)  documented in `.env.example`, **not present** in current `.env`
- Alternative env vars in `firebaseAuth.ts`: `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_APP_ID`, `VITE_FIREBASE_MEASUREMENT_ID`  **not present** in `.env`
- `isFirebaseConfigured()` returns `false` when no config ? Firebase auth unavailable

### 1.3 Implemented Features
- `signInWithGoogle()`  `signInWithPopup(auth, googleProvider)` ?
- `signInWithApple()`  `signInWithPopup(auth, appleProvider)` ?
- `handleFirebaseRedirect()`  `getRedirectResult(auth)` for mobile redirect flow ?
- `signInWithFirebase()` (firebaseAuth.ts)  returns `idToken`, `uid`, `email`, `displayName`, `provider` ?
- `classifyError()`  maps Firebase error codes to user-friendly messages (popup_blocked, cancelled, network_unavailable, not_configured, provider_failure) ?
- Phone OTP via `signInWithPhoneNumber` + `RecaptchaVerifier` ?
- `onFirebaseAuthStateChange()`  listener for auth state changes ?
- `signOutFirebase()` ?

### 1.4 Gaps
- **No Firebase config is set** in `.env`  `VITE_FIREBASE_CONFIG` is empty/missing
- `signInWithGoogle()` in `firebase.ts` does **not** call `getIdToken()`  returns `FirebaseUserInfo` without ID token
- `signInWithFirebase()` in `firebaseAuth.ts` **does** call `getIdToken()` but is not used by `useAuth.tsx`
- `useAuth.tsx` `signInWithProvider` uses `firebase.ts` `signInWithGoogle()` (no ID token), then separately calls `firebaseUser.getIdToken()`

---

## 2. Firebase Admin SDK (Backend)

### 2.1 File
- `backend/core/firebase_admin.py`  `initialize_firebase_admin()`, `get_firebase_app()`, `verify_firebase_id_token()`, `verify_firebase_phone_token()`

### 2.2 Configuration
- Settings: `firebase_admin_credentials_path` (str, optional), `firebase_admin_project_id` (str, optional)  **not set** in `.env`
- Initialization: service account cert file OR Application Default Credentials
- Token verification: `auth.verify_id_token()` with `check_revoked=False`, audience check against `firebase_admin_project_id`

### 2.3 Implemented Features
- `verify_firebase_id_token(id_token)`  returns `firebase_uid`, `email`, `email_verified`, `provider` ?
- Audience/project ID validation ?
- UID extraction (never trusts client-supplied UID) ?
- `verify_firebase_phone_token(id_token)`  returns phone number ?

### 2.4 Gaps
- **No credentials configured**  `firebase_admin_credentials_path` and `firebase_admin_project_id` are both None
- Admin SDK will fail at initialization without credentials or ADC environment

---

## 3. Backend Auth Routes (`backend/api/auth.py`)

### 3.1 Existing Endpoints
| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/auth/register` | POST | Email/password registration (requires password, optional phone + proof) |
| `/api/v1/auth/login` | POST | Email/password login, issues JWT + HttpOnly refresh cookie + CSRF |
| `/api/v1/auth/firebase-login` | POST | **Verifies Firebase ID token, maps `firebase_uid` to backend user, issues session**  **only works for existing users** |
| `/api/v1/auth/firebase-phone-verify` | POST | Verifies phone Firebase ID token, returns phone verification proof |
| `/api/v1/auth/refresh` | POST | Refresh token rotation (CSRF-protected) |
| `/api/v1/auth/logout` | POST | Revoke refresh session, clear cookies |
| `/api/v1/auth/me` | GET | Current user profile |

### 3.2 `firebase-login` Behavior (lines 230-295)
1. Verifies Firebase ID token via `verify_firebase_id_token()`
2. Looks up user by `User.firebase_uid == claims["firebase_uid"]`
3. **If user not found ? 409 CONFLICT** ("Firebase account is not linked to a LegalCase AI account. Please link accounts first.")
4. If user found ? issues access token + refresh cookie + CSRF cookie

### 3.3 Critical Gap
- **No auto-creation of users**  `firebase-login` rejects new Firebase users with 409
- **No account linking endpoint**  `FirebaseLinkRequest` schema exists but no `/api/v1/auth/firebase-link` route
- New Google users cannot sign up because there is no path from Firebase auth to local user creation

---

## 4. Database Schema

### 4.1 User Model (from alembic migrations)
- `id` (UUID, PK)
- `email` (String, unique, indexed)
- `password_hash` (String)  required for email/password auth
- `full_name` (String)
- `role` (String, default "USER")
- `phone` (String(20), unique, indexed, nullable)  added by migration `c3d4e5f6a7b8`
- `firebase_uid` (String(128), unique, indexed, nullable)  added by migration `4f2a8c1b3d9e5f6a7b8c9d0e1f2a3b4c`
- `avatar_url` (String(500), nullable)
- `is_active` (Boolean)

### 4.2 PhoneVerification Model
- `id` (UUID, PK)
- `phone` (String(20))
- `proof_hash` (String(128), unique)
- `firebase_uid` (String(128), nullable)
- `created_at`, `expires_at`, `consumed_at`

### 4.3 Gap
- `models.py` file **does not exist** in `backend/database/`  imports from `backend.database.models` would fail. This is a pre-existing broken condition.

---

## 5. Auth Provider Architecture

### 5.1 Modes
| Mode | Provider | Condition |
|------|----------|-----------|
| `local` | `localAuthProvider` | No `VITE_API_BASE_URL` |
| `http` | `httpAuthProvider` | `VITE_API_BASE_URL` set |
| `firebase` | `firebaseAuthProvider` | `VITE_AUTH_PROVIDER=firebase` |

### 5.2 Current `.env`
```
VITE_API_BASE_URL=http://localhost:8002/api/v1
```
- Resolves to `http` mode (Firebase provider NOT active)
- Google/Apple buttons are conditionally rendered only when `providerMode === "firebase" && firebaseAvailable`

### 5.3 Gap
- Google signup button is **hidden** in current config because `VITE_AUTH_PROVIDER` is not `firebase`

---

## 6. Frontend Auth Components

### 6.1 RegisterForm (`frontend/src/components/auth/forms/RegisterForm.tsx`)
- Already includes `SocialSignInButtons` with Google and Apple providers
- Label: "Continue with Google", "Continue with Apple" ?
- Google SVG uses official brand colors (#4285F4, #34A853, #FBBC05, #EA4335) ?
- `handleSocialSignIn` calls `signInWithProvider(provider)` from `useAuth`
- Errors from social sign-in are **swallowed** (`/* provider errors surfaced by useAuth */`)  not shown to user
- Phone verification is **mandatory** in UI (`disabled={isSubmitting || phoneStatus !== "verified"}`)

### 6.2 LoginForm (`frontend/src/components/auth/forms/LoginForm.tsx`)
- Already includes `SocialSignInButtons` with Google and Apple
- Has `socialLoading` and `socialError` state  errors are surfaced to user ?
- Better error handling than RegisterForm

### 6.3 SocialSignInButtons (`frontend/src/components/auth/SocialSignInButtons.tsx`)
- Reusable component with provider icons, loading states, disabled states
- "Or continue with" divider ?

---

## 7. Genuinely Verified vs. Configured but Unverified

| Item | Status |
|------|--------|
| Firebase client SDK installed | ? Verified (imports present) |
| Firebase Admin SDK installed | ? Verified (imports present) |
| `verify_firebase_id_token()` implemented | ? Verified (code present) |
| Firebase config in `.env` | ? **Not configured** |
| Firebase Admin credentials | ? **Not configured** |
| `firebase-login` endpoint | ? Verified (code present) but only for existing users |
| Auto-creation of Firebase users | ? **Not implemented** |
| Google signup end-to-end | ? **Not working** (no backend path for new users) |
| Phone OTP flow | ? Verified (frontend + backend endpoint present) |

---

## 8. Security Controls Preserved

| Control | Status |
|---------|--------|
| Firebase ID token signature verification | ? `auth.verify_id_token()` |
| Audience/project ID check | ? `decoded.get("aud") != expected_project` |
| No client-trusted UID | ? UID derived from decoded token only |
| HttpOnly refresh cookies | ? `set_refresh_cookie()` |
| Refresh token rotation | ? `refresh_tokens.py` |
| CSRF protection | ? `csrf.py` with origin + token validation |
| Rate limiting | ? `@limiter.limit()` on auth routes |
| Role handling | ? User.role field |
| Case-level authorization | ? `case_permission.py` |

---

## 9. Summary

Firebase is **partially implemented**  client and admin SDK code exists, but:
1. No Firebase configuration values are set in `.env`
2. No Firebase Admin credentials are configured
3. `firebase-login` only works for pre-linked users (409 for new users)
4. No backend endpoint exists for Firebase user signup/creation
5. Google signup button is hidden in current non-Firebase auth mode

**No live Firebase connection has been verified.** All Firebase-dependent features are conditional on configuration that is currently absent.


