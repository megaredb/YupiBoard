import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.modules.events.models import Event, EventStatus
from app.modules.events.repository import EventRepository
from app.modules.moderation.repository import AuditLogRepository
from app.modules.moderation.service import ModerationService
from app.modules.notifications.enums import NotificationType, PushLanguage
from app.modules.notifications.models import Notification, PushDevice
from app.modules.notifications.push_repository import PushDeviceRepository
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.service import NotificationService
from app.modules.subscriptions.models import OrganizerSubscription
from app.modules.subscriptions.repository import SubscriptionRepository
from app.modules.subscriptions.service import FollowerNotificationService
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.service import UserService


def _auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(
        subject=str(user.id),
        additional_claims={"email": user.email, "is_verified": user.is_verified},
    )
    return {"Authorization": f"Bearer {token}"}


def _make_user(
    session: AsyncSession,
    *,
    first_name: str = "Alice",
    last_name: str = "Smith",
    is_superuser: bool = False,
) -> User:
    user = User(
        email=f"sub_{uuid.uuid7().hex}@example.com",
        hashed_password="x",
        first_name=first_name,
        last_name=last_name,
        is_verified=True,
        is_superuser=is_superuser,
    )
    session.add(user)
    return user


def _make_event(
    session: AsyncSession,
    organizer: User,
    *,
    status: EventStatus = EventStatus.PUBLISHED,
    is_verified: bool = True,
) -> Event:
    start = datetime.now(UTC) + timedelta(days=3)
    event = Event(
        organizer_id=organizer.id,
        title="Terraforming Mars Night",
        description="Join us for Terraforming Mars",
        game_title="Terraforming Mars",
        address="Main St 42",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=start,
        end_datetime=start + timedelta(hours=3),
        max_players=4,
        current_confirmed=0,
        entry_cost=Decimal("100.00"),
        status=status,
        is_verified=is_verified,
    )
    session.add(event)
    return event


@pytest.mark.asyncio
async def test_subscription_lifecycle_and_public_profile(
    async_client: AsyncClient,
    db_session: AsyncSession,
    create_mock_user,
) -> None:
    organizer, _ = await create_mock_user(first_name="Host", last_name="Pro")
    follower, _ = await create_mock_user(first_name="Fan", last_name="One")
    stranger, _ = await create_mock_user(first_name="Other", last_name="User")

    try:
        # Self-subscription is forbidden
        self_res = await async_client.post(
            f"/api/v1/users/{organizer.id}/subscription",
            headers=_auth_headers(organizer),
        )
        assert self_res.status_code == 400

        # Subscribe
        sub_res = await async_client.post(
            f"/api/v1/users/{organizer.id}/subscription",
            headers=_auth_headers(follower),
        )
        assert sub_res.status_code == 201
        assert sub_res.json() == {
            "organizer_id": str(organizer.id),
            "is_following": True,
            "followers_count": 1,
        }

        # Duplicate subscribe -> 409
        dup_res = await async_client.post(
            f"/api/v1/users/{organizer.id}/subscription",
            headers=_auth_headers(follower),
        )
        assert dup_res.status_code == 409

        # Public profile reflects followers_count and is_following
        follower_profile = await async_client.get(
            f"/api/v1/users/{organizer.id}", headers=_auth_headers(follower)
        )
        assert follower_profile.status_code == 200
        assert follower_profile.json()["followers_count"] == 1
        assert follower_profile.json()["is_following"] is True

        stranger_profile = await async_client.get(
            f"/api/v1/users/{organizer.id}", headers=_auth_headers(stranger)
        )
        assert stranger_profile.status_code == 200
        assert stranger_profile.json()["followers_count"] == 1
        assert stranger_profile.json()["is_following"] is False

        guest_profile = await async_client.get(f"/api/v1/users/{organizer.id}")
        assert guest_profile.status_code == 200
        assert guest_profile.json()["followers_count"] == 1
        assert guest_profile.json()["is_following"] is False

        # List my subscriptions
        list_res = await async_client.get(
            "/api/v1/users/me/subscriptions", headers=_auth_headers(follower)
        )
        assert list_res.status_code == 200
        body = list_res.json()
        assert body["total"] == 1
        assert body["items"][0]["id"] == str(organizer.id)

        # Unsubscribe
        unsub_res = await async_client.delete(
            f"/api/v1/users/{organizer.id}/subscription",
            headers=_auth_headers(follower),
        )
        assert unsub_res.status_code == 200
        assert unsub_res.json() == {
            "organizer_id": str(organizer.id),
            "is_following": False,
            "followers_count": 0,
        }

        # Unsubscribing again -> 404
        again_res = await async_client.delete(
            f"/api/v1/users/{organizer.id}/subscription",
            headers=_auth_headers(follower),
        )
        assert again_res.status_code == 404
    finally:
        await db_session.execute(
            delete(User).where(User.id.in_([organizer.id, follower.id, stranger.id]))
        )
        await db_session.commit()


@pytest.mark.asyncio
async def test_follower_fanout_batches_and_deduplicates(
    db_session: AsyncSession,
) -> None:
    organizer = _make_user(db_session, first_name="Elena", last_name="Koval")
    follower_1 = _make_user(db_session)
    follower_2 = _make_user(db_session)
    deleted_follower = _make_user(db_session)
    deleted_follower.is_deleted = True
    await db_session.flush()

    db_session.add_all(
        [
            OrganizerSubscription(
                subscriber_id=follower_1.id, organizer_id=organizer.id
            ),
            OrganizerSubscription(
                subscriber_id=follower_2.id, organizer_id=organizer.id
            ),
            OrganizerSubscription(
                subscriber_id=deleted_follower.id, organizer_id=organizer.id
            ),
        ]
    )
    published_event = _make_event(db_session, organizer, status=EventStatus.PUBLISHED)
    draft_event = _make_event(
        db_session, organizer, status=EventStatus.ON_MODERATION, is_verified=False
    )
    await db_session.flush()

    realtime = AsyncMock()
    notif_service = NotificationService(
        NotificationRepository(db_session), realtime=realtime
    )
    fanout = FollowerNotificationService(db_session, notif_service, batch_size=1)

    # Unpublished event notifies nobody
    assert await fanout.notify_followers_of_published_event(draft_event.id) == 0

    # Published event notifies active followers across multiple batches
    sent = await fanout.notify_followers_of_published_event(published_event.id)
    assert sent == 2
    assert realtime.publish_user_event.await_count == 2

    rows = (
        (
            await db_session.execute(
                select(Notification).where(
                    Notification.user_id.in_(
                        [follower_1.id, follower_2.id, deleted_follower.id]
                    )
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(rows) == 2
    assert {r.user_id for r in rows} == {follower_1.id, follower_2.id}
    assert all(
        r.notification_type == NotificationType.NEW_EVENT_FROM_FOLLOWED for r in rows
    )
    assert all("Elena K." in r.message for r in rows)

    # Re-running is idempotent via dedup_key
    realtime.reset_mock()
    assert await fanout.notify_followers_of_published_event(published_event.id) == 0
    assert realtime.publish_user_event.await_count == 0

    await db_session.rollback()


@pytest.mark.asyncio
async def test_moderation_approve_enqueues_follower_notification_task(
    db_session: AsyncSession,
) -> None:
    admin = _make_user(db_session, is_superuser=True)
    organizer = _make_user(db_session)
    await db_session.flush()
    event = _make_event(
        db_session, organizer, status=EventStatus.ON_MODERATION, is_verified=False
    )
    await db_session.flush()

    moderation_service = ModerationService(
        EventRepository(db_session),
        AuditLogRepository(db_session),
        notification_service=NotificationService(
            NotificationRepository(db_session), realtime=AsyncMock()
        ),
        realtime=AsyncMock(),
    )

    with patch(
        "app.modules.subscriptions.tasks.notify_followers_of_new_event.kiq",
        new_callable=AsyncMock,
    ) as mock_kiq:
        await moderation_service.approve_event(event.id, admin)
        mock_kiq.assert_awaited_once_with(str(event.id))

    await db_session.rollback()


@pytest.mark.asyncio
async def test_user_soft_delete_clears_push_devices_and_subscriptions(
    db_session: AsyncSession,
) -> None:
    user = _make_user(db_session)
    organizer = _make_user(db_session)
    await db_session.flush()

    push_repo = PushDeviceRepository(db_session)
    sub_repo = SubscriptionRepository(db_session)
    await push_repo.upsert(
        user_id=user.id, token=f"tok-{uuid.uuid7().hex}", language=PushLanguage.UK
    )
    await sub_repo.add(user.id, organizer.id)
    await db_session.flush()

    user_service = UserService(
        user_repo=UserRepository(db_session),
        push_device_repo=push_repo,
        subscription_repo=sub_repo,
    )
    await user_service.delete(user)

    devices = (
        (
            await db_session.execute(
                select(PushDevice).where(PushDevice.user_id == user.id)
            )
        )
        .scalars()
        .all()
    )
    subs = (
        (
            await db_session.execute(
                select(OrganizerSubscription).where(
                    OrganizerSubscription.subscriber_id == user.id
                )
            )
        )
        .scalars()
        .all()
    )
    assert devices == []
    assert subs == []

    await db_session.rollback()
