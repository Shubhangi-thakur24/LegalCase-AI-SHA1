# Firebase Authentication Setup  LegalCase AI

This document describes how to configure Firebase Authentication (Google + Apple sign-in) for the LegalCase AI frontend and FastAPI backend.

## Overview

Firebase is used as an identity provider only. The backend continues to issue its own JWT access token and httpOnly refresh cookie. The frontend exchanges a verified Firebase ID token for a backend session via POST /api/v1/auth/firebase/login.

No client-supplied identity (UID, email, provider, role) is ever trusted. The Firebase UID is mapped to a persistent backend User record via the firebase_uid column. Accounts are not auto-merged by email.

## Phase 1  Firebase Console Configuration

### Google sign-in
1. Go to Firebase Console ? Authentication ? Sign-in method ? Google.
2. Enable Google.
3. Add your authorized domains (e.g. localhost for development, your production domain).
4. Copy the Web SDK configuration snippet (apiKey, authDomain, projectId, etc.).

### Apple sign-in
1. Go to Firebase Console ? Authentication ? Sign-in method ? Apple.
2. Enable Apple.
3. Configure:
   - Apple Developer Team ID
   - Service ID
   - Key ID and private key (.p8 file from Apple Developer)
   - Return URL: https://your-domain.com/__/auth/handler (Firebase handles this)
4. Apple sign-in does not require the user to share their password; private relay email addresses are supported.

## Phase 2  Environment Variables

### Frontend (frontend/.env or Vite env)
Client-safe values only. Never place Admin SDK credentials here.

VITE_FIREBASE_API_KEY=your_firebase_api_key
VITE_FIREBASE_AUTH_DOMAIN=your-project.firebaseapp.com
VITE_FIREBASE_PROJECT_ID=your-firebase-project-id
VITE_FIREBASE_STORAGE_BUCKET=your-project.appspot.com
VITE_FIREBASE_MESSAGING_SENDER_ID=your_sender_id
VITE_FIREBASE_APP_ID=your_app_id
VITE_FIREBASE_MEASUREMENT_ID=optional_measurement_id

### Backend (.env)
Server-side credentials only. Never commit these.

# Firebase project ID (used to verify token audience)
FIREBASE_PROJECT_ID_BACKEND=your-firebase-project-id

# Path to Firebase Admin service-account JSON (or use Application Default Credentials)
FIREBASE_ADMIN_CREDENTIALS_PATH=/path/to/service-account.json
FIREBASE_ADMIN_PROJECT_ID=your-firebase-project-id

If FIREBASE_ADMIN_CREDENTIALS_PATH is not set, the backend falls back to Application Default Credentials (GCP environments).

## Phase 3  Database Migration

Alembic migration 4f2a8c1b3d9e5f6a7b8c9d0e1f2a3b4c_add_firebase_uid adds a nullable firebase_uid column (unique, indexed) to the users table.

Run:
cd backend
alembic upgrade head

No existing data is affected; firebase_uid is nullable so password-based users continue to work.

## Phase 4  Session Strategy

1. User signs in with Google or Apple via Firebase popup/redirect on the frontend.
2. Frontend obtains a Firebase ID token.
3. Frontend POSTs the ID token to POST /api/v1/auth/firebase/login.
4. Backend verifies the token with Firebase Admin SDK (signature, exp, iss, aud, project ID).
5. Backend maps firebase_uid ? User.id. If no mapping exists ? 409 (account linking required).
6. Backend issues its own JWT access token + httpOnly refresh cookie + CSRF cookie (same flow as password login).
7. Frontend stores the backend JWT and uses it for all subsequent API calls.

### Logout
- Frontend calls Firebase signOut() and backend POST /api/v1/auth/logout.
- Backend revokes the refresh session and clears httpOnly cookies.

### CSRF
- /auth/firebase/login is exempt from CSRF (it is the authentication entry point, like /auth/login).
- /auth/refresh and /auth/logout remain CSRF-protected with the existing double-submit cookie pattern.

## Phase 5  Account Linking

When a Firebase user signs in but has no firebase_uid mapping:
- Backend returns 409 with detail: "Firebase account is not linked to a LegalCase AI account. Please link accounts first."
- The frontend should prompt the user to sign in with email/password first, then link the Firebase identity.
- Accounts are not automatically merged by email address (two providers returning the same email do not create a shared account).

## Manual Testing Steps

1. Configure Firebase Console with Google and Apple providers.
2. Set VITE_FIREBASE_* environment variables and restart the frontend dev server.
3. Set FIREBASE_PROJECT_ID_BACKEND (and optionally FIREBASE_ADMIN_CREDENTIALS_PATH) and restart the backend.
4. Run alembic upgrade head to apply the migration.
5. Open the login page; Google and Apple buttons should appear.
6. Sign in with Google/Apple; verify a backend session is established (access token stored, /auth/me returns the user).
7. Verify sign-out clears both Firebase and backend sessions.

## What Was NOT Tested

- Real Google sign-in (requires Firebase Console configuration by project owner).
- Real Apple sign-in (requires Apple Developer configuration).
- Production deployment.
- Database migration against a live PostgreSQL instance (unavailable in this environment).

## Files Changed

### Backend
- backend/core/firebase_admin.py  Firebase Admin SDK initialization + ID token verification
- backend/core/config.py  Production cookie security validator (pre-existing CR-02 fix)
- backend/database/models/user.py  Added firebase_uid column
- backend/api/auth.py  Added POST /api/v1/auth/firebase/login endpoint
- backend/schemas/auth.py  Added FirebaseLoginRequest schema
- backend/alembic/versions/4f2a8c1b3d9e5f6a7b8c9d0e1f2a3b4c_add_firebase_uid.py  Migration
- tests/test_security.py  Added 4 Firebase ID token verification tests

### Frontend
- frontend/src/firebase/config.ts  Firebase client initialization
- frontend/src/firebase/auth.ts  Google/Apple sign-in helpers
- frontend/src/components/auth/forms/LoginForm.tsx  Google/Apple sign-in buttons
- frontend/src/hooks/useAuth.tsx  signInWithFirebase method
- frontend/src/services/apiClient.ts  firebaseLogin endpoint
- frontend/package.json  Added firebase dependency

### Configuration
- .env.example  Firebase placeholder variables



