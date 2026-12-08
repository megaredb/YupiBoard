import logging

from app.core.database import async_session_maker
from app.core.taskiq import broker
from app.modules.moderation.repository import (
    AuditLogRepository,
    UserViolationRepository,
)
from app.modules.moderation.violation_service import UserViolationService
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.service import NotificationService
from app.modules.users.repository import UserRepository

logger = logging.getLogger("yupiboard.moderation")


@broker.task(schedule=[{"cron": "* * * * *"}])
async def unban_expired_users() -> int:
    async with async_session_maker() as session, session.begin():
        service = UserViolationService(
            user_repo=UserRepository(session),
            violation_repo=UserViolationRepository(session),
            audit_repo=AuditLogRepository(session),
            notification_service=NotificationService(NotificationRepository(session)),
        )
        unbanned = await service.unban_expired()
    if unbanned:
        logger.info("Automatically unbanned %d users", unbanned)
    return unbanned
