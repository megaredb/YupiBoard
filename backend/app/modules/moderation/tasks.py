import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_maker
from app.core.taskiq import broker
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.bookings.repository import BookingRepository
from app.modules.events.repository import EventRepository
from app.modules.moderation.ban_service import BanManagementService
from app.modules.moderation.repository import (
    AccountBanRepository,
    AuditLogRepository,
    ComplaintRepository,
    UserViolationRepository,
)
from app.modules.moderation.service import ModerationService
from app.modules.notifications.push_repository import PushDeviceRepository
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.service import NotificationService
from app.modules.users.repository import UserRepository

logger = logging.getLogger("yupiboard.moderation")


def _ban_management_service(session: AsyncSession) -> BanManagementService:
    return BanManagementService(
        user_repo=UserRepository(session),
        ban_repo=AccountBanRepository(session),
        complaint_repo=ComplaintRepository(session),
        violation_repo=UserViolationRepository(session),
        audit_repo=AuditLogRepository(session),
        refresh_token_repo=RefreshTokenRepository(session),
        event_repo=EventRepository(session),
        booking_repo=BookingRepository(session),
        notification_service=NotificationService(NotificationRepository(session)),
        push_device_repo=PushDeviceRepository(session),
    )


@broker.task(schedule=[{"cron": "* * * * *"}])
async def unban_expired_users() -> int:
    async with async_session_maker() as session, session.begin():
        unbanned = await _ban_management_service(session).expire_bans()
    if unbanned:
        logger.info("Automatically unbanned %d users", unbanned)
    return unbanned


@broker.task(schedule=[{"cron": "* * * * *"}])
async def process_pending_ban_effects() -> int:
    async with async_session_maker() as session, session.begin():
        processed = await _ban_management_service(session).process_pending_effects()
    if processed:
        logger.info("Processed side effects for %d account bans", processed)
    return processed


@broker.task(schedule=[{"cron": "* * * * *"}])
async def reject_expired_moderation_events() -> int:
    async with async_session_maker() as session, session.begin():
        service = ModerationService(
            event_repo=EventRepository(session),
            audit_repo=AuditLogRepository(session),
            notification_service=NotificationService(NotificationRepository(session)),
        )
        rejected = await service.reject_expired_moderation_events()
    # Published only after the commit, so listeners never see a rolled-back rejection.
    await service.publish_rejections(rejected)
    if rejected:
        logger.info("Auto-rejected %d expired moderation events", len(rejected))
    return len(rejected)
