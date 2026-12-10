from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.modules.users.schemas import UserRead


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    first_name: str | None = Field(default=None, max_length=50)
    last_name: str | None = Field(default=None, max_length=50)
    terms_version: str | None = Field(default=None, max_length=20)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str | None = None
    token_type: str = "bearer"
    user: UserRead


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class LogoutRequest(RefreshRequest):
    push_token: str | None = None


class TermsConfigResponse(BaseModel):
    current_terms_version: str


class GoogleAuthRequest(BaseModel):
    id_token: str
    terms_version: str | None = Field(default=None, max_length=20)


class EmailVerifyRequest(BaseModel):
    token: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class EmailChangeConfirmRequest(BaseModel):
    token: str


TokenValidationReason = Literal["valid", "expired", "used", "invalid"]


class ActionTokenValidationResponse(BaseModel):
    valid: bool
    reason: TokenValidationReason
