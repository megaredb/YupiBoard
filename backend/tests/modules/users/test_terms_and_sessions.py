import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_action_token, decode_token
from app.modules.auth.repository import ActionTokenRepository
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.bookings.repository import BookingRepository
from app.modules.bookings.service import BookingService
from app.modules.events.models import Event, EventStatus
from app.modules.events.repository import EventRepository
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.models import Notification
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.service import NotificationService
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_terms_acceptance_on_register_google_and_endpoint(
    async_client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    reg_email = f"tos_reg_{uuid.uuid4().hex[:8]}@example.com"
    google_email = f"tos_google_{uuid.uuid4().hex[:8]}@example.com"
    google_sub = f"sub_{uuid.uuid4().hex[:12]}"
    created_ids: list[uuid.UUID] = []

    try:
        with patch(
            "app.core.mail.MailService.send_verification_email", new=AsyncMock()
        ):
            reg_res = await async_client.post(
                "/api/v1/auth/register",
                json={
                    "email": reg_email,
                    "password": "StrongPassword123!",
                    "first_name": "Tos",
                    "last_name": "User",
                    "terms_version": "1.0",
                },
            )
        assert reg_res.status_code == 201
        reg_body = reg_res.json()
        created_ids.append(uuid.UUID(reg_body["user"]["id"]))
        assert reg_body["user"]["terms_version"] == "1.0"
        assert reg_body["user"]["terms_accepted_at"] is not None

        # Update terms version via POST /users/me/accept-terms
        accept_res = await async_client.post(
            "/api/v1/users/me/accept-terms",
            headers={"Authorization": f"Bearer {reg_body['access_token']}"},
            json={"terms_version": "1.1"},
        )
        assert accept_res.status_code == 200
        assert accept_res.json()["terms_version"] == "1.1"
        assert accept_res.json()["terms_accepted_at"] is not None

        # Google registration persists terms_version
        monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-google-client-id")
        fake_claims = {
            "aud": "test-google-client-id",
            "email": google_email,
            "email_verified": True,
            "sub": google_sub,
            "given_name": "Google",
            "family_name": "Player",
        }
        with patch(
            "app.modules.auth.service.google_id_token.verify_oauth2_token",
            return_value=fake_claims,
        ):
            google_res = await async_client.post(
                "/api/v1/auth/google",
                json={"id_token": "fake-google-token", "terms_version": "1.2"},
            )
        assert google_res.status_code == 200
        g_body = google_res.json()
        created_ids.append(uuid.UUID(g_body["user"]["id"]))
        assert g_body["user"]["terms_version"] == "1.2"
        assert g_body["user"]["terms_accepted_at"] is not None
    finally:
        if created_ids:
            await db_session.execute(delete(User).where(User.id.in_(created_ids)))
            await db_session.commit()


@pytest.mark.asyncio
async def test_session_version_invalidates_access_token_on_password_and_delete(
    async_client: AsyncClient, create_mock_user, db_session: AsyncSession
) -> None:
    user1, token1 = await create_mock_user(password="OldPassword123!")
    user2, token2 = await create_mock_user(password="OldPassword123!")
    user3, token3 = await create_mock_user(password="OldPassword123!")

    try:
        # 1. Change password invalidates existing access token immediately (BR-14)
        change_res = await async_client.post(
            "/api/v1/users/me/change-password",
            headers={"Authorization": f"Bearer {token1}"},
            json={"old_password": "OldPassword123!", "new_password": "NewPassword123!"},
        )
        assert change_res.status_code == 200
        me_after_change = await async_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {token1}"}
        )
        assert me_after_change.status_code == 401

        # 2. Password reset invalidates existing access token immediately (BR-14)
        action_repo = ActionTokenRepository(db_session)
        reset_token = create_action_token(
            subject=str(user2.id), action="reset_password"
        )
        payload = decode_token(reset_token, expected_type="reset_password")
        await action_repo.create(
            jti=payload["jti"],
            user_id=user2.id,
            token_type="reset_password",
            is_used=False,
            expires_at=datetime.fromtimestamp(payload["exp"], tz=UTC),
        )
        await db_session.commit()

        reset_res = await async_client.post(
            "/api/v1/auth/reset-password",
            json={"token": reset_token, "new_password": "ResetPassword123!"},
        )
        assert reset_res.status_code == 200
        me_after_reset = await async_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {token2}"}
        )
        assert me_after_reset.status_code == 401

        # 3. Soft delete invalidates access token & increments session_version
        del_res = await async_client.delete(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {token3}"}
        )
        assert del_res.status_code == 204
        me_after_delete = await async_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {token3}"}
        )
        assert me_after_delete.status_code == 401
        await db_session.refresh(user3)
        assert user3.session_version == 1
        assert user3.is_deleted is True

        # 4. Also check GET /users/me/violations returns empty page for clean user
        clean_user, clean_token = await create_mock_user()
        try:
            viol_res = await async_client.get(
                "/api/v1/users/me/violations",
                headers={"Authorization": f"Bearer {clean_token}"},
            )
            assert viol_res.status_code == 200
            assert viol_res.json()["total"] == 0
        finally:
            await db_session.execute(delete(User).where(User.id == clean_user.id))
            await db_session.commit()
    finally:
        await db_session.execute(
            delete(User).where(User.id.in_([user1.id, user2.id, user3.id]))
        )
        await db_session.commit()


@pytest.mark.asyncio
async def test_expire_unmarked_attendance_db_integration_marks_attended_and_notifies(
    create_mock_user, db_session: AsyncSession
) -> None:
    organizer, _ = await create_mock_user()
    player_old, _ = await create_mock_user()
    player_recent, _ = await create_mock_user()

    now = datetime.now(UTC)
    old_event = Event(
        organizer_id=organizer.id,
        title="Past Terraforming Mars",
        description="Ended 49h ago",
        game_title="Terraforming Mars",
        address="Main st 1",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=now - timedelta(hours=52),
        end_datetime=now - timedelta(hours=49),
        min_players=2,
        max_players=4,
        current_confirmed=1,
        entry_cost=Decimal("0.00"),
        status=EventStatus.COMPLETED,
    )
    recent_event = Event(
        organizer_id=organizer.id,
        title="Recent Dune Imperium",
        description="Ended 10h ago",
        game_title="Dune Imperium",
        address="Main st 2",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=now - timedelta(hours=13),
        end_datetime=now - timedelta(hours=10),
        min_players=2,
        max_players=4,
        current_confirmed=1,
        entry_cost=Decimal("0.00"),
        status=EventStatus.COMPLETED,
    )
    db_session.add_all([old_event, recent_event])
    await db_session.flush()

    old_booking = Booking(
        event_id=old_event.id,
        user_id=player_old.id,
        status=BookingStatus.CONFIRMED,
    )
    recent_booking = Booking(
        event_id=recent_event.id,
        user_id=player_recent.id,
        status=BookingStatus.CONFIRMED,
    )
    db_session.add_all([old_booking, recent_booking])
    await db_session.commit()

    try:
        service = BookingService(
            BookingRepository(db_session),
            EventRepository(db_session),
            notification_service=NotificationService(
                NotificationRepository(db_session)
            ),
        )
        updated = await service.expire_unmarked_attendance(now)
        await db_session.commit()

        assert updated >= 1
        await db_session.refresh(old_booking)
        await db_session.refresh(recent_booking)
        assert old_booking.status == BookingStatus.ATTENDED
        assert recent_booking.status == BookingStatus.CONFIRMED

        notifs = list(
            (
                await db_session.execute(
                    select(Notification).where(
                        Notification.user_id == player_old.id,
                        Notification.notification_type
                        == NotificationType.REVIEW_REMINDER,
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(notifs) == 1
        assert notifs[0].dedup_key == f"REVIEW_REMINDER_ATTENDED:{old_booking.id}"
    finally:
        await db_session.execute(
            delete(Notification).where(
                Notification.user_id.in_([player_old.id, player_recent.id])
            )
        )
        await db_session.execute(
            delete(Event).where(Event.id.in_([old_event.id, recent_event.id]))
        )
        await db_session.execute(
            delete(User).where(
                User.id.in_([organizer.id, player_old.id, player_recent.id])
            )
        )
        await db_session.commit()
