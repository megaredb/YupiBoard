import uuid
from datetime import UTC

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    NotFoundException,
)
from app.modules.events.models import EventStatus
from app.modules.events.repository import EventRepository
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.push_copy import PushCopy
from app.modules.notifications.schemas import NotificationCreate
from app.modules.notifications.service import NotificationService
from app.modules.subscriptions.repository import SubscriptionRepository
from app.modules.subscriptions.schemas import (
    SubscribedOrganizerRead,
    SubscriptionPage,
    SubscriptionStatusRead,
)
from app.modules.users.enums import UserStatus
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

FOLLOWER_FANOUT_BATCH_SIZE = 200


def new_event_follower_dedup_key(event_id: uuid.UUID, follower_id: uuid.UUID) -> str:
    return f"{NotificationType.NEW_EVENT_FROM_FOLLOWED.value}:{event_id}:{follower_id}"


def _format_host_name(organizer: User) -> str:
    if organizer.is_deleted:
        return "Organizer"
    if organizer.first_name and organizer.last_name:
        return f"{organizer.first_name} {organizer.last_name[0]}."
    if organizer.first_name:
        return organizer.first_name
    return organizer.email.split("@")[0]


class SubscriptionService:
    def __init__(
        self,
        subscription_repo: SubscriptionRepository,
        user_repo: UserRepository,
    ) -> None:
        self.subscription_repo = subscription_repo
        self.user_repo = user_repo

    async def subscribe(
        self, subscriber_id: uuid.UUID, organizer_id: uuid.UUID
    ) -> SubscriptionStatusRead:
        if subscriber_id == organizer_id:
            raise BadRequestException("You cannot subscribe to yourself")

        organizer = await self.user_repo.get_by_id(organizer_id)
        if (
            organizer is None
            or organizer.is_deleted
            or organizer.status != UserStatus.ACTIVE
        ):
            raise NotFoundException("Organizer not found")

        if await self.subscription_repo.exists(subscriber_id, organizer_id):
            raise ConflictException("You are already subscribed to this organizer")

        await self.subscription_repo.add(subscriber_id, organizer_id)
        followers_count = await self.subscription_repo.count_followers(organizer_id)
        return SubscriptionStatusRead(
            organizer_id=organizer_id,
            is_following=True,
            followers_count=followers_count,
        )

    async def unsubscribe(
        self, subscriber_id: uuid.UUID, organizer_id: uuid.UUID
    ) -> SubscriptionStatusRead:
        removed = await self.subscription_repo.remove(subscriber_id, organizer_id)
        if not removed:
            raise NotFoundException("You are not subscribed to this organizer")

        followers_count = await self.subscription_repo.count_followers(organizer_id)
        return SubscriptionStatusRead(
            organizer_id=organizer_id,
            is_following=False,
            followers_count=followers_count,
        )

    async def list_for_user(
        self, subscriber_id: uuid.UUID, *, page: int = 1, limit: int = 20
    ) -> SubscriptionPage:
        rows, total, total_pages = await self.subscription_repo.list_for_subscriber(
            subscriber_id, page=page, limit=limit
        )
        items = [
            SubscribedOrganizerRead(
                id=organizer.id,
                first_name=organizer.first_name,
                last_name=organizer.last_name,
                avatar_url=organizer.avatar_url,
                city=organizer.city,
                rating_as_organizer=organizer.rating_as_organizer,
                rating_as_organizer_count=organizer.rating_as_organizer_count or 0,
                subscribed_at=subscribed_at,
            )
            for organizer, subscribed_at in rows
        ]
        return SubscriptionPage(
            items=items, total=total, page=page, total_pages=total_pages
        )


class FollowerNotificationService:
    """Fans out NEW_EVENT_FROM_FOLLOWED notifications when an event is published."""

    def __init__(
        self,
        session: AsyncSession,
        notification_service: NotificationService,
        *,
        batch_size: int = FOLLOWER_FANOUT_BATCH_SIZE,
    ) -> None:
        self.event_repo = EventRepository(session)
        self.subscription_repo = SubscriptionRepository(session)
        self.notification_service = notification_service
        self.batch_size = batch_size

    async def notify_followers_of_published_event(self, event_id: uuid.UUID) -> int:
        event = await self.event_repo.get_by_id_with_organizer(event_id)
        if (
            event is None
            or event.is_deleted
            or event.status != EventStatus.PUBLISHED
            or not event.is_verified
            or event.organizer is None
            or event.organizer.is_deleted
            or event.organizer.status != UserStatus.ACTIVE
        ):
            return 0

        host_name = _format_host_name(event.organizer)
        message = f"{host_name} published a new event: {event.title}."
        metadata = {
            "event_id": str(event.id),
            "organizer_id": str(event.organizer_id),
            "event_title": event.title,
            "host_name": host_name,
            "start_datetime": event.start_datetime.astimezone(UTC).isoformat(),
        }
        push_copy = PushCopy(params={"host": host_name, "event": event.title})

        total_created = 0
        offset = 0
        while True:
            follower_ids = await self.subscription_repo.list_follower_ids(
                event.organizer_id, offset=offset, limit=self.batch_size
            )
            if not follower_ids:
                break
            created = await self.notification_service.notify_many(
                [
                    NotificationCreate(
                        user_id=follower_id,
                        notification_type=NotificationType.NEW_EVENT_FROM_FOLLOWED,
                        title="New Event Created",
                        message=message,
                        metadata_payload=metadata,
                        dedup_key=new_event_follower_dedup_key(event.id, follower_id),
                        push_copy=push_copy,
                    )
                    for follower_id in follower_ids
                ]
            )
            total_created += len(created)
            if len(follower_ids) < self.batch_size:
                break
            offset += len(follower_ids)

        return total_created
