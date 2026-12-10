import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.events.models import Event, EventStatus
from app.modules.events.repository import EventRepository
from app.modules.moderation.models import Complaint, ComplaintStatus
from app.modules.moderation.repository import AuditLogRepository
from app.modules.moderation.service import ModerationService
from app.modules.notifications.delivery_repository import NotificationDeliveryRepository
from app.modules.notifications.enums import NotificationType, PushLanguage
from app.modules.notifications.models import (
    DeliveryStatus,
    Notification,
    NotificationDelivery,
    PushDevice,
)
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.service import NotificationService
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_tos_gate_blocks_protected_until_accepted(
    async_client: AsyncClient, create_mock_user
) -> None:
    _user, token = await create_mock_user(terms_version="0.9")
    headers = {"Authorization": f"Bearer {token}"}

    # Public endpoint and /users/me remain accessible
    pub = await async_client.get("/api/v1/auth/terms")
    assert pub.status_code == 200
    assert pub.json()["current_terms_version"] == settings.CURRENT_TERMS_VERSION

    me = await async_client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200

    # Protected action is blocked until new Terms are accepted (SRS BR-23)
    blocked = await async_client.get("/api/v1/users/me/favorites", headers=headers)
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "terms_acceptance_required"

    # Accepting current version unblocks immediately
    accept = await async_client.post(
        "/api/v1/users/me/accept-terms",
        headers=headers,
        json={"terms_version": settings.CURRENT_TERMS_VERSION},
    )
    assert accept.status_code == 200

    unblocked = await async_client.get("/api/v1/users/me/favorites", headers=headers)
    assert unblocked.status_code == 200


@pytest.mark.asyncio
async def test_per_session_logout_and_refresh_reuse_revocation(
    async_client: AsyncClient, db_session: AsyncSession, create_mock_user
) -> None:
    user, _ = await create_mock_user(password="StrongPass123!")

    # Two independent sessions (device A and device B)
    login_a = await async_client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "StrongPass123!"},
    )
    login_b = await async_client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "StrongPass123!"},
    )
    assert login_a.status_code == 200 and login_b.status_code == 200
    access_a = login_a.json()["access_token"]
    refresh_a = login_a.json()["refresh_token"]
    access_b = login_b.json()["access_token"]
    refresh_b = login_b.json()["refresh_token"]

    # Register push device for device A
    push_tok = f"fcm-tok-{uuid.uuid4().hex}"
    reg_push = await async_client.put(
        "/api/v1/notifications/push-devices",
        headers={"Authorization": f"Bearer {access_a}"},
        json={"token": push_tok, "language": "en"},
    )
    assert reg_push.status_code == 204

    # Logout device A with push_token
    out = await async_client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access_a}"},
        json={"refresh_token": refresh_a, "push_token": push_tok},
    )
    assert out.status_code == 200

    # Device A's access token is immediately rejected (SRS BR-14), device B still works
    assert (
        await async_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {access_a}"}
        )
    ).status_code == 401
    assert (
        await async_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {access_b}"}
        )
    ).status_code == 200

    # Push device A was removed on logout
    remaining_push = await db_session.scalar(
        select(PushDevice).where(PushDevice.token == push_tok)
    )
    assert remaining_push is None

    # Reusing revoked refresh token A revokes ALL user sessions including device B (SRS BR-20)
    reuse = await async_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_a},
    )
    assert reuse.status_code == 401
    assert (
        await async_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_b},
        )
    ).status_code == 401
    assert (
        await async_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {access_b}"}
        )
    ).status_code == 401


@pytest.mark.asyncio
async def test_account_deletion_refused_during_started_event_and_attendance_window(
    async_client: AsyncClient, db_session: AsyncSession, create_mock_user
) -> None:
    org, org_token = await create_mock_user(password="OrgPass123!")
    player, player_token = await create_mock_user(password="PlayerPass123!")
    org_headers = {"Authorization": f"Bearer {org_token}"}
    player_headers = {"Authorization": f"Bearer {player_token}"}

    now = datetime.now(UTC)
    started_event = Event(
        organizer_id=org.id,
        title="Ongoing Table",
        description="Already started event",
        game_title="Dune",
        address="Secret Street 42",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=now - timedelta(hours=3),
        end_datetime=now - timedelta(hours=1),
        min_players=2,
        max_players=4,
        current_confirmed=1,
        entry_cost=Decimal("0.00"),
        status=EventStatus.COMPLETED,
        is_verified=True,
    )
    db_session.add(started_event)
    await db_session.flush()
    booking = Booking(
        event_id=started_event.id,
        user_id=player.id,
        status=BookingStatus.CONFIRMED,
    )
    complaint = Complaint(
        author_id=player.id,
        target_user_id=org.id,
        target_entity="Event",
        target_id=started_event.id,
        reason="Sensitive complaint free text",
        status=ComplaintStatus.PENDING,
    )
    db_session.add_all([booking, complaint])
    await db_session.commit()

    # Wrong password rejected
    bad_pw = await async_client.request(
        "DELETE",
        "/api/v1/users/me",
        headers=org_headers,
        json={"password": "WrongPassword!"},
    )
    assert bad_pw.status_code == 400

    # Both organizer and confirmed player refused while inside 48h attendance window (BR-19)
    assert (
        await async_client.request(
            "DELETE",
            "/api/v1/users/me",
            headers=org_headers,
            json={"password": "OrgPass123!"},
        )
    ).status_code == 409
    assert (
        await async_client.request(
            "DELETE",
            "/api/v1/users/me",
            headers=player_headers,
            json={"password": "PlayerPass123!"},
        )
    ).status_code == 409

    # Once attendance window (48h after Event End) has passed, both can delete
    started_event.end_datetime = now - timedelta(hours=50)
    db_session.add(started_event)
    await db_session.commit()

    assert (
        await async_client.request(
            "DELETE",
            "/api/v1/users/me",
            headers=player_headers,
            json={"password": "PlayerPass123!"},
        )
    ).status_code == 204
    assert (
        await async_client.request(
            "DELETE",
            "/api/v1/users/me",
            headers=org_headers,
            json={"password": "OrgPass123!"},
        )
    ).status_code == 204

    await db_session.refresh(complaint)
    await db_session.refresh(started_event)
    assert complaint.reason == "[removed]"
    assert started_event.address == "[removed]"
    assert started_event.description == "[removed]"


@pytest.mark.asyncio
async def test_atomic_ban_cancels_events_bookings_and_removes_push_devices(
    async_client: AsyncClient, db_session: AsyncSession, create_mock_user
) -> None:
    _admin, admin_token = await create_mock_user(is_superuser=True)
    target, _ = await create_mock_user()
    host, _ = await create_mock_user()
    waiter, _ = await create_mock_user()

    now = datetime.now(UTC)
    target_event = Event(
        organizer_id=target.id,
        title="Target Future Event",
        description="Should cancel on ban",
        game_title="Catan",
        address="Addr 1",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=now + timedelta(days=2),
        end_datetime=now + timedelta(days=2, hours=2),
        min_players=2,
        max_players=4,
        current_confirmed=0,
        entry_cost=Decimal("0.00"),
        status=EventStatus.PUBLISHED,
        is_verified=True,
    )
    host_event = Event(
        organizer_id=host.id,
        title="Host Event",
        description="Waitlist promotion test",
        game_title="Root",
        address="Addr 2",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=now + timedelta(days=3),
        end_datetime=now + timedelta(days=3, hours=2),
        min_players=1,
        max_players=1,
        current_confirmed=1,
        entry_cost=Decimal("0.00"),
        status=EventStatus.PUBLISHED,
        is_verified=True,
    )
    db_session.add_all([target_event, host_event])
    await db_session.flush()
    b_target = Booking(
        event_id=host_event.id, user_id=target.id, status=BookingStatus.CONFIRMED
    )
    b_waiter = Booking(
        event_id=host_event.id,
        user_id=waiter.id,
        status=BookingStatus.WAITLIST,
        is_preapproved=True,
        preapproved_at=now - timedelta(minutes=5),
    )
    device = PushDevice(
        user_id=target.id,
        token=f"ban-push-{uuid.uuid4().hex}",
        language=PushLanguage.EN,
    )
    db_session.add_all([b_target, b_waiter, device])
    await db_session.commit()

    # Manual ban applies all effects synchronously in the same operation (SRS BR-18)
    ban_res = await async_client.post(
        f"/api/v1/moderation/users/{target.id}/bans",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"reason": "Abusive conduct"},
    )
    assert ban_res.status_code == 201

    await db_session.refresh(target_event)
    await db_session.refresh(b_target)
    await db_session.refresh(b_waiter)
    assert target_event.status == EventStatus.CANCELLED
    assert b_target.status == BookingStatus.CANCELLED_BY_SYSTEM
    assert b_waiter.status == BookingStatus.CONFIRMED
    assert (
        await db_session.scalar(
            select(PushDevice).where(PushDevice.user_id == target.id)
        )
        is None
    )


@pytest.mark.asyncio
async def test_moderation_refuses_approval_after_start_and_auto_rejects_expired(
    async_client: AsyncClient, db_session: AsyncSession, create_mock_user
) -> None:
    _admin, admin_token = await create_mock_user(is_superuser=True)
    org, _ = await create_mock_user()

    now = datetime.now(UTC)
    past_ev_1 = Event(
        organizer_id=org.id,
        title="Past Mod Event 1",
        description="Already passed start",
        game_title="Wingspan",
        address="Addr 1",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=now - timedelta(minutes=10),
        end_datetime=now + timedelta(hours=2),
        min_players=2,
        max_players=4,
        current_confirmed=0,
        entry_cost=Decimal("0.00"),
        status=EventStatus.ON_MODERATION,
        is_verified=False,
    )
    past_ev_2 = Event(
        organizer_id=org.id,
        title="Past Mod Event 2",
        description="For scheduler auto-reject",
        game_title="Azul",
        address="Addr 2",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=now - timedelta(minutes=5),
        end_datetime=now + timedelta(hours=2),
        min_players=2,
        max_players=4,
        current_confirmed=0,
        entry_cost=Decimal("0.00"),
        status=EventStatus.ON_MODERATION,
        is_verified=False,
    )
    db_session.add_all([past_ev_1, past_ev_2])
    await db_session.commit()

    # Approving after start_datetime is refused and rejects the event (SRS 3.2.6 / BR-22)
    approve = await async_client.post(
        f"/api/v1/moderation/events/{past_ev_1.id}/approve",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert approve.status_code == 409
    await db_session.refresh(past_ev_1)
    assert past_ev_1.status == EventStatus.REJECTED
    assert past_ev_1.rejection_reason == "The event start time has passed"

    # Scheduler rejects remaining expired On_Moderation events
    mod_service = ModerationService(
        event_repo=EventRepository(db_session),
        audit_repo=AuditLogRepository(db_session),
        notification_service=NotificationService(NotificationRepository(db_session)),
    )
    rejected = await mod_service.reject_expired_moderation_events(now)
    await db_session.commit()
    assert any(event.id == past_ev_2.id for event in rejected)
    await db_session.refresh(past_ev_2)
    assert past_ev_2.status == EventStatus.REJECTED
    assert past_ev_2.rejection_reason == "Start time passed before moderation"


@pytest.mark.asyncio
async def test_maintenance_notices_public_and_admin_crud(
    async_client: AsyncClient, create_mock_user
) -> None:
    _admin, admin_token = await create_mock_user(is_superuser=True)
    _, user_token = await create_mock_user()

    now = datetime.now(UTC)
    payload = {
        "title": "Scheduled DB Upgrade",
        "message": "Maintenance between 03:00 and 05:00 Europe/Kyiv.",
        "starts_at": (now + timedelta(hours=24)).isoformat(),
        "ends_at": (now + timedelta(hours=26)).isoformat(),
        "is_active": True,
    }

    # Non-admin cannot create
    denied = await async_client.post(
        "/api/v1/maintenance",
        headers={"Authorization": f"Bearer {user_token}"},
        json=payload,
    )
    assert denied.status_code == 403

    # Admin creates
    created = await async_client.post(
        "/api/v1/maintenance",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=payload,
    )
    assert created.status_code == 201
    notice_id = created.json()["id"]

    # Public endpoint returns active notice
    public_list = await async_client.get("/api/v1/maintenance")
    assert public_list.status_code == 200
    assert any(item["id"] == notice_id for item in public_list.json())

    # Admin deactivates & deletes
    upd = await async_client.patch(
        f"/api/v1/maintenance/{notice_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert upd.status_code == 200
    assert upd.json()["is_active"] is False

    deleted = await async_client.delete(
        f"/api/v1/maintenance/{notice_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert deleted.status_code == 204


@pytest.mark.asyncio
async def test_notification_delivery_retry_schedule(
    db_session: AsyncSession, create_mock_user
) -> None:
    user, _ = await create_mock_user()
    device = PushDevice(
        user_id=user.id,
        token=f"retry-tok-{uuid.uuid4().hex}",
        language=PushLanguage.EN,
    )
    notif = Notification(
        user_id=user.id,
        notification_type=NotificationType.BOOKING_APPROVED,
        title="Confirmed",
        message="Seat confirmed",
    )
    db_session.add_all([device, notif])
    await db_session.flush()

    repo = NotificationDeliveryRepository(db_session)
    t0 = datetime.now(UTC)
    deliveries = await repo.create_for_notifications([notif], now=t0)
    assert len(deliveries) == 1
    d = deliveries[0]

    # Attempt 1 fails -> retry in 1 min
    await repo.record_failure(d, "temp error 1", now=t0)
    assert d.status == DeliveryStatus.PENDING
    assert d.attempts == 1
    assert d.next_attempt_at == t0 + timedelta(minutes=1)

    # Attempt 2 fails -> retry in 5 min
    t1 = t0 + timedelta(minutes=1)
    await repo.record_failure(d, "temp error 2", now=t1)
    assert d.status == DeliveryStatus.PENDING
    assert d.attempts == 2
    assert d.next_attempt_at == t1 + timedelta(minutes=5)

    # Attempt 3 fails -> retry in 15 min
    t2 = t1 + timedelta(minutes=5)
    await repo.record_failure(d, "temp error 3", now=t2)
    assert d.status == DeliveryStatus.PENDING
    assert d.attempts == 3
    assert d.next_attempt_at == t2 + timedelta(minutes=15)

    # Attempt 4 fails -> permanent Failed
    t3 = t2 + timedelta(minutes=15)
    await repo.record_failure(d, "temp error 4", now=t3)
    assert d.status == DeliveryStatus.FAILED
    assert d.attempts == 4
    assert d.next_attempt_at is None
    await db_session.commit()


@pytest.mark.asyncio
async def test_create_admin_script_creates_and_promotes(
    db_session: AsyncSession,
) -> None:
    from app.scripts.create_admin import create_or_promote_admin

    email = f"cli_admin_{uuid.uuid4().hex[:8]}@example.com"
    msg1 = await create_or_promote_admin(
        email=email,
        password="AdminPassword123!",
        first_name="CLI",
        last_name="Admin",
    )
    assert "Created" in msg1

    user = await db_session.scalar(select(User).where(User.email == email))
    assert user is not None
    assert user.is_superuser is True
    assert user.is_verified is True

    msg2 = await create_or_promote_admin(
        email=email,
        password="NewAdminPassword123!",
        first_name="CLI",
        last_name="Admin",
        update_password=True,
    )
    assert "Promoted" in msg2


@pytest.mark.asyncio
async def test_push_enqueue_waits_for_commit_discards_on_rollback_and_never_duplicates(
    db_session: AsyncSession,
    create_mock_user,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio
    from unittest.mock import AsyncMock, patch

    from app.modules.notifications import tasks as notification_tasks
    from app.modules.notifications.push_sender import PushMessageResult, PushSendOutcome
    from app.modules.notifications.repository import NotificationRepository
    from app.modules.notifications.schemas import NotificationCreate
    from app.modules.notifications.service import NotificationService
    from tests.conftest import TestSessionLocal

    monkeypatch.setattr(notification_tasks, "async_session_maker", TestSessionLocal)
    key_file = tmp_path / "firebase.json"
    key_file.write_text("{}")

    user, _ = await create_mock_user()
    user_id = user.id
    device = PushDevice(
        user_id=user_id,
        token=f"post-commit-tok-{uuid.uuid4().hex}",
        language=PushLanguage.EN,
    )
    db_session.add(device)
    await db_session.commit()

    service = NotificationService(
        NotificationRepository(db_session), realtime=AsyncMock()
    )

    with (
        patch.object(settings, "FIREBASE_CREDENTIALS_FILE", str(key_file)),
        patch(
            "app.modules.notifications.tasks.send_push_notifications.kiq",
            new_callable=AsyncMock,
        ) as kiq_mock,
    ):
        # 1. Rolled-back notification must NEVER enqueue a push.
        await service.notify(
            NotificationCreate(
                user_id=user_id,
                notification_type=NotificationType.EVENT_UPDATED,
                title="Rolled back",
                message="Should not enqueue",
            )
        )
        assert kiq_mock.await_count == 0
        await db_session.rollback()
        await asyncio.sleep(0)
        assert kiq_mock.await_count == 0

        # 2. Committed notification enqueues ONLY after commit.
        notif = await service.notify(
            NotificationCreate(
                user_id=user_id,
                notification_type=NotificationType.EVENT_APPROVED,
                title="Committed",
                message="Should enqueue once",
            )
        )
        notif_id = notif.id
        assert kiq_mock.await_count == 0
        await db_session.commit()
        await asyncio.sleep(0)
        assert kiq_mock.await_count == 1
        [jobs] = kiq_mock.await_args.args

    # 3. Running send_push_notifications twice must deliver exactly once (no fallback duplicate).
    with patch(
        "app.modules.notifications.tasks.send_push_messages_detailed",
        new=AsyncMock(
            return_value=PushSendOutcome(
                results=[PushMessageResult(sent=True)],
                dead_tokens=set(),
            )
        ),
    ) as send_mock:
        first_sent = await notification_tasks.send_push_notifications(jobs)
        second_sent = await notification_tasks.send_push_notifications(jobs)

    assert first_sent == 1
    assert second_sent == 0
    assert send_mock.await_count == 1

    delivery = await db_session.scalar(
        select(NotificationDelivery).where(
            NotificationDelivery.notification_id == notif_id
        )
    )
    assert delivery is not None
    assert delivery.status == DeliveryStatus.SENT


@pytest.mark.asyncio
async def test_push_batch_tracks_outcomes_per_message_and_preserves_uk_retry_copy(
    db_session: AsyncSession,
    create_mock_user,
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import AsyncMock, patch

    from app.modules.notifications import tasks as notification_tasks
    from app.modules.notifications.push_copy import PushCopy
    from app.modules.notifications.push_sender import PushMessageResult, PushSendOutcome
    from app.modules.notifications.repository import NotificationRepository
    from app.modules.notifications.schemas import NotificationCreate
    from app.modules.notifications.service import NotificationService
    from tests.conftest import TestSessionLocal

    monkeypatch.setattr(notification_tasks, "async_session_maker", TestSessionLocal)
    key_file = tmp_path / "firebase.json"
    key_file.write_text("{}")

    user, _ = await create_mock_user()
    device = PushDevice(
        user_id=user.id,
        token=f"same-device-tok-{uuid.uuid4().hex}",
        language=PushLanguage.UK,
    )
    db_session.add(device)
    await db_session.commit()

    service = NotificationService(
        NotificationRepository(db_session), realtime=AsyncMock()
    )
    with patch.object(settings, "FIREBASE_CREDENTIALS_FILE", None):
        n_ok = await service.notify(
            NotificationCreate(
                user_id=user.id,
                notification_type=NotificationType.EVENT_APPROVED,
                title="Event Approved",
                message="English fallback 1",
                push_copy=PushCopy(params={"event": "Catan"}),
            )
        )
        n_retry = await service.notify(
            NotificationCreate(
                user_id=user.id,
                notification_type=NotificationType.EVENT_APPROVED,
                title="Event Approved",
                message="English fallback 2",
                push_copy=PushCopy(params={"event": "Dune"}),
            )
        )
        n_ok_id = n_ok.id
        n_retry_id = n_retry.id
        await db_session.commit()

    captured_messages = []

    async def fake_send(messages):
        captured_messages.extend(messages)
        # First message succeeds, second fails transiently — both share the same device token!
        return PushSendOutcome(
            results=[
                PushMessageResult(sent=True),
                PushMessageResult(sent=False, error="FCM 503"),
            ],
            dead_tokens=set(),
        )

    with (
        patch.object(settings, "FIREBASE_CREDENTIALS_FILE", str(key_file)),
        patch(
            "app.modules.notifications.tasks.send_push_messages_detailed",
            side_effect=fake_send,
        ),
    ):
        sent_count = await notification_tasks.dispatch_pending_push_deliveries()

    assert sent_count == 1
    assert len(captured_messages) == 2
    # Localized Ukrainian copy preserved on cron dispatch!
    assert "Catan" in captured_messages[0].body
    assert "опубліковано" in captured_messages[0].body.lower()
    assert "Dune" in captured_messages[1].body
    assert "опубліковано" in captured_messages[1].body.lower()

    db_session.expire_all()
    d_ok = await db_session.scalar(
        select(NotificationDelivery).where(
            NotificationDelivery.notification_id == n_ok_id
        )
    )
    d_retry = await db_session.scalar(
        select(NotificationDelivery).where(
            NotificationDelivery.notification_id == n_retry_id
        )
    )
    assert d_ok is not None and d_ok.status == DeliveryStatus.SENT
    assert d_retry is not None and d_retry.status == DeliveryStatus.PENDING
    assert d_retry.attempts == 1
    assert d_retry.last_error == "FCM 503"
