import uuid
from datetime import datetime
from math import ceil

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.subscriptions.models import OrganizerSubscription
from app.modules.users.enums import UserStatus
from app.modules.users.models import User


class SubscriptionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def exists(self, subscriber_id: uuid.UUID, organizer_id: uuid.UUID) -> bool:
        result = await self.session.scalar(
            select(func.count())
            .select_from(OrganizerSubscription)
            .where(
                OrganizerSubscription.subscriber_id == subscriber_id,
                OrganizerSubscription.organizer_id == organizer_id,
            )
        )
        return (result or 0) > 0

    async def add(
        self, subscriber_id: uuid.UUID, organizer_id: uuid.UUID
    ) -> OrganizerSubscription:
        subscription = OrganizerSubscription(
            subscriber_id=subscriber_id, organizer_id=organizer_id
        )
        self.session.add(subscription)
        await self.session.flush()
        return subscription

    async def remove(self, subscriber_id: uuid.UUID, organizer_id: uuid.UUID) -> bool:
        result = await self.session.execute(
            delete(OrganizerSubscription)
            .where(
                OrganizerSubscription.subscriber_id == subscriber_id,
                OrganizerSubscription.organizer_id == organizer_id,
            )
            .returning(OrganizerSubscription.subscriber_id)
            .execution_options(synchronize_session=False)
        )
        return result.first() is not None

    async def count_followers(self, organizer_id: uuid.UUID) -> int:
        result = await self.session.scalar(
            select(func.count())
            .select_from(OrganizerSubscription)
            .join(User, User.id == OrganizerSubscription.subscriber_id)
            .where(
                OrganizerSubscription.organizer_id == organizer_id,
                User.is_deleted.is_(False),
                User.status == UserStatus.ACTIVE,
            )
        )
        return int(result or 0)

    async def list_follower_ids(
        self, organizer_id: uuid.UUID, *, offset: int = 0, limit: int = 200
    ) -> list[uuid.UUID]:
        result = await self.session.execute(
            select(OrganizerSubscription.subscriber_id)
            .join(User, User.id == OrganizerSubscription.subscriber_id)
            .where(
                OrganizerSubscription.organizer_id == organizer_id,
                User.is_deleted.is_(False),
                User.status == UserStatus.ACTIVE,
            )
            .order_by(OrganizerSubscription.subscriber_id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_for_subscriber(
        self, subscriber_id: uuid.UUID, *, page: int = 1, limit: int = 20
    ) -> tuple[list[tuple[User, datetime]], int, int]:
        base_filter = (
            OrganizerSubscription.subscriber_id == subscriber_id,
            User.is_deleted.is_(False),
            User.status == UserStatus.ACTIVE,
        )
        total = int(
            await self.session.scalar(
                select(func.count())
                .select_from(OrganizerSubscription)
                .join(User, User.id == OrganizerSubscription.organizer_id)
                .where(*base_filter)
            )
            or 0
        )
        total_pages = ceil(total / limit) if total > 0 else 1

        result = await self.session.execute(
            select(User, OrganizerSubscription.created_at)
            .join(
                OrganizerSubscription,
                OrganizerSubscription.organizer_id == User.id,
            )
            .where(*base_filter)
            .order_by(
                OrganizerSubscription.created_at.desc(),
                OrganizerSubscription.organizer_id.desc(),
            )
            .offset((page - 1) * limit)
            .limit(limit)
        )
        return [(row[0], row[1]) for row in result.all()], total, total_pages

    async def delete_all_for_user(self, user_id: uuid.UUID) -> int:
        result = await self.session.execute(
            delete(OrganizerSubscription)
            .where(
                or_(
                    OrganizerSubscription.subscriber_id == user_id,
                    OrganizerSubscription.organizer_id == user_id,
                )
            )
            .returning(OrganizerSubscription.subscriber_id)
            .execution_options(synchronize_session=False)
        )
        return len(result.all())
