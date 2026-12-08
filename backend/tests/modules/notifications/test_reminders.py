import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.models import Booking, BookingStatus
from app.modules.events.models import Event, EventStatus
from app.modules.notifications.enums import NotificationCategory, NotificationType
from app.modules.notifications.models import Notification
from app.modules.notifications.reminders import EventReminderService
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.schemas import NotificationFilterParams
from app.modules.notifications.service import NotificationService
from app.modules.users.models import User


def _make_user(session: AsyncSession) -> User:
    user = User(
        email=f"rem_{uuid.uuid7().hex}@example.com",
        hashed_password="x",
        first_name="Player",
        last_name="One",
    )
    session.add(user)
    return user


def _make_event(
    session: AsyncSession,
    organizer: User,
    start_datetime: datetime,
    *,
    status: EventStatus = EventStatus.PUBLISHED,
    title: str = "Catan Championship",
) -> Event:
    event = Event(
        organizer_id=organizer.id,
        title=title,
        description="Board game evening",
        game_title="Catan",
        location_name="Dice Club",
        address="Khreshchatyk 10",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=start_datetime,
        end_datetime=start_datetime + timedelta(hours=3),
        max_players=6,
        current_confirmed=1,
        entry_cost=Decimal("0.00"),
        status=status,
        is_verified=status == EventStatus.PUBLISHED,
    )
    session.add(event)
    return event


@pytest.mark.asyncio
async def test_reminders_24h_and_2h_sent_once_to_confirmed_and_organizer(
    db_session: AsyncSession,
) -> None:
    now = datetime(2030, 5, 10, 12, 0, tzinfo=UTC)
    organizer = _make_user(db_session)
    confirmed_player = _make_user(db_session)
    pending_player = _make_user(db_session)
    waitlist_player = _make_user(db_session)
    cancelled_player = _make_user(db_session)
    await db_session.flush()

    event_24h = _make_event(
        db_session, organizer, now + timedelta(hours=23, minutes=55), title="Event 24h"
    )
    event_2h = _make_event(
        db_session, organizer, now + timedelta(hours=1, minutes=55), title="Event 2h"
    )
    # Outside grace windows or not published -> must be ignored
    event_late_10h = _make_event(
        db_session, organizer, now + timedelta(hours=10), title="Event 10h"
    )
    event_cancelled = _make_event(
        db_session,
        organizer,
        now + timedelta(hours=23, minutes=55),
        status=EventStatus.CANCELLED,
        title="Cancelled 24h",
    )
    await db_session.flush()

    for event in (event_24h, event_2h, event_late_10h, event_cancelled):
        db_session.add_all(
            [
                Booking(
                    event_id=event.id,
                    user_id=confirmed_player.id,
                    status=BookingStatus.CONFIRMED,
                ),
                Booking(
                    event_id=event.id,
                    user_id=pending_player.id,
                    status=BookingStatus.PENDING,
                ),
                Booking(
                    event_id=event.id,
                    user_id=waitlist_player.id,
                    status=BookingStatus.WAITLIST,
                ),
                Booking(
                    event_id=event.id,
                    user_id=cancelled_player.id,
                    status=BookingStatus.CANCELLED_BY_PLAYER,
                ),
            ]
        )
    await db_session.flush()

    realtime = AsyncMock()
    notification_service = NotificationService(
        NotificationRepository(db_session), realtime=realtime
    )
    reminder_service = EventReminderService(db_session, notification_service)

    first_run = await reminder_service.dispatch_due_reminders(now)
    # 2 events (24h and 2h) x 2 recipients (organizer + confirmed_player) = 4
    assert first_run == 4
    assert realtime.publish_user_event.await_count == 4

    rows = (
        (
            await db_session.execute(
                select(Notification).where(
                    Notification.user_id.in_(
                        [
                            organizer.id,
                            confirmed_player.id,
                            pending_player.id,
                            waitlist_player.id,
                            cancelled_player.id,
                        ]
                    )
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(rows) == 4
    assert {r.user_id for r in rows} == {organizer.id, confirmed_player.id}
    assert {r.notification_type for r in rows} == {
        NotificationType.REMINDER_24H,
        NotificationType.REMINDER_2H,
    }
    for row in rows:
        assert row.dedup_key is not None
        assert row.metadata_payload is not None
        assert row.metadata_payload["address"] == "Khreshchatyk 10"
        assert row.metadata_payload["location_name"] == "Dice Club"
        assert row.metadata_payload["event_id"] in {str(event_24h.id), str(event_2h.id)}

    # Running a second time inside the same window must be completely idempotent
    realtime.reset_mock()
    second_run = await reminder_service.dispatch_due_reminders(
        now + timedelta(minutes=5)
    )
    assert second_run == 0
    assert realtime.publish_user_event.await_count == 0

    await db_session.rollback()


@pytest.mark.asyncio
async def test_notification_type_filter_in_service(db_session: AsyncSession) -> None:
    user = _make_user(db_session)
    await db_session.flush()

    repo = NotificationRepository(db_session)
    service = NotificationService(repo, realtime=AsyncMock())
    await repo.create_notification(
        user_id=user.id,
        notification_type=NotificationType.REMINDER_24H,
        title="Event Tomorrow",
        message="Starts tomorrow",
    )
    await repo.create_notification(
        user_id=user.id,
        notification_type=NotificationType.REMINDER_2H,
        title="Event Starting Soon",
        message="Starts soon",
    )
    await db_session.flush()

    items, total, _ = await service.list_for_user(
        user.id,
        NotificationFilterParams(notification_type=NotificationType.REMINDER_2H),
    )
    assert total == 1
    assert items[0].notification_type == NotificationType.REMINDER_2H

    # Mismatched category + notification_type returns empty result
    empty_items, empty_total, empty_pages = await service.list_for_user(
        user.id,
        NotificationFilterParams(
            category=NotificationCategory.REQUESTS,
            notification_type=NotificationType.REMINDER_2H,
        ),
    )
    assert (empty_items, empty_total, empty_pages) == ([], 0, 1)

    await db_session.rollback()
