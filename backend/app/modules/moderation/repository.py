import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from math import ceil

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.repositories import BaseRepository
from app.modules.events.repository import LIKE_ESCAPE, _contains_pattern
from app.modules.moderation.models import (
    AccountBan,
    AdminAuditLog,
    Complaint,
    ComplaintStatus,
    UserViolation,
)
from app.modules.users.enums import UserStatus
from app.modules.users.models import User

AUTO_BAN_WINDOW = timedelta(days=90)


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
        admin_id: uuid.UUID | None,
        reason: str,
        created_at: datetime,
        complaint_id: uuid.UUID | None = None,
    ) -> UserViolation:
        return await self.create(
            user_id=user_id,
            admin_id=admin_id,
            reason=reason,
            created_at=created_at,
            complaint_id=complaint_id,
        )

    async def list_for_user(
        self, user_id: uuid.UUID, *, page: int = 1, limit: int = 20
    ) -> tuple[Sequence[UserViolation], int, int]:
        filters = [UserViolation.user_id == user_id]
        total = int(
            await self.session.scalar(
                select(func.count()).select_from(UserViolation).where(*filters)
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
    ) -> tuple[
        Sequence[tuple[UserViolation, str, UserStatus, datetime | None]], int, int
    ]:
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


class ComplaintRepository(BaseRepository[Complaint]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Complaint, session)

    async def get_by_id_for_update(self, complaint_id: uuid.UUID) -> Complaint | None:
        result = await self.session.execute(
            select(Complaint).where(Complaint.id == complaint_id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_for_event_author(
        self, event_id: uuid.UUID, author_id: uuid.UUID
    ) -> Complaint | None:
        result = await self.session.execute(
            select(Complaint).where(
                Complaint.target_entity == "Event",
                Complaint.target_id == event_id,
                Complaint.author_id == author_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_admin(
        self,
        *,
        status: ComplaintStatus | None = None,
        target_user_id: uuid.UUID | None = None,
        query: str | None = None,
        at: datetime,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[Sequence[tuple[Complaint, str | None, str | None, int]], int, int]:
        author = aliased(User)
        target = aliased(User)
        author_name = func.nullif(
            func.concat_ws(" ", author.first_name, author.last_name), ""
        )
        target_name = func.nullif(
            func.concat_ws(" ", target.first_name, target.last_name), ""
        )
        counted = aliased(Complaint)
        # Same rule as `get_counted_for_auto_ban`: the strikes that lead to the next ban.
        strikes = (
            select(func.count())
            .select_from(counted)
            .where(
                counted.target_user_id == Complaint.target_user_id,
                counted.status == ComplaintStatus.VIOLATION_CONFIRMED,
                counted.resolved_at > at - AUTO_BAN_WINDOW,
                counted.ban_id.is_(None),
            )
            .scalar_subquery()
        )

        filters = []
        if status is not None:
            filters.append(Complaint.status == status)
        if target_user_id is not None:
            filters.append(Complaint.target_user_id == target_user_id)
        if query:
            pattern = _contains_pattern(query)
            filters.append(
                or_(
                    author_name.ilike(pattern, escape=LIKE_ESCAPE),
                    target_name.ilike(pattern, escape=LIKE_ESCAPE),
                    Complaint.reason.ilike(pattern, escape=LIKE_ESCAPE),
                )
            )

        base = (
            select(Complaint)
            .join(author, author.id == Complaint.author_id)
            .join(target, target.id == Complaint.target_user_id)
            .where(*filters)
        )
        total = int(
            await self.session.scalar(select(func.count()).select_from(base.subquery()))
            or 0
        )
        result = await self.session.execute(
            base.add_columns(author_name, target_name, strikes)
            .order_by(Complaint.created_at.desc(), Complaint.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        rows = [
            (complaint, author_value, target_value, int(strike_count or 0))
            for complaint, author_value, target_value, strike_count in result.all()
        ]
        return rows, total, ceil(total / limit) if total else 1

    async def get_counted_for_auto_ban(
        self, target_user_id: uuid.UUID, at: datetime
    ) -> Sequence[Complaint]:
        result = await self.session.execute(
            select(Complaint)
            .where(
                Complaint.target_user_id == target_user_id,
                Complaint.status == ComplaintStatus.VIOLATION_CONFIRMED,
                Complaint.resolved_at > at - AUTO_BAN_WINDOW,
                Complaint.ban_id.is_(None),
            )
            .order_by(Complaint.resolved_at, Complaint.id)
            .limit(3)
            .with_for_update()
        )
        return result.scalars().all()


class AccountBanRepository(BaseRepository[AccountBan]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(AccountBan, session)

    async def lock_active_for_user(self, user_id: uuid.UUID) -> AccountBan | None:
        result = await self.session.execute(
            select(AccountBan)
            .where(AccountBan.user_id == user_id, AccountBan.is_active.is_(True))
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def lock_expired(self, at: datetime) -> Sequence[AccountBan]:
        result = await self.session.execute(
            select(AccountBan)
            .where(
                AccountBan.is_active.is_(True),
                AccountBan.expires_at <= at,
            )
            .order_by(AccountBan.expires_at, AccountBan.id)
            .limit(100)
            .with_for_update(skip_locked=True)
        )
        return result.scalars().all()

    async def lock_pending_effects(self) -> Sequence[AccountBan]:
        result = await self.session.execute(
            select(AccountBan)
            .where(AccountBan.effects_processed_at.is_(None))
            .order_by(AccountBan.issued_at, AccountBan.id)
            .limit(50)
            .with_for_update(skip_locked=True)
        )
        return result.scalars().all()
