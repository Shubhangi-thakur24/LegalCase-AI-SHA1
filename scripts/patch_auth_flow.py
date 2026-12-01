import re
from pathlib import Path

# 1. frontend/vite.config.ts
vite_path = Path("frontend/vite.config.ts")
vite_content = vite_path.read_text(encoding="utf-8")
vite_content = vite_content.replace(
    '"Cross-Origin-Opener-Policy": "same-origin-allow-popups"',
    '"Cross-Origin-Opener-Policy": "unsafe-none"'
)
vite_path.write_text(vite_content, encoding="utf-8")
print("1. Updated frontend/vite.config.ts with COOP unsafe-none")

# 2. backend/schemas/auth.py
schema_path = Path("backend/schemas/auth.py")
schema_content = schema_path.read_text(encoding="utf-8")
if "mode: str | None" not in schema_content:
    schema_content = schema_content.replace(
        'firebase_id_token: str | None = Field(default=None, description="Alias for id_token")',
        'firebase_id_token: str | None = Field(default=None, description="Alias for id_token")\n    mode: str | None = Field(default=None, description="Auth mode: login or register")'
    )
    schema_path.write_text(schema_content, encoding="utf-8")
print("2. Updated backend/schemas/auth.py with mode field")

# 3. backend/api/auth.py
auth_path = Path("backend/api/auth.py")
auth_content = auth_path.read_text(encoding="utf-8")

# In login(): check if user exists first and return 404 if not found
login_target = """    user = await db.scalar(
        select(User).where(User.email == email)
    )

    if user is None or not verify_password(
        payload.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )"""

login_replacement = """    user = await db.scalar(
        select(User).where(User.email == email)
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "account_not_found",
                "message": f"No account found with this email ({email}). Please register first.",
                "email": email,
            },
        )

    if not verify_password(
        payload.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect password. Please try again.",
            headers={"WWW-Authenticate": "Bearer"},
        )"""

if login_target in auth_content:
    auth_content = auth_content.replace(login_target, login_replacement)

# In firebase_login(): check mode (login vs register)
fb_login_target = """    firebase_uid = claims["firebase_uid"]
    email = str((claims.get("email") or "")).lower()
    if not email:
        email = f"{firebase_uid}@firebase.auth"
    display_name = claims.get("name") or (email.split("@")[0] if email else "User")
    email_verified = bool(claims.get("email_verified", False))

    # 1. Existing Firebase-linked user -> login
    user = await db.scalar(
        select(User).where(User.firebase_uid == firebase_uid)
    )"""

fb_login_replacement = """    firebase_uid = claims["firebase_uid"]
    email = str((claims.get("email") or "")).lower()
    if not email:
        email = f"{firebase_uid}@firebase.auth"
    display_name = claims.get("name") or (email.split("@")[0] if email else "User")
    email_verified = bool(claims.get("email_verified", False))

    mode = (payload.mode or "").strip().lower()

    # Check if user exists by firebase_uid or email
    user = await db.scalar(
        select(User).where(User.firebase_uid == firebase_uid)
    )
    if user is None and email:
        user = await db.scalar(
            select(User).where(User.email == email)
        )

    # If login mode requested and account does not exist -> return 404
    if mode == "login" and user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "code": "account_not_found",
                "message": f"No account found for {email}. Please register first.",
                "email": email,
                "full_name": display_name,
            },
        )

    # If register mode requested and account already exists -> return 409
    if mode == "register" and user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "email_already_registered",
                "message": f"This email ({email}) is already registered. Please sign in instead.",
                "email": email,
            },
        )"""

if fb_login_target in auth_content:
    auth_content = auth_content.replace(fb_login_target, fb_login_replacement)

auth_path.write_text(auth_content, encoding="utf-8")
print("3. Updated backend/api/auth.py with email exist/not-exist validation")

# 4. frontend/src/types/auth.ts
types_path = Path("frontend/src/types/auth.ts")
types_content = types_path.read_text(encoding="utf-8")
if '"account_not_found"' not in types_content:
    types_content = types_content.replace(
        '  | "invalid_credentials"',
        '  | "invalid_credentials"\n  | "account_not_found"'
    )
    types_path.write_text(types_content, encoding="utf-8")
print("4. Updated frontend/src/types/auth.ts with account_not_found code")

# 5. frontend/src/services/apiClient.ts
client_path = Path("frontend/src/services/apiClient.ts")
client_content = client_path.read_text(encoding="utf-8")
client_content = client_content.replace(
    '  if (status === 404) return "not_found";',
    '  if (status === 404) return "account_not_found";\n  if (status === 409) return "email_already_registered";'
)
client_path.write_text(client_content, encoding="utf-8")
print("5. Updated frontend/src/services/apiClient.ts with 404/409 codes")

# 6. frontend/src/hooks/useAuth.tsx
hook_path = Path("frontend/src/hooks/useAuth.tsx")
hook_content = hook_path.read_text(encoding="utf-8")

# In toAuthError:
hook_content = hook_content.replace(
    'error.status === 401\n        ? "invalid_credentials"',
    'error.status === 401\n        ? "invalid_credentials"\n        : error.status === 404\n          ? "account_not_found"\n        : error.status === 409\n          ? "email_already_registered"'
)

# In AuthContextValue:
hook_content = hook_content.replace(
    'signInWithProvider: (provider: "google" | "apple") => Promise<AuthUser>;',
    'signInWithProvider: (provider: "google" | "apple", options?: { mode?: "login" | "register" }) => Promise<AuthUser>;'
)

# In signInWithProvider implementation:
old_sig = 'const signInWithProvider = useCallback(async (provider: "google" | "apple"): Promise<AuthUser> => {'
new_sig = 'const signInWithProvider = useCallback(async (provider: "google" | "apple", options?: { mode?: "login" | "register" }): Promise<AuthUser> => {'
hook_content = hook_content.replace(old_sig, new_sig)

old_body = 'body: { id_token: idToken, firebase_id_token: idToken },'
new_body = 'body: { id_token: idToken, firebase_id_token: idToken, mode: options?.mode },'
hook_content = hook_content.replace(old_body, new_body)

hook_path.write_text(hook_content, encoding="utf-8")
print("6. Updated frontend/src/hooks/useAuth.tsx")

