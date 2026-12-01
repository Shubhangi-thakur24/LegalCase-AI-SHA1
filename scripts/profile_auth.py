import time

auth_imports = [
    "from pathlib import Path",
    "from datetime import datetime, timedelta, timezone",
    "from typing import Literal, cast",
    "from urllib.parse import quote",
    "from uuid import uuid4",
    "import hashlib",
    "import secrets",
    "from fastapi import APIRouter, Depends, HTTPException, Request, Response, status, UploadFile",
    "from fastapi.responses import FileResponse, JSONResponse",
    "from fastapi.security import HTTPAuthorizationCredentials",
    "from sqlalchemy import select, update",
    "from sqlalchemy.exc import IntegrityError",
    "from sqlalchemy.ext.asyncio import AsyncSession",
    "from backend.core.config import get_settings",
    "from backend.core.dependencies import bearer, get_current_user",
    "from backend.core.email import send_password_reset_email, send_verification_email",
    "from backend.core.jwt_service import create_access_token",
    "from backend.core.rate_limit import limiter",
    "from backend.core.refresh_tokens import generate_refresh_token, hash_refresh_token, refresh_expiry",
    "from backend.core.security import hash_password, verify_password",
    "from backend.database.models import PhoneVerification, RefreshSession, User",
    "from backend.database.session import get_db",
    "from backend.documents.storage import AVATARS_DIR, store_upload",
    "from backend.documents.validator import validate_upload_file",
    "from backend.schemas.auth import LoginRequest, RegisterRequest",
    "from backend.core.firebase_admin import verify_firebase_id_token, verify_firebase_phone_token",
    "from backend.core.csrf import clear_csrf_cookie, generate_csrf_token, set_csrf_cookie, validate_csrf",
    "from backend.core.auth_tokens import create_password_reset_token, create_verification_token",
]

for stmt in auth_imports:
    t0 = time.time()
    exec(stmt)
    dt = time.time() - t0
    if dt > 0.1:
        print(f"SLOW: {stmt} ({dt:.2f}s)", flush=True)
    else:
        print(f"FAST: {stmt} ({dt:.3f}s)", flush=True)

print("Now importing backend.api.auth itself...", flush=True)
t0 = time.time()
import backend.api.auth
print(f"backend.api.auth imported in {time.time()-t0:.2f}s", flush=True)
