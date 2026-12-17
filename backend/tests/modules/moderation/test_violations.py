import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, Mock

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import RefreshToken
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.bookings.repository import BookingRepository
from app.modules.events.models import Event, EventStatus
from app.modules.events.repository import EventRepository
from app.modules.moderation.ban_service import BanManagementService
from app.modules.moderation.models import (
    AccountBan,
    AdminAuditLog,
    AuditActionType,
    Complaint,
    ComplaintStatus,
    UserViolation,
)
from app.modules.moderation.repository import (
    AccountBanRepository,
    AuditLogRepository,
    ComplaintRepository,
    UserViolationRepository,
)
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.models import Notification
from app.modules.users.enums import UserStatus
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


def _event(
    organizer_id: uuid.UUID,
    *,
    end_datetime: datetime,
    status: EventStatus = EventStatus.COMPLETED,
    current_confirmed: int = 0,
    promoted_to_datetime: datetime | None = None,
) -> Event:
    return Event(
        organizer_id=organizer_id,
        title="Catan night",
        description="A friendly board game event.",
        game_title="Catan",
        address="Main Street 1",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=end_datetime - timedelta(hours=3),
        end_datetime=end_datetime,
        min_players=1,
        max_players=4,
        current_confirmed=current_confirmed,
        entry_cost=Decimal("0.00"),
        status=status,
        is_verified=status != EventStatus.ON_MODERATION,
        is_deleted=False,
        promoted_to_datetime=promoted_to_datetime,
    )


async def _submit_complaint(
    client: AsyncClient,
    token: str,
    event_id: uuid.UUID,
) -> dict[str, object]:
    response = await client.post(
        "/api/v1/users/me/complaints",
        headers={"Authorization": f"Bearer {token}"},
        json={"event_id": str(event_id), "reason": "The organizer violated the rules."},
    )
    assert response.status_code == 201
    return response.json()


@pytest.mark.asyncio
async def test_three_confirmed_complaints_create_one_30_day_ban(
    async_client: AsyncClient,
    create_mock_user,
    db_session: AsyncSession,
) -> None:
    target, _ = await create_mock_user()
    author, author_token = await create_mock_user()
    _, admin_token = await create_mock_user(is_superuser=True)
    refresh_token = RefreshToken(
        token_hash=uuid.uuid4().hex * 2,
        user_id=target.id,
        expires_at=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(refresh_token)

    events: list[Event] = []
    for _ in range(3):
        event = _event(target.id, end_datetime=datetime.now(UTC) - timedelta(hours=1))
        db_session.add(event)
        await db_session.flush()
        await BookingRepository(db_session).create_booking(
            event.id, author.id, status=BookingStatus.CANCELLED_BY_PLAYER
        )
        events.append(event)
    await db_session.commit()

    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    for index, event in enumerate(events):
        complaint = await _submit_complaint(async_client, author_token, event.id)
        assert complaint["status"] == ComplaintStatus.PENDING
        resolved = await async_client.post(
            f"/api/v1/moderation/complaints/{complaint['id']}/resolve",
            headers=admin_headers,
            json={"status": ComplaintStatus.VIOLATION_CONFIRMED},
        )
        assert resolved.status_code == 200
        if index < 2:
            assert resolved.json()["ban"] is None
        else:
            ban = resolved.json()["ban"]
            assert ban["user_id"] == str(target.id)
            expiry = datetime.fromisoformat(ban["expires_at"])
            assert timedelta(days=29) < expiry - datetime.now(UTC) <= timedelta(days=30)

    await db_session.refresh(target)
    await db_session.refresh(refresh_token)
    assert target.status == UserStatus.BANNED
    assert target.session_version == 1
    assert refresh_token.revoked is True

    bans = (
        await db_session.scalars(
            select(AccountBan).where(
                AccountBan.user_id == target.id,
                AccountBan.is_active.is_(True),
            )
        )
    ).all()
    assert len(bans) == 1
    complaints = (
        await db_session.scalars(
            select(Complaint).where(
                Complaint.target_user_id == target.id,
                Complaint.status == ComplaintStatus.VIOLATION_CONFIRMED,
            )
        )
    ).all()
    assert len(complaints) == 3
    assert {complaint.ban_id for complaint in complaints} == {bans[0].id}
    assert await db_session.scalar(
        select(UserViolation.id).where(UserViolation.complaint_id == complaints[0].id)
    )
    assert await db_session.scalar(
        select(AdminAuditLog.id).where(
            AdminAuditLog.action_type == AuditActionType.USER_BANNED,
            AdminAuditLog.target_id == target.id,
        )
    )


@pytest.mark.asyncio
async def test_complaint_duplicate_booking_and_14_day_cutoff(
    async_client: AsyncClient,
    create_mock_user,
    db_session: AsyncSession,
) -> None:
    organizer, _ = await create_mock_user()
    author, author_token = await create_mock_user()
    recent_event = _event(
        organizer.id, end_datetime=datetime.now(UTC) - timedelta(hours=1)
    )
    old_event = _event(
        organizer.id, end_datetime=datetime.now(UTC) - timedelta(days=14, seconds=1)
    )
    rejected_event = _event(
        organizer.id, end_datetime=datetime.now(UTC) - timedelta(hours=1)
    )
    db_session.add_all([recent_event, old_event, rejected_event])
    await db_session.flush()
    booking_repo = BookingRepository(db_session)
    await booking_repo.create_booking(
        recent_event.id, author.id, status=BookingStatus.PENDING
    )
    await booking_repo.create_booking(
        old_event.id, author.id, status=BookingStatus.CONFIRMED
    )
    await booking_repo.create_booking(
        rejected_event.id, author.id, status=BookingStatus.REJECTED
    )
    await db_session.commit()

    created = await _submit_complaint(async_client, author_token, recent_event.id)
    duplicate = await async_client.post(
        "/api/v1/users/me/complaints",
        headers={"Authorization": f"Bearer {author_token}"},
        json={
            "event_id": str(recent_event.id),
            "reason": "A second report for the same event.",
        },
    )
    assert duplicate.status_code == 409

    too_old = await async_client.post(
        "/api/v1/users/me/complaints",
        headers={"Authorization": f"Bearer {author_token}"},
        json={"event_id": str(old_event.id), "reason": "The time limit has passed."},
    )
    assert too_old.status_code == 409
    rejected = await async_client.post(
        "/api/v1/users/me/complaints",
        headers={"Authorization": f"Bearer {author_token}"},
        json={
            "event_id": str(rejected_event.id),
            "reason": "A rejected booking is not eligible.",
        },
    )
    assert rejected.status_code == 403
    assert await db_session.get(Complaint, uuid.UUID(str(created["id"]))) is not None


@pytest.mark.asyncio
async def test_90_day_window_is_strict_and_excludes_linked_complaints(
    create_mock_user,
    db_session: AsyncSession,
) -> None:
    target, _ = await create_mock_user()
    author, _ = await create_mock_user()
    now = datetime.now(UTC)
    old_ban = AccountBan(
        user_id=target.id,
        admin_id=None,
        reason="Previous ban",
        issued_at=now - timedelta(days=120),
        expires_at=now - timedelta(days=90),
        is_active=False,
    )
    db_session.add(old_ban)
    await db_session.flush()
    complaints = [
        Complaint(
            author_id=author.id,
            target_user_id=target.id,
            target_entity="Event",
            target_id=uuid.uuid7(),
            reason="Confirmed report",
            status=ComplaintStatus.VIOLATION_CONFIRMED,
            resolved_at=now - timedelta(days=90),
        ),
        Complaint(
            author_id=author.id,
            target_user_id=target.id,
            target_entity="Event",
            target_id=uuid.uuid7(),
            reason="Confirmed report",
            status=ComplaintStatus.VIOLATION_CONFIRMED,
            resolved_at=now - timedelta(days=89),
        ),
        Complaint(
            author_id=author.id,
            target_user_id=target.id,
            target_entity="Event",
            target_id=uuid.uuid7(),
            reason="Already linked",
            status=ComplaintStatus.VIOLATION_CONFIRMED,
            resolved_at=now - timedelta(days=1),
            ban_id=old_ban.id,
        ),
    ]
    db_session.add_all(complaints)
    await db_session.commit()

    counted = await ComplaintRepository(db_session).get_counted_for_auto_ban(
        target.id, now
    )
    assert len(counted) == 1


@pytest.mark.asyncio
async def test_manual_ban_is_30_days_revokes_sessions_and_cannot_ban_admin(
    async_client: AsyncClient,
    create_mock_user,
    db_session: AsyncSession,
) -> None:
    target, target_token = await create_mock_user()
    admin, admin_token = await create_mock_user(is_superuser=True)
    admin_target, _ = await create_mock_user(is_superuser=True)
    refresh_token = RefreshToken(
        token_hash=uuid.uuid4().hex * 2,
        user_id=target.id,
        expires_at=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(refresh_token)
    await db_session.commit()
    headers = {"Authorization": f"Bearer {admin_token}"}

    banned = await async_client.post(
        f"/api/v1/moderation/users/{target.id}/bans",
        headers=headers,
        json={"reason": "Repeated policy violations"},
    )
    assert banned.status_code == 201
    ban = banned.json()
    expiry = datetime.fromisoformat(ban["expires_at"])
    issued = datetime.fromisoformat(ban["issued_at"])
    assert expiry - issued == timedelta(days=30)
    assert ban["admin_id"] == str(admin.id)
    assert (
        await async_client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {target_token}"},
        )
    ).status_code == 403
    await db_session.refresh(refresh_token)
    assert refresh_token.revoked is True

    repeated = await async_client.post(
        f"/api/v1/moderation/users/{target.id}/bans",
        headers=headers,
        json={"reason": "Second ban"},
    )
    assert repeated.status_code == 409

    profile_url = f"/api/v1/users/{target.id}"
    seen_by_admin = await async_client.get(profile_url, headers=headers)
    assert seen_by_admin.json()["is_banned"] is True
    seen_by_guest = await async_client.get(profile_url)
    assert seen_by_guest.json()["is_banned"] is False

    prohibited = await async_client.post(
        f"/api/v1/moderation/users/{admin_target.id}/bans",
        headers=headers,
        json={"reason": "Administrator protection"},
    )
    assert prohibited.status_code == 403
    assert prohibited.json()["detail"] == "Administrators cannot be banned"


@pytest.mark.asyncio
async def test_ban_effects_cancel_future_bookings_and_organizer_events(
    create_mock_user,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    banned_user, _ = await create_mock_user()
    player_event_organizer, _ = await create_mock_user()
    participant, _ = await create_mock_user()
    organizer_event_player, _ = await create_mock_user()
    now = datetime.now(UTC)
    try:
        player_event = _event(
            player_event_organizer.id,
            end_datetime=now + timedelta(days=2),
            status=EventStatus.PUBLISHED,
            current_confirmed=1,
        )
        organizer_event = _event(
            banned_user.id,
            end_datetime=now + timedelta(days=3),
            status=EventStatus.PUBLISHED,
            current_confirmed=1,
            promoted_to_datetime=now + timedelta(days=1),
        )
        db_session.add_all([player_event, organizer_event])
        await db_session.flush()
        booking_repo = BookingRepository(db_session)
        banned_booking = await booking_repo.create_booking(
            player_event.id, banned_user.id, BookingStatus.CONFIRMED
        )
        promoted_booking = Booking(
            event_id=player_event.id,
            user_id=participant.id,
            status=BookingStatus.WAITLIST,
            is_preapproved=True,
            preapproved_at=now,
        )
        db_session.add(promoted_booking)
        await db_session.flush()
        host_booking = await booking_repo.create_booking(
            organizer_event.id, organizer_event_player.id, BookingStatus.CONFIRMED
        )
        host_waiter = await booking_repo.create_booking(
            organizer_event.id, participant.id, BookingStatus.WAITLIST
        )
        ban = await AccountBanRepository(db_session).create(
            user_id=banned_user.id,
            admin_id=None,
            reason="Automatic ban",
            issued_at=now,
            expires_at=now + timedelta(days=30),
            is_active=True,
        )
        await db_session.commit()

        notification_service = Mock()
        notification_service.notify = AsyncMock()
        notification_service.notify_many = AsyncMock()
        publish = AsyncMock()
        monkeypatch.setattr(
            "app.modules.bookings.service.realtime_broker.publish_event_update", publish
        )
        monkeypatch.setattr(
            "app.modules.moderation.ban_service.realtime_broker.publish_event_update",
            publish,
        )
        service = BanManagementService(
            user_repo=UserRepository(db_session),
            ban_repo=AccountBanRepository(db_session),
            complaint_repo=ComplaintRepository(db_session),
            violation_repo=UserViolationRepository(db_session),
            audit_repo=AuditLogRepository(db_session),
            refresh_token_repo=RefreshTokenRepository(db_session),
            event_repo=EventRepository(db_session),
            booking_repo=booking_repo,
            notification_service=notification_service,
        )

        assert await service.process_pending_effects(now) >= 1
        await db_session.refresh(banned_booking)
        await db_session.refresh(promoted_booking)
        await db_session.refresh(host_booking)
        await db_session.refresh(host_waiter)
        await db_session.refresh(player_event)
        await db_session.refresh(organizer_event)
        await db_session.refresh(ban)

        assert banned_booking.status == BookingStatus.CANCELLED_BY_SYSTEM
        assert promoted_booking.status == BookingStatus.CONFIRMED
        assert player_event.current_confirmed == 1
        assert host_booking.status == BookingStatus.CANCELLED_BY_SYSTEM
        assert host_waiter.status == BookingStatus.CANCELLED_BY_SYSTEM
        assert organizer_event.status == EventStatus.CANCELLED
        assert organizer_event.current_confirmed == 0
        assert organizer_event.promoted_to_datetime is None
        assert ban.effects_processed_at is not None
    finally:
        await db_session.execute(
            delete(Event).where(
                Event.organizer_id.in_([player_event_organizer.id, banned_user.id])
            )
        )
        await db_session.execute(
            delete(User).where(
                User.id.in_(
                    [
                        banned_user.id,
                        player_event_organizer.id,
                        participant.id,
                        organizer_event_player.id,
                    ]
                )
            )
        )
        await db_session.commit()


@pytest.mark.asyncio
async def test_unban_does_not_restore_revoked_access_tokens(
    async_client: AsyncClient,
    create_mock_user,
    db_session: AsyncSession,
) -> None:
    target, token = await create_mock_user()
    admin, admin_token = await create_mock_user(is_superuser=True)
    try:
        response = await async_client.post(
            f"/api/v1/moderation/users/{target.id}/bans",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"reason": "Temporary policy suspension"},
        )
        assert response.status_code == 201
        ban_id = uuid.UUID(response.json()["id"])
        ban = await db_session.get(AccountBan, ban_id)
        await db_session.refresh(target)
        target.banned_until = datetime.now(UTC) - timedelta(seconds=1)
        assert ban is not None
        ban.expires_at = target.banned_until
        await db_session.commit()

        notification_service = Mock()
        notification_service.notify = AsyncMock()
        service = BanManagementService(
            user_repo=UserRepository(db_session),
            ban_repo=AccountBanRepository(db_session),
            complaint_repo=ComplaintRepository(db_session),
            violation_repo=UserViolationRepository(db_session),
            audit_repo=AuditLogRepository(db_session),
            refresh_token_repo=RefreshTokenRepository(db_session),
            event_repo=EventRepository(db_session),
            booking_repo=BookingRepository(db_session),
            notification_service=notification_service,
        )
        assert await service.expire_bans() >= 1
        await db_session.commit()

        await db_session.refresh(target)
        assert target.status == UserStatus.ACTIVE
        assert target.banned_until is None
        response = await async_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 401
    finally:
        await db_session.execute(delete(User).where(User.id.in_([target.id, admin.id])))
        await db_session.commit()


@pytest.mark.asyncio
async def test_complaint_queue_lists_names_strikes_and_searches(
    async_client: AsyncClient,
    create_mock_user,
    db_session: AsyncSession,
) -> None:
    target, _ = await create_mock_user(first_name="Olena", last_name="Host")
    author, author_token = await create_mock_user(
        first_name="Petro", last_name="Player"
    )
    _, admin_token = await create_mock_user(is_superuser=True)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    events: list[Event] = []
    for _ in range(2):
        event = _event(target.id, end_datetime=datetime.now(UTC) - timedelta(hours=1))
        db_session.add(event)
        await db_session.flush()
        await BookingRepository(db_session).create_booking(
            event.id, author.id, status=BookingStatus.CONFIRMED
        )
        events.append(event)
    await db_session.commit()

    first = await _submit_complaint(async_client, author_token, events[0].id)
    await _submit_complaint(async_client, author_token, events[1].id)
    resolved = await async_client.post(
        f"/api/v1/moderation/complaints/{first['id']}/resolve",
        headers=admin_headers,
        json={"status": ComplaintStatus.VIOLATION_CONFIRMED},
    )
    assert resolved.status_code == 200
    notices = (
        await db_session.scalars(
            select(Notification).where(
                Notification.user_id == target.id,
                Notification.notification_type
                == NotificationType.USER_VIOLATION_RECORDED,
            )
        )
    ).all()
    assert len(notices) == 1
    assert notices[0].metadata_payload["reason"] == first["reason"]

    response = await async_client.get(
        "/api/v1/moderation/complaints",
        headers=admin_headers,
        params={"status": ComplaintStatus.PENDING, "target_user_id": str(target.id)},
    )
    assert response.status_code == 200
    [item] = response.json()["items"]
    assert item["author_name"] == "Petro Player"
    assert item["target_user_name"] == "Olena Host"
    assert item["target_strikes"] == 1

    for query, expected in (("olena", 1), ("violated the rules", 1), ("nobody", 0)):
        searched = await async_client.get(
            "/api/v1/moderation/complaints",
            headers=admin_headers,
            params={"target_user_id": str(target.id), "q": query},
        )
        assert searched.status_code == 200
        assert searched.json()["total"] == expected


@pytest.mark.asyncio
async def test_banned_user_requests_carry_account_banned_code(
    async_client: AsyncClient,
    create_mock_user,
) -> None:
    banned, token = await create_mock_user(status=UserStatus.BANNED)

    response = await async_client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403
    assert response.json()["code"] == "account_banned"

    login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": banned.email, "password": "password123"},
    )
    assert login.status_code == 403
    assert login.json()["code"] == "account_banned"
    # The web/Android client reads the ban end from `extra.banned_until`.
    assert "banned_until" in login.json()["extra"]
    assert "banned_until" in response.json()["extra"]
