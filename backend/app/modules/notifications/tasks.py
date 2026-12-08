import logging
from datetime import UTC, datetime
from typing import Any

from app.core.database import async_session_maker
from app.core.taskiq import broker
from app.modules.notifications.push_repository import PushDeviceRepository
from app.modules.notifications.push_sender import send_push_messages
from app.modules.notifications.push_service import PushDeviceService
from app.modules.notifications.reminders import EventReminderService
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.schemas import PushJob
from app.modules.notifications.service import NotificationService

logger = logging.getLogger("yupiboard.notifications")


@broker.task(schedule=[{"cron": "0 3 * * *"}])
async def purge_expired_notifications() -> int:
    async with async_session_maker() as session, session.begin():
        return await NotificationService(
            NotificationRepository(session)
        ).purge_expired()


@broker.task(schedule=[{"cron": "*/5 * * * *"}])
async def send_event_reminders() -> int:
    """Sends 24h and 2h upcoming event reminders (SRS 3.2.9)."""
    async with async_session_maker() as session, session.begin():
        service = EventReminderService(
            session,
            NotificationService(NotificationRepository(session)),
        )
        sent = await service.dispatch_due_reminders(datetime.now(UTC))
    if sent:
        logger.info("Sent %d upcoming event reminders", sent)
    return sent


@broker.task
async def send_push_notifications(jobs: list[dict[str, Any]]) -> int:
    """Delivers freshly stored notifications to the users' Android devices."""
    parsed = [PushJob.model_validate(job) for job in jobs]
    async with async_session_maker() as session:
        messages = await PushDeviceService(
            PushDeviceRepository(session)
        ).build_messages(parsed)
    if not messages:
        return 0
    dead_tokens = await send_push_messages(messages)
    if dead_tokens:
        async with async_session_maker() as session, session.begin():
            await PushDeviceService(PushDeviceRepository(session)).forget_tokens(
                dead_tokens
            )
    return len(messages) - len(dead_tokens)
