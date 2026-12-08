import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.users.enums import UserStatus
from app.modules.users.models import User


class UserRepository(BaseRepository[User]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(User, session)

    async def get_by_id(
        self, id: uuid.UUID, *, include_deleted: bool = False
    ) -> User | None:
        user = await self.session.get(User, id)
        if user is None or (user.is_deleted and not include_deleted):
            return None
        return user

    async def lock_by_id(self, user_id: uuid.UUID) -> User | None:
        """Row lock so concurrent rating recalculations serialize per user."""
        result = await self.session.execute(
            select(User).where(User.id == user_id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def lock_expired_auto_bans(self, at: datetime) -> Sequence[User]:
        result = await self.session.execute(
            select(User)
            .where(
                User.status == UserStatus.BANNED,
                User.is_deleted.is_(False),
                User.banned_until.is_not(None),
                User.banned_until <= at,
            )
            .order_by(User.banned_until, User.id)
            .with_for_update(skip_locked=True)
        )
        return result.scalars().all()

    async def get_by_email(self, email: str) -> User | None:
        query = select(User).where(User.email == email.strip().lower())
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_by_google_sub(self, google_sub: str) -> User | None:
        query = select(User).where(User.google_sub == google_sub)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_all(
        self, skip: int = 0, limit: int = 100, *, include_deleted: bool = False
    ) -> Sequence[User]:
        query = select(User).order_by(User.created_at, User.id)
        if not include_deleted:
            query = query.where(User.is_deleted.is_(False))
        result = await self.session.execute(query.offset(skip).limit(limit))
        return result.scalars().all()

    async def soft_delete(self, user: User) -> User:
        """Keep the row for history, but erase personal data and free the
        email/google_sub so the person can register again."""
        user.is_deleted = True
        user.email = f"deleted-{user.id}@deleted.yupiboard.com"
        user.google_sub = None
        user.hashed_password = None
        user.first_name = None
        user.last_name = None
        user.avatar_url = None
        user.banner_url = None
        user.city = None
        user.contact_info = None
        user.bio = None
        user.session_version += 1
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        return user
