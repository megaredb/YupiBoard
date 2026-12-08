import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from app.core.exceptions import ForbiddenException, NotFoundException
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.moderation.models import AuditActionType, UserViolation
from app.modules.moderation.repository import (
    AuditLogRepository,
    UserViolationRepository,
)
from app.modules.moderation.schemas import (
    AdminUserViolationRead,
    UserViolationHistoryItem,
    UserViolationHistoryPage,
)
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.push_copy import PushCopy
from app.modules.notifications.schemas import NotificationCreate
from app.modules.notifications.service import NotificationService
from app.modules.users.enums import UserStatus
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

VIOLATION_WINDOW = timedelta(days=30)
AUTO_BAN_DURATION = timedelta(days=30)
AUTO_BAN_THRESHOLD = 3


class UserViolationService:
    def __init__(
        self,
        user_repo: UserRepository,
        violation_repo: UserViolationRepository,
        audit_repo: AuditLogRepository,
        notification_service: NotificationService,
        token_repo: RefreshTokenRepository | None = None,
    ) -> None:
        self.user_repo = user_repo
        self.violation_repo = violation_repo
        self.audit_repo = audit_repo
        self.notification_service = notification_service
        self.token_repo = token_repo

    async def record_violation(
        self,
        user_id: uuid.UUID,
        admin: User,
        reason: str,
    ) -> tuple[UserViolation, User, int, bool]:
        user = await self.user_repo.lock_by_id(user_id)
        if user is None or user.is_deleted:
            raise NotFoundException("User not found")
        if user.is_superuser:
            raise ForbiddenException("Administrators cannot be banned")

        now = datetime.now(UTC)
        violation = await self.violation_repo.create_violation(
            user_id=user.id,
            admin_id=admin.id,
            reason=reason,
            created_at=now,
        )
        violations_in_window = await self.violation_repo.count_since(
            user.id, now - VIOLATION_WINDOW
        )
        auto_banned = False

        if violations_in_window >= AUTO_BAN_THRESHOLD and (
            user.status == UserStatus.ACTIVE or user.banned_until is not None
        ):
            banned_until = now + AUTO_BAN_DURATION
            await self.user_repo.update(
                user,
                status=UserStatus.BANNED,
                banned_until=banned_until,
            )
            if self.token_repo is not None:
                await self.token_repo.revoke_all_for_user(user.id)
            auto_banned = True
            await self.audit_repo.create_log(
                admin_id=None,
                action_type=AuditActionType.USER_AUTO_BANNED,
                target_entity="User",
                target_id=user.id,
                justification_reason=(
                    f"{violations_in_window} violations in the last 30 days"
                ),
            )

        await self.audit_repo.create_log(
            admin_id=admin.id,
            action_type=AuditActionType.USER_VIOLATION_RECORDED,
            target_entity="User",
            target_id=user.id,
            justification_reason=reason,
        )
        await self.notification_service.notify(
            NotificationCreate(
                user_id=user.id,
                notification_type=NotificationType.USER_VIOLATION_RECORDED,
                title="Account violation recorded",
                message=f"A violation was recorded on your account: {reason}",
                metadata_payload={"violation_id": str(violation.id)},
                push_copy=PushCopy(params={"reason": reason}),
            )
        )
        if auto_banned:
            formatted_until = banned_until.astimezone(UTC).strftime(
                "%d.%m.%Y %H:%M UTC"
            )
            await self.notification_service.notify(
                NotificationCreate(
                    user_id=user.id,
                    notification_type=NotificationType.ACCOUNT_TEMPORARILY_BANNED,
                    title="Account temporarily banned",
                    message=(
                        "Your account has been temporarily banned for 30 days "
                        f"until {banned_until.isoformat()}."
                    ),
                    metadata_payload={
                        "violation_id": str(violation.id),
                        "banned_until": banned_until.isoformat(),
                    },
                    push_copy=PushCopy(params={"until": formatted_until}),
                )
            )
        return violation, user, violations_in_window, auto_banned

    async def list_for_user(
        self, user_id: uuid.UUID, *, page: int = 1, limit: int = 20
    ) -> UserViolationHistoryPage:
        items, total, total_pages = await self.violation_repo.list_for_user(
            user_id, page=page, limit=limit
        )
        return UserViolationHistoryPage(
            items=[UserViolationHistoryItem.model_validate(item) for item in items],
            total=total,
            page=page,
            total_pages=total_pages,
        )

    async def list_for_admin(
        self,
        *,
        user_id: uuid.UUID | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[Sequence[AdminUserViolationRead], int, int]:
        rows, total, total_pages = await self.violation_repo.list_for_admin(
            user_id=user_id, page=page, limit=limit
        )
        items = [
            AdminUserViolationRead(
                id=violation.id,
                user_id=violation.user_id,
                user_email=email,
                admin_id=violation.admin_id,
                reason=violation.reason,
                created_at=violation.created_at,
                user_status=user_status,
                banned_until=banned_until,
            )
            for violation, email, user_status, banned_until in rows
        ]
        return items, total, total_pages

    async def unban_expired(self, at: datetime | None = None) -> int:
        now = at or datetime.now(UTC)
        users = await self.user_repo.lock_expired_auto_bans(now)
        for user in users:
            await self.user_repo.update(
                user,
                exclude_none=False,
                status=UserStatus.ACTIVE,
                banned_until=None,
            )
            await self.audit_repo.create_log(
                admin_id=None,
                action_type=AuditActionType.USER_AUTO_UNBANNED,
                target_entity="User",
                target_id=user.id,
                justification_reason="Temporary ban expired",
            )
            await self.notification_service.notify(
                NotificationCreate(
                    user_id=user.id,
                    notification_type=NotificationType.ACCOUNT_UNBANNED,
                    title="Account ban expired",
                    message="Your temporary account ban has expired. You can sign in again.",
                    push_copy=PushCopy(),
                )
            )
        return len(users)
