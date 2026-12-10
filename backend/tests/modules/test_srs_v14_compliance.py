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
    rejected_count = await mod_service.reject_expired_moderation_events(now)
    await db_session.commit()
    assert rejected_count >= 1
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
