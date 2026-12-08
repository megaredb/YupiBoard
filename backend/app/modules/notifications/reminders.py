import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.models import Booking, BookingStatus
from app.modules.events.models import Event, EventStatus
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.push_copy import PushCopy
from app.modules.notifications.schemas import NotificationCreate
from app.modules.notifications.service import NotificationService
from app.modules.users.enums import UserStatus
from app.modules.users.models import User

REMINDER_GRACE_WINDOW = timedelta(minutes=15)


@dataclass(frozen=True, slots=True)
class ReminderSpec:
    notification_type: NotificationType
    lead_time: timedelta
    title: str
    message_template: str


REMINDER_SPECS: tuple[ReminderSpec, ...] = (
    ReminderSpec(
        notification_type=NotificationType.REMINDER_24H,
        lead_time=timedelta(hours=24),
        title="Event Tomorrow",
        message_template="{event} starts tomorrow at {time} ({address}).",
    ),
    ReminderSpec(
        notification_type=NotificationType.REMINDER_2H,
        lead_time=timedelta(hours=2),
        title="Event Starting Soon",
        message_template="{event} starts in 2 hours at {time} ({address}).",
    ),
)


def reminder_dedup_key(
    notification_type: NotificationType,
    event_id: uuid.UUID,
    user_id: uuid.UUID,
    start_datetime: datetime,
) -> str:
    start_utc = start_datetime.astimezone(UTC).isoformat()
    return f"{notification_type.value}:{event_id}:{user_id}:{start_utc}"


def _format_start_time(start_datetime: datetime) -> str:
    return start_datetime.astimezone(UTC).strftime("%H:%M UTC")


def _format_venue(event: Event) -> str:
    if event.location_name:
        return f"{event.location_name}, {event.address}"
    return event.address


class EventReminderService:
    """Dispatches 24h and 2h reminders to confirmed participants and organizers (SRS 3.2.9)."""

    def __init__(
        self,
        session: AsyncSession,
        notification_service: NotificationService,
        *,
        grace_window: timedelta = REMINDER_GRACE_WINDOW,
    ) -> None:
        self.session = session
        self.notification_service = notification_service
        self.grace_window = grace_window

    async def dispatch_due_reminders(self, now: datetime) -> int:
        total_sent = 0
        for spec in REMINDER_SPECS:
            total_sent += await self._dispatch_for_spec(spec, now)
        return total_sent

    async def _dispatch_for_spec(self, spec: ReminderSpec, now: datetime) -> int:
        window_end = now + spec.lead_time
        window_start = max(now, window_end - self.grace_window)

        events_result = await self.session.execute(
            select(Event)
            .join(User, User.id == Event.organizer_id)
            .where(
                Event.status == EventStatus.PUBLISHED,
                Event.is_deleted.is_(False),
                Event.start_datetime > window_start,
                Event.start_datetime <= window_end,
            )
        )
        events = list(events_result.scalars().all())
        if not events:
            return 0

        event_ids = [event.id for event in events]
        organizer_ids = {event.organizer_id for event in events}

        active_organizers_result = await self.session.execute(
            select(User.id).where(
                User.id.in_(organizer_ids),
                User.is_deleted.is_(False),
                User.status == UserStatus.ACTIVE,
            )
        )
        active_organizer_ids = set(active_organizers_result.scalars().all())

        bookings_result = await self.session.execute(
            select(Booking.event_id, Booking.user_id)
            .join(User, User.id == Booking.user_id)
            .where(
                Booking.event_id.in_(event_ids),
                Booking.status == BookingStatus.CONFIRMED,
                User.is_deleted.is_(False),
                User.status == UserStatus.ACTIVE,
            )
        )
        confirmed_by_event: dict[uuid.UUID, list[uuid.UUID]] = {}
        for event_id, user_id in bookings_result.all():
            confirmed_by_event.setdefault(event_id, []).append(user_id)

        notifications: list[NotificationCreate] = []
        for event in events:
            recipient_ids: list[uuid.UUID] = []
            if event.organizer_id in active_organizer_ids:
                recipient_ids.append(event.organizer_id)
            for player_id in confirmed_by_event.get(event.id, []):
                if player_id not in recipient_ids:
                    recipient_ids.append(player_id)

            if not recipient_ids:
                continue

            formatted_time = _format_start_time(event.start_datetime)
            venue = _format_venue(event)
            message = spec.message_template.format(
                event=event.title, time=formatted_time, address=venue
            )
            metadata = {
                "event_id": str(event.id),
                "event_title": event.title,
                "start_datetime": event.start_datetime.astimezone(UTC).isoformat(),
                "address": event.address,
                "city": event.city,
                **(
                    {"location_name": event.location_name}
                    if event.location_name
                    else {}
                ),
            }
            push_copy = PushCopy(
                params={"event": event.title, "time": formatted_time, "address": venue}
            )

            for user_id in recipient_ids:
                notifications.append(
                    NotificationCreate(
                        user_id=user_id,
                        notification_type=spec.notification_type,
                        title=spec.title,
                        message=message,
                        metadata_payload=metadata,
                        dedup_key=reminder_dedup_key(
                            spec.notification_type,
                            event.id,
                            user_id,
                            event.start_datetime,
                        ),
                        push_copy=push_copy,
                    )
                )

        if not notifications:
            return 0

        created = await self.notification_service.notify_many(notifications)
        return len(created)
