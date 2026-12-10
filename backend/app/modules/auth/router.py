import uuid
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Query, Request, Response, status

from app.core.config import settings
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.schemas import MessageResponse
from app.core.security import decode_token
from app.modules.auth.dependencies import (
    get_auth_service,
    get_current_user_allow_outdated_terms,
    get_optional_token_from_request,
)
from app.modules.auth.schemas import (
    ActionTokenValidationResponse,
    EmailChangeConfirmRequest,
    EmailVerifyRequest,
    GoogleAuthRequest,
    LoginRequest,
    LogoutRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TermsConfigResponse,
    TokenResponse,
)
from app.modules.auth.service import AuthService
from app.modules.users.models import User
from app.modules.users.schemas import UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookies(response: Response, refresh_token: str) -> None:
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.is_production,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(
        key="refresh_token",
        path="/api/v1/auth",
        httponly=True,
        secure=settings.is_production,
        samesite=settings.COOKIE_SAMESITE,
    )


def _allowed_web_origins() -> set[str]:
    origins = {origin.rstrip("/") for origin in settings.CORS_ORIGINS if origin}
    if settings.FRONTEND_URL:
        origins.add(settings.FRONTEND_URL.rstrip("/"))
    return origins


def _extract_session_id(access_token: str | None) -> uuid.UUID | None:
    if not access_token:
        return None
    try:
        payload = decode_token(access_token, expected_type="access")
        sid = payload.get("sid")
        return uuid.UUID(sid) if isinstance(sid, str) else None
    except Exception:  # noqa: BLE001
        return None


@router.post(
    "/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED
)
async def register(
    data: RegisterRequest,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    user, access_token, refresh_token = await auth_service.register(data)
    _set_auth_cookies(response, refresh_token)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=UserRead.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    data: LoginRequest,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    user, access_token, refresh_token = await auth_service.authenticate(data)
    _set_auth_cookies(response, refresh_token)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=UserRead.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(
    request: Request,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    body_data: RefreshRequest | None = None,
    cookie_refresh_token: Annotated[str | None, Cookie(alias="refresh_token")] = None,
) -> TokenResponse:
    from_body = (
        body_data.refresh_token if body_data and body_data.refresh_token else None
    )
    if from_body is None and cookie_refresh_token is not None:
        origin = request.headers.get("origin")
        if origin and origin.rstrip("/") not in _allowed_web_origins():
            raise ForbiddenException("Invalid request origin")

    raw_token = from_body or cookie_refresh_token
    if not raw_token:
        raise UnauthorizedException("Refresh token missing")

    user, new_access_token, new_refresh_token = await auth_service.refresh_tokens(
        raw_token
    )
    _set_auth_cookies(response, new_refresh_token)
    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
        user=UserRead.model_validate(user),
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
    body_data: LogoutRequest | None = None,
    cookie_refresh_token: Annotated[str | None, Cookie(alias="refresh_token")] = None,
    access_token: Annotated[
        str | None, Depends(get_optional_token_from_request)
    ] = None,
) -> MessageResponse:
    raw_token = (
        body_data.refresh_token if body_data and body_data.refresh_token else None
    ) or cookie_refresh_token
    push_token = body_data.push_token if body_data else None
    session_id = _extract_session_id(access_token)
    await auth_service.logout(
        raw_token,
        None,
        session_id=session_id,
        push_token=push_token,
    )
    _clear_auth_cookies(response)
    return MessageResponse(message="Successfully logged out")


@router.get("/terms", response_model=TermsConfigResponse)
async def get_terms_config() -> TermsConfigResponse:
    return TermsConfigResponse(current_terms_version=settings.CURRENT_TERMS_VERSION)


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification_email(
    current_user: Annotated[User, Depends(get_current_user_allow_outdated_terms)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    await auth_service.resend_verification_email(current_user)
    return MessageResponse(message="Verification email sent")


@router.post("/google", response_model=TokenResponse)
async def google_auth(
    data: GoogleAuthRequest,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenResponse:
    user, access_token, refresh_token = await auth_service.google_authenticate(
        data.id_token, terms_version=data.terms_version
    )
    _set_auth_cookies(response, refresh_token)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=UserRead.model_validate(user),
    )


@router.post("/verify-email", response_model=UserRead)
async def verify_email(
    data: EmailVerifyRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserRead:
    user = await auth_service.verify_email(data.token)
    return UserRead.model_validate(user)


@router.post("/password-recovery", response_model=MessageResponse)
async def password_recovery(
    data: PasswordResetRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    await auth_service.request_password_reset(data.email)
    return MessageResponse(
        message="If an account with this email exists, password recovery instructions have been sent."
    )


@router.get(
    "/reset-password/validate",
    response_model=ActionTokenValidationResponse,
    summary="Check whether a password reset token is valid without consuming it",
)
async def validate_reset_password_token(
    token: Annotated[str, Query(min_length=1)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> ActionTokenValidationResponse:
    return await auth_service.validate_action_token(token, "reset_password")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    data: PasswordResetConfirmRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    await auth_service.confirm_password_reset(data.token, data.new_password)
    return MessageResponse(message="Password changed successfully")


@router.get(
    "/email-change/validate",
    response_model=ActionTokenValidationResponse,
    summary="Check whether an email change confirmation token is valid without consuming it",
)
async def validate_email_change_token(
    token: Annotated[str, Query(min_length=1)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> ActionTokenValidationResponse:
    return await auth_service.validate_action_token(token, "change_email")


@router.post(
    "/confirm-email-change",
    response_model=UserRead,
    summary="Confirm email change using the token sent to the new email address",
)
async def confirm_email_change(
    data: EmailChangeConfirmRequest,
    response: Response,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserRead:
    user = await auth_service.confirm_email_change(data.token)
    _clear_auth_cookies(response)
    return UserRead.model_validate(user)
