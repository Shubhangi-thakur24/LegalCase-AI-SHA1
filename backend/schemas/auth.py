from datetime import datetime
from typing import Any, Literal
from uuid import UUID
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from backend.core.security import is_strong_password


class FirebaseLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id_token: str | None = Field(default=None, max_length=4096, description="Firebase ID token from client provider sign-in")
    firebase_id_token: str | None = Field(default=None, max_length=4096, description="Alias for id_token")
    mode: str | None = Field(default=None, max_length=20, pattern=r"^(login|register)$", description="Auth mode: login or register")

    @model_validator(mode="before")
    @classmethod
    def _harmonize_tokens(cls, data: Any) -> Any:
        if isinstance(data, dict):
            token = data.get("id_token") or data.get("firebase_id_token")
            if token:
                data["id_token"] = token
                data["firebase_id_token"] = token
        return data

    @model_validator(mode="after")
    def _check_presence(self) -> "FirebaseLoginRequest":
        token = self.id_token or self.firebase_id_token
        if not token:
            raise ValueError("Firebase ID token must be provided (either as id_token or firebase_id_token)")
        self.id_token = token
        self.firebase_id_token = token
        return self


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    phone: str | None = Field(default=None, min_length=6, max_length=20)
    phone_verification_proof: str | None = Field(default=None, max_length=512)
    full_name: str | None = Field(default=None, min_length=1, max_length=255)

    @field_validator("password")
    @classmethod
    def _validate_password_strength(cls, value: str) -> str:
        if not is_strong_password(value):
            raise ValueError("Weak password. Use 10+ characters with upper/lowercase, a number, and a symbol.")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: UUID | str
    email: EmailStr
    pending_email: EmailStr | None = None
    full_name: str | None
    role: str
    phone: str | None = None
    avatar_url: str | None = None
    platform_goal: str | None = None
    professional_role: str | None = None
    role_detail: str | None = None
    linkedin_url: str | None = None
    is_verified: bool = False
    is_new_user: bool = False
    has_firebase_login: bool = False

    model_config = ConfigDict(from_attributes=True)


class RegisterResponse(UserResponse):
    access_token: str | None = None
    token_type: str = "bearer"
    expires_in: int | None = None


class TokenResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse | None = None


class RefreshResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_token: str
    token_type: str = "bearer"
    expires_in: int


class VerifyEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: str | None = Field(default=None, min_length=6, max_length=6)
    token: str | None = Field(default=None, min_length=1, max_length=512)
    email: EmailStr | None = Field(default=None)

    @model_validator(mode="after")
    def _check_credentials(self) -> "VerifyEmailRequest":
        if not self.token and not (self.code and self.email):
            raise ValueError("Either a verification token or both a 6-digit code and email must be provided.")
        return self


class ResendVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    token: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _validate_password_strength(cls, value: str) -> str:
        if not is_strong_password(value):
            raise ValueError("Weak password. Use 10+ characters with upper/lowercase, a number, and a symbol.")
        return value


class FirebaseLinkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    firebase_id_token: str = Field(min_length=1, max_length=4096)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, min_length=6, max_length=20)
    phone_verification_proof: str | None = Field(default=None, max_length=512)


class PhoneNumberRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    phone: str = Field(min_length=6, max_length=20, description="Phone number in E.164 format")

    @field_validator("phone")
    @classmethod
    def _strip_country_code(cls, value: str) -> str:
        cleaned = value.strip().lstrip("-").replace(" ", "")
        if cleaned and not cleaned[0].isdigit():
            raise ValueError("Phone numbers must start with a digit.")
        return cleaned


class OTPRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    phone: str = Field(min_length=6, max_length=20)
    email: EmailStr | None = Field(default=None, description="Optional email for account lookup / feedback")


class OTPSendDelivery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: Literal["sms", "voice", "preview"] = "preview"
    expiresAt: datetime | None = None


class OTPSendResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    accepted: bool = True
    delivery: OTPSendDelivery
    cooldownSeconds: int = 60


class PhoneOTPVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    phone: str = Field(min_length=6, max_length=20)
    otp: str = Field(min_length=4, max_length=12)
    password: str | None = Field(default=None, min_length=8, max_length=128, description="Required during first-time signup")
    email: EmailStr | None = Field(default=None, description="Provided during OTP send")


class EmailOTPRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr


class PatchProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    professional_role: str | None = Field(default=None, pattern="^(ADVOCATE|RESEARCHER|COUNSEL|INDIVIDUAL)$")
    platform_goal: str | None = Field(default=None, min_length=1, max_length=255)
    role_detail: str | None = Field(default=None, max_length=255)
    linkedin_url: str | None = Field(default=None, max_length=500)

    @field_validator("linkedin_url")
    @classmethod
    def linkedin_only(cls, value: str | None) -> str | None:
        if value and urlsplit(value if "://" in value else f"https://{value}").hostname not in {"linkedin.com", "www.linkedin.com"}:
            raise ValueError("Enter a LinkedIn profile URL.")
        return value
