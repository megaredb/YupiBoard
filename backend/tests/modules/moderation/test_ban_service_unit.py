import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock

import pytest

from app.core.exceptions import ConflictException, ForbiddenException
from app.modules.bookings.repository import BookingRepository
from app.modules.events.repository import EventRepository
from app.modules.moderation.ban_service import BanManagementService
from app.modules.moderation.models import AccountBan
from app.modules.notifications.service import NotificationService
from app.modules.users.enums import UserStatus
from app.modules.users.models import User


def _service(
    *,
    user_repo: Mock,
    ban_repo: Mock | None = None,
    complaint_repo: Mock | None = None,
    violation_repo: Mock | None = None,
    audit_repo: Mock | None = None,
    refresh_token_repo: Mock | None = None,
) -> BanManagementService:
    return BanManagementService(
        user_repo=user_repo,
        ban_repo=ban_repo or Mock(),
        complaint_repo=complaint_repo or Mock(),
        violation_repo=violation_repo or Mock(),
        audit_repo=audit_repo or Mock(),
        refresh_token_repo=refresh_token_repo or Mock(),
        event_repo=Mock(spec=EventRepository),
        booking_repo=Mock(spec=BookingRepository),
        notification_service=Mock(spec=NotificationService),
    )


@pytest.mark.asyncio
async def test_manual_ban_updates_account_revokes_tokens_and_closes_expired_ban() -> (
    None
):
    now = datetime.now(UTC)
    user = User(
        id=uuid.uuid7(),
        email="target@example.com",
        status=UserStatus.BANNED,
        banned_until=now - timedelta(minutes=1),
        session_version=4,
        is_deleted=False,
    )
    previous = AccountBan(
        id=uuid.uuid7(),
        user_id=user.id,
        admin_id=None,
        reason="Previous ban",
        issued_at=now - timedelta(days=30, minutes=1),
        expires_at=now - timedelta(minutes=1),
        is_active=True,
    )
    user_repo = Mock()
    user_repo.lock_by_id = AsyncMock(return_value=user)

    async def update_user(target: User, **values: object) -> User:
        for name, value in values.items():
            if name != "exclude_none":
                setattr(target, name, value)
        return target

    user_repo.update = AsyncMock(side_effect=update_user)
    ban_repo = Mock()
    ban_repo.lock_active_for_user = AsyncMock(return_value=previous)

    async def update_ban(ban: AccountBan, **values: object) -> AccountBan:
        for name, value in values.items():
            setattr(ban, name, value)
        return ban

    ban_repo.update = AsyncMock(side_effect=update_ban)
    ban_repo.create = AsyncMock(
        side_effect=lambda **values: AccountBan(id=uuid.uuid7(), **values)
    )
    audit_repo = Mock()
    audit_repo.create_log = AsyncMock()
    refresh_token_repo = Mock()
    refresh_token_repo.revoke_all_for_user = AsyncMock()
    service = _service(
        user_repo=user_repo,
        ban_repo=ban_repo,
        audit_repo=audit_repo,
        refresh_token_repo=refresh_token_repo,
    )
    admin = User(
        id=uuid.uuid7(),
        email="admin@example.com",
        is_superuser=True,
    )

    ban = await service.ban_user(user.id, admin, "Repeated policy violations")

    assert previous.is_active is False
    assert ban.is_active is True
    assert ban.expires_at - ban.issued_at == timedelta(days=30)
    assert user.status == UserStatus.BANNED
    assert user.banned_until == ban.expires_at
    assert user.session_version == 5
    refresh_token_repo.revoke_all_for_user.assert_awaited_once_with(user.id)
    assert audit_repo.create_log.await_count == 1


@pytest.mark.asyncio
async def test_already_banned_user_cannot_be_banned_again() -> None:
    user = User(
        id=uuid.uuid7(),
        email="target@example.com",
        status=UserStatus.BANNED,
        banned_until=datetime.now(UTC) + timedelta(days=2),
        is_deleted=False,
    )
    user_repo = Mock()
    user_repo.lock_by_id = AsyncMock(return_value=user)
    ban_repo = Mock()
    ban_repo.create = AsyncMock()
    service = _service(user_repo=user_repo, ban_repo=ban_repo)
    admin = User(id=uuid.uuid7(), email="admin@example.com", is_superuser=True)

    with pytest.raises(ConflictException, match="User is already banned"):
        await service.ban_user(user.id, admin, "Second ban")

    ban_repo.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_administrator_cannot_be_banned() -> None:
    administrator = User(
        id=uuid.uuid7(),
        email="admin@example.com",
        is_superuser=True,
        is_deleted=False,
    )
    user_repo = Mock()
    user_repo.lock_by_id = AsyncMock(return_value=administrator)
    ban_repo = Mock()
    ban_repo.lock_active_for_user = AsyncMock()
    ban_repo.create = AsyncMock()
    service = _service(user_repo=user_repo, ban_repo=ban_repo)
    admin = User(id=uuid.uuid7(), email="another-admin@example.com", is_superuser=True)

    with pytest.raises(ForbiddenException, match="Administrators cannot be banned"):
        await service.ban_user(administrator.id, admin, "Not permitted")

    ban_repo.create.assert_not_awaited()
