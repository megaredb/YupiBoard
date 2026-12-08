import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenException
from app.modules.moderation.models import UserViolation
from app.modules.moderation.repository import (
    AuditLogRepository,
    UserViolationRepository,
)
from app.modules.moderation.violation_service import UserViolationService
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.models import Notification
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.service import NotificationService
from app.modules.users.enums import UserStatus
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


@pytest.mark.asyncio
@pytest.mark.parametrize(("recent_count", "expected_ban"), [(2, False), (3, True)])
async def test_auto_ban_threshold(
    recent_count: int,
    expected_ban: bool,
) -> None:
    target = User(
        id=uuid.uuid7(),
        email="target@example.com",
        status=UserStatus.ACTIVE,
        is_deleted=False,
    )
    admin = User(
        id=uuid.uuid7(),
        email="admin@example.com",
        status=UserStatus.ACTIVE,
        is_deleted=False,
    )
    violation = UserViolation(
        id=uuid.uuid7(),
        user_id=target.id,
        admin_id=admin.id,
        reason="Repeated harassment",
        created_at=datetime.now(UTC),
    )
    user_repo = Mock()
    user_repo.lock_by_id = AsyncMock(return_value=target)

    async def update_user(user: User, **fields: object) -> User:
        for field, value in fields.items():
            if field == "exclude_none":
                continue
            setattr(user, field, value)
        return user

    user_repo.update = AsyncMock(side_effect=update_user)
    violation_repo = Mock()
    violation_repo.create_violation = AsyncMock(return_value=violation)
    violation_repo.count_since = AsyncMock(return_value=recent_count)
    audit_repo = Mock()
    audit_repo.create_log = AsyncMock()
    notification_service = Mock()
    notification_service.notify = AsyncMock()
    token_repo = Mock()
    token_repo.revoke_all_for_user = AsyncMock()

    service = UserViolationService(
        user_repo=user_repo,
        violation_repo=violation_repo,
        audit_repo=audit_repo,
        notification_service=notification_service,
        token_repo=token_repo,
    )
    _violation, updated_user, count, auto_banned = await service.record_violation(
        target.id, admin, "Repeated harassment"
    )

    assert count == recent_count
    assert auto_banned is expected_ban
    assert updated_user.status == (
        UserStatus.BANNED if expected_ban else UserStatus.ACTIVE
    )
    assert user_repo.update.await_count == int(expected_ban)
    assert token_repo.revoke_all_for_user.await_count == int(expected_ban)
    assert notification_service.notify.await_count == 1 + int(expected_ban)


@pytest.mark.asyncio
async def test_administrator_cannot_receive_violation_or_be_banned() -> None:
    target_admin = User(
        id=uuid.uuid7(),
        email="other-admin@example.com",
        status=UserStatus.ACTIVE,
        is_superuser=True,
        is_deleted=False,
    )
    acting_admin = User(
        id=uuid.uuid7(),
        email="admin@example.com",
        status=UserStatus.ACTIVE,
        is_superuser=True,
        is_deleted=False,
    )
    user_repo = Mock()
    user_repo.lock_by_id = AsyncMock(return_value=target_admin)
    violation_repo = Mock()
    violation_repo.create_violation = AsyncMock()

    service = UserViolationService(
        user_repo=user_repo,
        violation_repo=violation_repo,
        audit_repo=Mock(),
        notification_service=Mock(),
    )

    with pytest.raises(ForbiddenException, match="Administrators cannot be banned"):
        await service.record_violation(target_admin.id, acting_admin, "Policy breach")
    violation_repo.create_violation.assert_not_awaited()


@pytest.mark.asyncio
async def test_manual_ban_is_not_changed_by_violation_threshold() -> None:
    target = User(
        id=uuid.uuid7(),
        email="manual-ban@example.com",
        status=UserStatus.BANNED,
        is_deleted=False,
    )
    admin = User(
        id=uuid.uuid7(),
        email="admin@example.com",
        status=UserStatus.ACTIVE,
        is_deleted=False,
    )
    violation = UserViolation(
        id=uuid.uuid7(),
        user_id=target.id,
        admin_id=admin.id,
        reason="Repeated harassment",
        created_at=datetime.now(UTC),
    )
    user_repo = Mock()
    user_repo.lock_by_id = AsyncMock(return_value=target)
    user_repo.update = AsyncMock()
    violation_repo = Mock()
    violation_repo.create_violation = AsyncMock(return_value=violation)
    violation_repo.count_since = AsyncMock(return_value=3)
    audit_repo = Mock()
    audit_repo.create_log = AsyncMock()
    notification_service = Mock()
    notification_service.notify = AsyncMock()

    service = UserViolationService(
        user_repo=user_repo,
        violation_repo=violation_repo,
        audit_repo=audit_repo,
        notification_service=notification_service,
    )
    _violation, updated_user, _count, auto_banned = await service.record_violation(
        target.id, admin, "Repeated harassment"
    )

    assert auto_banned is False
    assert updated_user.status == UserStatus.BANNED
    assert updated_user.banned_until is None
    user_repo.update.assert_not_awaited()


@pytest.mark.asyncio
async def test_auto_unban_clears_expiry_and_restores_active_status() -> None:
    auto_banned = User(
        id=uuid.uuid7(),
        email="temporary-ban@example.com",
        status=UserStatus.BANNED,
        banned_until=datetime.now(UTC) - timedelta(seconds=1),
        is_deleted=False,
    )
    user_repo = Mock()
    user_repo.lock_expired_auto_bans = AsyncMock(return_value=[auto_banned])

    async def update_user(user: User, **fields: object) -> User:
        for field, value in fields.items():
            if field == "exclude_none":
                continue
            setattr(user, field, value)
        return user

    user_repo.update = AsyncMock(side_effect=update_user)
    audit_repo = Mock()
    audit_repo.create_log = AsyncMock()
    notification_service = Mock()
    notification_service.notify = AsyncMock()
    service = UserViolationService(
        user_repo=user_repo,
        violation_repo=Mock(),
        audit_repo=audit_repo,
        notification_service=notification_service,
    )

    assert await service.unban_expired() == 1
    assert auto_banned.status == UserStatus.ACTIVE
    assert auto_banned.banned_until is None
    assert audit_repo.create_log.await_count == 1
    assert notification_service.notify.await_count == 1


@pytest.mark.asyncio
async def test_admin_records_violations_and_auto_ban_counts_rolling_window(
    async_client: AsyncClient,
    create_mock_user,
    db_session: AsyncSession,
) -> None:
    target, target_token = await create_mock_user()
    other_user, other_token = await create_mock_user()
    admin, admin_token = await create_mock_user(is_superuser=True)
    target_headers = {"Authorization": f"Bearer {target_token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    try:
        await UserViolationRepository(db_session).create_violation(
            user_id=target.id,
            admin_id=admin.id,
            reason="Outside the rolling window",
            created_at=datetime.now(UTC) - timedelta(days=31),
        )
        await db_session.commit()

        assert (
            await async_client.get(
                "/api/v1/moderation/violations", headers=other_headers
            )
        ).status_code == 403
        assert (
            await async_client.post(
                f"/api/v1/moderation/users/{target.id}/violations",
                headers=other_headers,
                json={"reason": "Repeated harassment"},
            )
        ).status_code == 403
        assert (
            await async_client.post(
                f"/api/v1/moderation/users/{target.id}/violations",
                headers=admin_headers,
                json={"reason": "no"},
            )
        ).status_code == 422

        for expected_recent_count in (1, 2):
            response = await async_client.post(
                f"/api/v1/moderation/users/{target.id}/violations",
                headers=admin_headers,
                json={"reason": "Repeated harassment"},
            )
            assert response.status_code == 201
            assert (
                response.json()["violations_in_last_30_days"] == expected_recent_count
            )
            assert response.json()["auto_banned"] is False

        own_history = await async_client.get(
            "/api/v1/users/me/violations", headers=target_headers
        )
        assert own_history.status_code == 200
        assert own_history.json()["total"] == 3
        assert (
            await async_client.get("/api/v1/users/me/violations", headers=other_headers)
        ).json()["total"] == 0

        third_response = await async_client.post(
            f"/api/v1/moderation/users/{target.id}/violations",
            headers=admin_headers,
            json={"reason": "Another repeated violation"},
        )
        assert third_response.status_code == 201
        result = third_response.json()
        assert result["violations_in_last_30_days"] == 3
        assert result["auto_banned"] is True
        assert result["violation"]["user_status"] == UserStatus.BANNED
        banned_until = datetime.fromisoformat(result["violation"]["banned_until"])
        assert (
            timedelta(days=29) < banned_until - datetime.now(UTC) <= timedelta(days=30)
        )

        admin_list = await async_client.get(
            "/api/v1/moderation/violations",
            params={"user_id": str(target.id)},
            headers=admin_headers,
        )
        assert admin_list.status_code == 200
        assert admin_list.json()["total"] == 4
        assert all(
            item["user_email"] == target.email for item in admin_list.json()["items"]
        )

        notifications = (
            await db_session.scalars(
                select(Notification).where(Notification.user_id == target.id)
            )
        ).all()
        notification_types = [item.notification_type for item in notifications]
        assert notification_types.count(NotificationType.USER_VIOLATION_RECORDED) == 3
        assert (
            notification_types.count(NotificationType.ACCOUNT_TEMPORARILY_BANNED) == 1
        )
    finally:
        await db_session.execute(
            delete(User).where(User.id.in_([target.id, other_user.id, admin.id]))
        )
        await db_session.commit()


@pytest.mark.asyncio
async def test_expired_auto_bans_are_removed_but_manual_bans_are_preserved(
    create_mock_user,
    db_session: AsyncSession,
) -> None:
    auto_banned, _ = await create_mock_user(status=UserStatus.BANNED)
    manual_banned, _ = await create_mock_user(status=UserStatus.BANNED)
    try:
        user_repo = UserRepository(db_session)
        await user_repo.update(
            auto_banned,
            banned_until=datetime.now(UTC) - timedelta(seconds=1),
        )
        await db_session.commit()

        service = UserViolationService(
            user_repo=user_repo,
            violation_repo=UserViolationRepository(db_session),
            audit_repo=AuditLogRepository(db_session),
            notification_service=NotificationService(
                NotificationRepository(db_session)
            ),
        )
        unbanned_count = await service.unban_expired()

        assert unbanned_count == 1
        await db_session.refresh(auto_banned)
        await db_session.refresh(manual_banned)
        assert auto_banned.status == UserStatus.ACTIVE
        assert auto_banned.banned_until is None
        assert manual_banned.status == UserStatus.BANNED
        assert manual_banned.banned_until is None
    finally:
        await db_session.execute(
            delete(User).where(User.id.in_([auto_banned.id, manual_banned.id]))
        )
        await db_session.commit()
