import uuid
from collections.abc import Sequence

from app.modules.moderation.repository import UserViolationRepository
from app.modules.moderation.schemas import (
    AdminUserViolationRead,
    UserViolationHistoryItem,
    UserViolationHistoryPage,
)


class UserViolationService:
    def __init__(self, violation_repo: UserViolationRepository) -> None:
        self.violation_repo = violation_repo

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
