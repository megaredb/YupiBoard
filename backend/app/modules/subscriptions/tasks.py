import logging
import uuid

from app.core.database import async_session_maker
from app.core.taskiq import broker
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.service import NotificationService
from app.modules.subscriptions.service import FollowerNotificationService

logger = logging.getLogger("yupiboard.subscriptions")


@broker.task
async def notify_followers_of_new_event(event_id: str) -> int:
    """Notifies all followers of an organizer when their event is published (SRS 3.2.14)."""
    try:
        parsed_id = uuid.UUID(event_id)
    except ValueError:
        return 0

    async with async_session_maker() as session, session.begin():
        service = FollowerNotificationService(
            session,
            NotificationService(NotificationRepository(session)),
        )
        sent = await service.notify_followers_of_published_event(parsed_id)
    if sent:
        logger.info("Notified %d followers about published event %s", sent, parsed_id)
    return sent
