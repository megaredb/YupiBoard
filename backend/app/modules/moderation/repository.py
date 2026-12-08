import uuid
from collections.abc import Sequence
from datetime import datetime
from math import ceil

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.moderation.models import AdminAuditLog, UserViolation
from app.modules.users.enums import UserStatus
from app.modules.users.models import User


class AuditLogRepository(BaseRepository[AdminAuditLog]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(AdminAuditLog, session)

    async def create_log(
        self,
        *,
        admin_id: uuid.UUID | None,
        action_type: str,
        target_entity: str,
        target_id: uuid.UUID,
        justification_reason: str | None = None,
    ) -> AdminAuditLog:
        return await self.create(
            admin_id=admin_id,
            action_type=action_type,
            target_entity=target_entity,
            target_id=target_id,
            justification_reason=justification_reason,
        )

    async def list_logs(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        target_entity: str | None = None,
        action_type: str | None = None,
    ) -> tuple[Sequence[AdminAuditLog], int, int]:
        filters = []
        if target_entity:
            filters.append(AdminAuditLog.target_entity == target_entity)
        if action_type:
            filters.append(AdminAuditLog.action_type == action_type)

        total = int(
            await self.session.scalar(
                select(func.count()).select_from(AdminAuditLog).where(*filters)
            )
            or 0
        )
        result = await self.session.execute(
            select(AdminAuditLog)
            .where(*filters)
            .order_by(AdminAuditLog.executed_at.desc(), AdminAuditLog.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        total_pages = ceil(total / limit) if total else 1
        return result.scalars().all(), total, total_pages


class UserViolationRepository(BaseRepository[UserViolation]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(UserViolation, session)

    async def create_violation(
        self,
        *,
        user_id: uuid.UUID,
        admin_id: uuid.UUID,
        reason: str,
        created_at: datetime,
    ) -> UserViolation:
        return await self.create(
            user_id=user_id,
            admin_id=admin_id,
            reason=reason,
            created_at=created_at,
        )

    async def count_since(self, user_id: uuid.UUID, since: datetime) -> int:
        result = await self.session.scalar(
            select(func.count())
            .select_from(UserViolation)
            .where(
                UserViolation.user_id == user_id,
                UserViolation.created_at >= since,
            )
        )
        return int(result or 0)

    async def list_for_user(
        self, user_id: uuid.UUID, *, page: int = 1, limit: int = 20
    ) -> tuple[Sequence[UserViolation], int, int]:
        filters = [UserViolation.user_id == user_id]
        total = int(
            await self.session.scalar(
                select(func.count())
                .select_from(UserViolation)
                .where(*filters)
            )
            or 0
        )
        result = await self.session.execute(
            select(UserViolation)
            .where(*filters)
            .order_by(UserViolation.created_at.desc(), UserViolation.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        return result.scalars().all(), total, ceil(total / limit) if total else 1

    async def list_for_admin(
        self,
        *,
        user_id: uuid.UUID | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[Sequence[tuple[UserViolation, str, UserStatus, datetime | None]], int, int]:
        filters = []
        if user_id is not None:
            filters.append(UserViolation.user_id == user_id)

        total = int(
            await self.session.scalar(
                select(func.count())
                .select_from(UserViolation)
                .join(User, User.id == UserViolation.user_id)
                .where(*filters)
            )
            or 0
        )
        result = await self.session.execute(
            select(UserViolation, User.email, User.status, User.banned_until)
            .join(User, User.id == UserViolation.user_id)
            .where(*filters)
            .order_by(UserViolation.created_at.desc(), UserViolation.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        return result.all(), total, ceil(total / limit) if total else 1
