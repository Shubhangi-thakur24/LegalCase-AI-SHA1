"""Firebase Admin SDK initialization and ID token verification."""

import os
import threading

import firebase_admin
from firebase_admin import auth, credentials

from backend.core.config import get_settings

_app: firebase_admin.App | None = None
_app_lock = threading.Lock()


def initialize_firebase_admin() -> None:
    """Initialize the Firebase Admin SDK once per process."""
    global _app

    if _app is not None:
        return

    with _app_lock:
        if _app is not None:
            return

        settings = get_settings()
        creds_path = getattr(settings, "firebase_admin_credentials_path", None) or ""
        project_id = (
            getattr(settings, "firebase_admin_project_id", None)
            or getattr(settings, "firebase_project_id", None)
            or ""
        ).strip()
        client_email = (getattr(settings, "firebase_client_email", None) or "").strip()
        private_key = (getattr(settings, "firebase_private_key", None) or "").strip()

        if creds_path and os.path.exists(creds_path):
            # Server-side service account credentials (never in frontend).
            cred = credentials.Certificate(creds_path)
            options = {"projectId": project_id} if project_id else None
            _app = firebase_admin.initialize_app(cred, options)
        elif client_email and private_key and project_id:
            normalized_key = private_key.replace("\\n", "\n")
            cred = credentials.Certificate({
                "type": "service_account",
                "project_id": project_id,
                "client_email": client_email,
                "private_key": normalized_key,
                "token_uri": "https://oauth2.googleapis.com/token",
            })
            _app = firebase_admin.initialize_app(cred, {"projectId": project_id})
        else:
            gac = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
            # In testing or development without explicit credentials, don't block on metadata server timeout
            if not gac and str(getattr(settings, "environment", "")).lower() in {"testing", "development"}:
                _app = None
                return

            try:
                options = {"projectId": project_id} if project_id else None
                candidate_app = firebase_admin.initialize_app(options=options)
                # Verify that default credentials actually exist (e.g. ADC)
                candidate_app.credential.get_credential()
                _app = candidate_app
            except Exception:
                _app = None


def get_firebase_app() -> firebase_admin.App:
    """Return the initialized Firebase App, initializing if needed."""
    if _app is None:
        initialize_firebase_admin()
    if _app is None:
        raise RuntimeError("Firebase Admin SDK is not initialized (no credentials available)")
    return _app


def _verify_firebase_claims(id_token: str) -> dict:
    """Verify a Firebase ID token against the configured project and return claims."""
    settings = get_settings()
    expected_project = (
        getattr(settings, "firebase_admin_project_id", None)
        or getattr(settings, "firebase_project_id", None)
        or ""
    ).strip()
    if not expected_project:
        raise ValueError("Firebase project ID is not configured")

    creds_path = getattr(settings, "firebase_admin_credentials_path", None)
    has_service_account = isinstance(creds_path, str) and bool(creds_path) and os.path.exists(creds_path)

    app = None
    try:
        app = get_firebase_app()
    except Exception:
        app = None

    decoded = None
    if app is not None:
        try:
            decoded = auth.verify_id_token(
                id_token,
                app=app,
                check_revoked=has_service_account,
                clock_skew_seconds=60,
            )
        except Exception as exc:
            raise ValueError(f"Invalid Firebase ID token: {exc}") from exc
    else:
        # Fall back to Google public certificate verification ONLY when Admin SDK
        # initialization itself failed (e.g. missing ADC/service account).
        try:
            from google.oauth2 import id_token as google_id_token
            from google.auth.transport import requests as google_requests

            req = google_requests.Request()
            decoded = google_id_token.verify_firebase_token(
                id_token,
                req,
                audience=expected_project,
                clock_skew_in_seconds=60,
            )
        except Exception as exc:
            raise ValueError(f"Invalid Firebase ID token: {exc}") from exc

    if not isinstance(decoded, dict):
        raise ValueError("Invalid Firebase ID token payload")

    if decoded.get("aud") != expected_project:
        raise ValueError("Firebase ID token audience does not match project")

    expected_issuer = f"https://securetoken.google.com/{expected_project}"
    issuer = decoded.get("iss")
    if issuer is not None and issuer != expected_issuer:
        raise ValueError("Firebase ID token issuer does not match project")

    return decoded


def verify_firebase_id_token(id_token: str) -> dict:
    """Verify a Firebase ID token and return the normalized identity claims."""
    decoded = _verify_firebase_claims(id_token)

    # Derive identity from Firebase only -- never trust client-supplied values.
    uid = decoded.get("uid") or decoded.get("user_id") or decoded.get("sub")
    if not uid:
        raise ValueError("Firebase ID token missing subject UID")

    return {
        "firebase_uid": uid,
        "email": decoded.get("email"),
        "email_verified": decoded.get("email_verified", False),
        "name": decoded.get("name") or decoded.get("display_name"),
        "provider": decoded.get("firebase", {}).get("sign_in_provider", "unknown"),
    }


def verify_firebase_phone_token(id_token: str) -> str:
    """Verify a Firebase ID token from phone auth and return the phone number."""
    decoded = _verify_firebase_claims(id_token)

    phone = decoded.get("phone_number")
    if not phone:
        raise ValueError("Firebase ID token missing phone number")
    return phone
