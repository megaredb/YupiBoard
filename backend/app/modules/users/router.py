from typing import Annotated

from fastapi import APIRouter, Body, Depends, File, Query, Response, UploadFile, status

from app.core.config import settings
from app.core.schemas import MessageResponse
from app.core.storage import MediaService, get_media_service
from app.core.types import UUID7
from app.modules.auth.dependencies import (
    get_current_superuser,
    get_current_user,
    get_current_user_allow_outdated_terms,
    get_optional_current_user,
)
from app.modules.moderation.ban_service import BanManagementService
from app.modules.moderation.dependencies import (
    get_ban_management_service,
    get_user_violation_service,
)
from app.modules.moderation.schemas import (
    ComplaintCreate,
    ComplaintRead,
    UserViolationHistoryPage,
)
from app.modules.moderation.violation_service import UserViolationService
from app.modules.subscriptions.dependencies import get_subscription_repository
from app.modules.subscriptions.repository import SubscriptionRepository
from app.modules.users.dependencies import get_user_service
from app.modules.users.enums import UserStatus
from app.modules.users.models import User
from app.modules.users.schemas import (
    AcceptTermsRequest,
    DeleteAccountRequest,
    EmailChangeRequest,
    PasswordChangeRequest,
    UserPublicRead,
    UserRead,
    UserUpdate,
)
from app.modules.users.service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
async def get_current_user_profile(
    current_user: Annotated[User, Depends(get_current_user_allow_outdated_terms)],
) -> UserRead:
    return UserRead.model_validate(current_user)


@router.get(
    "/me/violations",
    response_model=UserViolationHistoryPage,
    summary="List the current user's violation history",
)
async def list_my_violations(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserViolationService, Depends(get_user_violation_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> UserViolationHistoryPage:
    return await service.list_for_user(current_user.id, page=page, limit=limit)


@router.post(
    "/me/complaints",
    response_model=ComplaintRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a complaint about an event organizer",
)
async def submit_complaint(
    payload: ComplaintCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[BanManagementService, Depends(get_ban_management_service)],
) -> ComplaintRead:
    complaint = await service.submit_complaint(
        event_id=payload.event_id,
        author=current_user,
        reason=payload.reason,
    )
    return ComplaintRead.model_validate(complaint)


@router.patch("/me", response_model=UserRead)
async def update_current_user_profile(
    data: UserUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserRead:
    updated = await user_service.update_profile(current_user, data)
    return UserRead.model_validate(updated)


@router.post(
    "/me/accept-terms",
    response_model=UserRead,
    summary="Record acceptance of the current Terms of Service and Privacy Policy",
)
async def accept_terms(
    data: AcceptTermsRequest,
    current_user: Annotated[User, Depends(get_current_user_allow_outdated_terms)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserRead:
    updated = await user_service.accept_terms(current_user, data.terms_version)
    return UserRead.model_validate(updated)


@router.post(
    "/me/change-password",
    response_model=MessageResponse,
    summary="Change password of current user",
)
async def change_password(
    data: PasswordChangeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> MessageResponse:
    await user_service.change_password(
        user=current_user,
        new_password=data.new_password,
        old_password=data.old_password,
    )
    return MessageResponse(message="Password successfully updated")


@router.post(
    "/me/email-change",
    response_model=MessageResponse,
    summary="Request an email address change; sends a confirmation link to the new email",
)
async def request_email_change(
    data: EmailChangeRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> MessageResponse:
    await user_service.request_email_change(
        user=current_user,
        new_email=data.new_email,
        current_password=data.current_password,
    )
    return MessageResponse(
        message="Confirmation link has been sent to your new email address."
    )


@router.post(
    "/me/avatar",
    response_model=UserRead,
    summary="Upload avatar image (max 2 MB, JPEG/PNG/WebP, converted to 512x512 WebP thumbnail)",
)
async def upload_avatar(
    file: Annotated[UploadFile, File(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
    media_service: Annotated[MediaService, Depends(get_media_service)],
) -> UserRead:
    avatar_url = await media_service.upload_avatar(file, current_user.id)
    updated = await user_service.update_profile(
        current_user, UserUpdate(avatar_url=avatar_url)
    )
    return UserRead.model_validate(updated)


@router.post(
    "/me/banner",
    response_model=UserRead,
    summary="Upload profile banner image (max 5 MB, JPEG/PNG/WebP, converted to WebP)",
)
async def upload_banner(
    file: Annotated[UploadFile, File(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
    media_service: Annotated[MediaService, Depends(get_media_service)],
) -> UserRead:
    banner_url = await media_service.upload_banner(file, current_user.id)
    updated = await user_service.update_profile(
        current_user, UserUpdate(banner_url=banner_url)
    )
    return UserRead.model_validate(updated)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_current_user(
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    user_service: Annotated[UserService, Depends(get_user_service)],
    data: Annotated[DeleteAccountRequest | None, Body()] = None,
) -> None:
    await user_service.delete(
        current_user,
        password=data.password if data else None,
        google_token=data.google_id_token if data else None,
    )
    response.delete_cookie(
        key="refresh_token",
        path="/api/v1/auth",
        httponly=True,
        secure=settings.is_production,
        samesite=settings.COOKIE_SAMESITE,
    )


@router.get(
    "",
    response_model=list[UserRead],
    dependencies=[Depends(get_current_superuser)],
)
async def list_users(
    user_service: Annotated[UserService, Depends(get_user_service)],
    skip: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[UserRead]:
    users = await user_service.list_users(skip=skip, limit=limit)
    return [UserRead.model_validate(user) for user in users]


@router.get(
    "/{user_id}",
    response_model=UserPublicRead,
)
async def get_user(
    user_id: UUID7,
    user_service: Annotated[UserService, Depends(get_user_service)],
    subscription_repo: Annotated[
        SubscriptionRepository, Depends(get_subscription_repository)
    ],
    current_user: Annotated[User | None, Depends(get_optional_current_user)] = None,
) -> UserPublicRead:
    user = await user_service.get_by_id(user_id)
    followers_count = await subscription_repo.count_followers(user.id)
    is_following = (
        await subscription_repo.exists(current_user.id, user.id)
        if current_user is not None and current_user.id != user.id
        else False
    )
    is_banned = (
        user.status == UserStatus.BANNED
        if current_user is not None and current_user.is_superuser
        else False
    )
    return UserPublicRead.model_validate(user).model_copy(
        update={
            "followers_count": followers_count,
            "is_following": is_following,
            "is_banned": is_banned,
        }
    )


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    dependencies=[Depends(get_current_superuser)],
)
async def update_user(
    user_id: UUID7,
    data: UserUpdate,
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> UserRead:
    user = await user_service.get_by_id(user_id)
    updated = await user_service.update_profile(user, data)
    return UserRead.model_validate(updated)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(get_current_superuser)],
)
async def delete_user(
    user_id: UUID7,
    user_service: Annotated[UserService, Depends(get_user_service)],
) -> None:
    user = await user_service.get_by_id(user_id)
    await user_service.delete(user, force_cancel_events=True)
