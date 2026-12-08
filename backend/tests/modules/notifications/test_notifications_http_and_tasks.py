import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from firebase_admin import messaging
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.bookings import tasks as booking_tasks
from app.modules.events import tasks as event_tasks
from app.modules.events.models import Event, EventStatus
from app.modules.locations.schemas import GeocodeResult
from app.modules.moderation import tasks as moderation_tasks
from app.modules.notifications import push_sender
from app.modules.notifications import tasks as notification_tasks
from app.modules.notifications.enums import NotificationCategory, NotificationType
from app.modules.notifications.models import Notification
from app.modules.notifications.push_sender import PushMessage
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.schemas import NotificationCreate
from app.modules.notifications.service import NotificationService
from app.modules.promotions import tasks as promotion_tasks
from app.modules.subscriptions import tasks as subscription_tasks
from app.modules.users.models import User
from tests.conftest import TestSessionLocal


@pytest.mark.asyncio
async def test_notifications_http_full_lifecycle(
    async_client: AsyncClient, create_mock_user, db_session: AsyncSession
) -> None:
    user, token = await create_mock_user()
    headers = {"Authorization": f"Bearer {token}"}
    booking_id_str = str(uuid.uuid7())

    try:
        service = NotificationService(NotificationRepository(db_session))
        n1 = await service.notify(
            NotificationCreate(
                user_id=user.id,
                notification_type=NotificationType.BOOKING_APPROVED,
                title="Approved",
                message="Your seat is confirmed",
                metadata_payload={"booking_id": booking_id_str},
            )
        )
        n2 = await service.notify(
            NotificationCreate(
                user_id=user.id,
                notification_type=NotificationType.REMINDER_24H,
                title="Reminder 24h",
                message="Tomorrow at 18:00",
            )
        )
        n3 = await service.notify(
            NotificationCreate(
                user_id=user.id,
                notification_type=NotificationType.PROMOTION_ACTIVATED,
                title="Promotion activated",
                message="Your event is boosted",
            )
        )
        await db_session.commit()

        # List all + filter by category + filter by notification_type + is_read
        all_res = await async_client.get("/api/v1/notifications", headers=headers)
        assert all_res.status_code == 200
        assert all_res.json()["total"] == 3

        by_type = await async_client.get(
            "/api/v1/notifications",
            headers=headers,
            params={
                "notification_type": NotificationType.REMINDER_24H.value,
                "is_read": "false",
            },
        )
        assert by_type.status_code == 200
        assert by_type.json()["total"] == 1
        assert by_type.json()["items"][0]["id"] == str(n2.id)

        by_cat = await async_client.get(
            "/api/v1/notifications",
            headers=headers,
            params={"category": NotificationCategory.SYSTEM.value},
        )
        assert by_cat.status_code == 200
        assert [i["id"] for i in by_cat.json()["items"]] == [str(n3.id)]

        # Counts & unread-count
        counts_res = await async_client.get(
            "/api/v1/notifications/counts", headers=headers
        )
        assert counts_res.status_code == 200
        assert counts_res.json()["total"] == 3
        assert counts_res.json()["unread"] == 3

        unread_res = await async_client.get(
            "/api/v1/notifications/unread-count", headers=headers
        )
        assert unread_res.status_code == 200
        assert unread_res.json() == {"unread": 3}

        # Mark read by metadata
        meta_res = await async_client.post(
            "/api/v1/notifications/read-by-metadata",
            headers=headers,
            json={"key": "booking_id", "value": booking_id_str},
        )
        assert meta_res.status_code == 200
        assert meta_res.json() == {"updated": 1}

        # Mark single unread then single read
        unread_one = await async_client.post(
            f"/api/v1/notifications/{n1.id}/unread", headers=headers
        )
        assert unread_one.status_code == 200
        assert unread_one.json()["is_read"] is False

        read_one = await async_client.post(
            f"/api/v1/notifications/{n1.id}/read", headers=headers
        )
        assert read_one.status_code == 200
        assert read_one.json()["is_read"] is True

        # Mark many read
        read_many = await async_client.post(
            "/api/v1/notifications/read",
            headers=headers,
            json={"ids": [str(n2.id)]},
        )
        assert read_many.status_code == 200
        assert read_many.json() == {"updated": 1}

        # Delete only read notifications (n1, n2)
        del_read = await async_client.delete(
            "/api/v1/notifications",
            headers=headers,
            params={"only_read": "true"},
        )
        assert del_read.status_code == 200
        assert del_read.json() == {"deleted": 2}

        # Mark all remaining (n3) as read
        read_all = await async_client.post(
            "/api/v1/notifications/read-all", headers=headers
        )
        assert read_all.status_code == 200
        assert read_all.json() == {"updated": 1}

        # Delete single notification (n3)
        del_one = await async_client.delete(
            f"/api/v1/notifications/{n3.id}", headers=headers
        )
        assert del_one.status_code == 204

        # Delete all (now 0)
        del_all = await async_client.delete("/api/v1/notifications", headers=headers)
        assert del_all.status_code == 200
        assert del_all.json() == {"deleted": 0}
    finally:
        await db_session.execute(
            delete(Notification).where(Notification.user_id == user.id)
        )
        await db_session.execute(delete(User).where(User.id == user.id))
        await db_session.commit()


@pytest.mark.asyncio
async def test_push_sender_batching_dead_tokens_and_errors(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    # _get_app raises when credentials file is unset
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS_FILE", None)
    with pytest.raises(RuntimeError, match="FIREBASE_CREDENTIALS_FILE"):
        push_sender._get_app()

    # _get_app initializes when get_app raises ValueError, then returns cached app
    cred_file = tmp_path / "firebase.json"
    cred_file.write_text("{}")
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS_FILE", str(cred_file))
    fake_app = MagicMock(name="firebase_app")
    with (
        patch.object(push_sender.firebase_admin, "get_app", side_effect=ValueError),
        patch.object(push_sender.credentials, "Certificate", return_value="cert"),
        patch.object(
            push_sender.firebase_admin, "initialize_app", return_value=fake_app
        ) as init_mock,
    ):
        assert push_sender._get_app() is fake_app
        init_mock.assert_called_once()

    # _to_fcm builds a valid FCM message
    msg_ok = PushMessage(
        token="tok-ok",
        title="Hello",
        body="Body",
        data={"type": "BOOKING_APPROVED"},
    )
    msg_dead = PushMessage(
        token="tok-dead",
        title="Hello",
        body="Body",
        data={"type": "BOOKING_APPROVED"},
    )
    msg_transient = PushMessage(
        token="tok-err",
        title="Hello",
        body="Body",
        data={"type": "BOOKING_APPROVED"},
    )
    fcm_msg = push_sender._to_fcm(msg_ok)
    assert fcm_msg.token == "tok-ok"
    assert fcm_msg.android.notification.channel_id == push_sender.ANDROID_CHANNEL_ID

    # _is_dead_token classifies FCM errors
    assert push_sender._is_dead_token(messaging.UnregisteredError("gone")) is True
    assert (
        push_sender._is_dead_token(messaging.SenderIdMismatchError("mismatch")) is True
    )
    assert push_sender._is_dead_token(RuntimeError("temporary")) is False

    # send_push_messages batches and collects dead tokens while logging transient errors
    monkeypatch.setattr(push_sender, "FCM_BATCH_SIZE", 2)
    batch1_resp = SimpleNamespace(
        responses=[
            SimpleNamespace(success=True, exception=None),
            SimpleNamespace(
                success=False, exception=messaging.UnregisteredError("unregistered")
            ),
        ]
    )
    batch2_resp = SimpleNamespace(
        responses=[
            SimpleNamespace(success=False, exception=RuntimeError("503 unavailable")),
        ]
    )
    with (
        patch.object(push_sender, "_get_app", return_value=fake_app),
        patch.object(
            push_sender.messaging,
            "send_each_async",
            new=AsyncMock(side_effect=[batch1_resp, batch2_resp]),
        ) as send_mock,
    ):
        dead = await push_sender.send_push_messages([msg_ok, msg_dead, msg_transient])

    assert dead == {"tok-dead"}
    assert send_mock.await_count == 2


@pytest.mark.asyncio
async def test_taskiq_task_wrappers_execute_cleanly(
    create_mock_user, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point all task modules to TestSessionLocal (NullPool)
    monkeypatch.setattr(notification_tasks, "async_session_maker", TestSessionLocal)
    monkeypatch.setattr(booking_tasks, "async_session_maker", TestSessionLocal)
    monkeypatch.setattr(event_tasks, "async_session_maker", TestSessionLocal)
    monkeypatch.setattr(moderation_tasks, "async_session_maker", TestSessionLocal)
    monkeypatch.setattr(promotion_tasks, "async_session_maker", TestSessionLocal)
    monkeypatch.setattr(subscription_tasks, "async_session_maker", TestSessionLocal)

    # 1. Notifications tasks
    purged = await notification_tasks.purge_expired_notifications()
    assert isinstance(purged, int)
    reminded = await notification_tasks.send_event_reminders()
    assert isinstance(reminded, int)

    # send_push_notifications with no registered devices returns 0
    zero_sent = await notification_tasks.send_push_notifications([])
    assert zero_sent == 0

    # send_push_notifications with mocked messages + dead token cleanup
    fake_msg = PushMessage(token="dead-tok-1", title="T", body="B", data={})
    with (
        patch.object(
            notification_tasks.PushDeviceService,
            "build_messages",
            new=AsyncMock(return_value=[fake_msg]),
        ),
        patch.object(
            notification_tasks,
            "send_push_messages",
            new=AsyncMock(return_value={"dead-tok-1"}),
        ),
        patch.object(
            notification_tasks.PushDeviceService,
            "forget_tokens",
            new=AsyncMock(),
        ) as forget_mock,
    ):
        delivered = await notification_tasks.send_push_notifications([])
    assert delivered == 0
    forget_mock.assert_awaited_once_with({"dead-tok-1"})

    # 2. Bookings tasks
    closed = await booking_tasks.close_open_requests()
    assert isinstance(closed, int)
    expired = await booking_tasks.expire_unmarked_attendance()
    assert isinstance(expired, int)

    # 3. Moderation tasks
    unbanned = await moderation_tasks.unban_expired_users()
    assert isinstance(unbanned, int)
    processed = await moderation_tasks.process_pending_ban_effects()
    assert isinstance(processed, int)

    # 4. Subscriptions task (invalid UUID + non-existent UUID)
    assert await subscription_tasks.notify_followers_of_new_event("not-a-uuid") == 0
    assert (
        await subscription_tasks.notify_followers_of_new_event(str(uuid.uuid7())) == 0
    )

    # 5. Promotions task (empty + stale ID with mocked reconcile error/success)
    settled_empty = await promotion_tasks.reconcile_pending_promotions()
    assert isinstance(settled_empty, int)

    fake_tx_ok = uuid.uuid7()
    fake_tx_err = uuid.uuid7()
    with (
        patch.object(
            promotion_tasks.PromotionTransactionRepository,
            "list_stale_pending_ids",
            new=AsyncMock(return_value=[fake_tx_ok, fake_tx_err]),
        ),
        patch.object(
            promotion_tasks.PromotionService,
            "reconcile",
            new=AsyncMock(side_effect=[object(), RuntimeError("stripe timeout")]),
        ),
    ):
        settled_mocked = await promotion_tasks.reconcile_pending_promotions()
    assert settled_mocked == 1

    # 6. Events tasks: advance_event_statuses + geocode_event_coordinates
    started, completed = await event_tasks.advance_event_statuses()
    assert isinstance(started, int) and isinstance(completed, int)
    assert await event_tasks.geocode_event_coordinates("bad-uuid") is False
    assert await event_tasks.geocode_event_coordinates(str(uuid.uuid7())) is False

    organizer, _ = await create_mock_user()
    start_dt = datetime.now(UTC) + timedelta(days=3)
    event = Event(
        organizer_id=organizer.id,
        title="Geocode Me",
        description="Test geocoding task",
        game_title="Root",
        address="Khreshchatyk 22",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=start_dt,
        end_datetime=start_dt + timedelta(hours=3),
        min_players=2,
        max_players=4,
        current_confirmed=0,
        entry_cost=Decimal("0.00"),
        status=EventStatus.PUBLISHED,
    )
    db_session.add(event)
    await db_session.commit()
    try:
        with patch.object(
            event_tasks.GeocodingService,
            "geocode",
            new=AsyncMock(
                return_value=[
                    GeocodeResult(
                        display_name="Khreshchatyk 22, Kyiv",
                        address="Khreshchatyk 22",
                        lat=50.448,
                        lon=30.522,
                        city="Kyiv",
                    )
                ]
            ),
        ):
            ok = await event_tasks.geocode_event_coordinates(str(event.id))
        assert ok is True
        await db_session.refresh(event)
        assert event.lat == pytest.approx(50.448)
        assert event.lon == pytest.approx(30.522)
    finally:
        await db_session.execute(delete(Event).where(Event.id == event.id))
        await db_session.execute(delete(User).where(User.id == organizer.id))
        await db_session.commit()
