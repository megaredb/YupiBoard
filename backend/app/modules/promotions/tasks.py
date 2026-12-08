import logging
from datetime import UTC, datetime, timedelta

from app.core.config import settings
from app.core.database import async_session_maker
from app.core.taskiq import broker
from app.modules.events.repository import EventRepository
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.service import NotificationService
from app.modules.payments.client import stripe_client
from app.modules.promotions.repository import PromotionTransactionRepository
from app.modules.promotions.service import PromotionService

logger = logging.getLogger("yupiboard.promotions")

RECONCILE_BATCH_SIZE = 50


@broker.task(schedule=[{"cron": "*/5 * * * *"}])
async def reconcile_pending_promotions() -> int:
    """Settles payments whose webhook never arrived (SRS 3.2.12.3 p.4, UC12 A3)."""
    created_before = datetime.now(UTC) - timedelta(
        minutes=settings.PROMOTION_RECONCILE_AFTER_MINUTES
    )
    async with async_session_maker() as session:
        transaction_ids = await PromotionTransactionRepository(
            session
        ).list_stale_pending_ids(created_before, RECONCILE_BATCH_SIZE)

    settled = 0
    for transaction_id in transaction_ids:
        # One transaction per payment, so a failure does not undo the others.
        try:
            async with async_session_maker() as session, session.begin():
                service = PromotionService(
                    PromotionTransactionRepository(session),
                    EventRepository(session),
                    stripe_client,
                    notification_service=NotificationService(
                        NotificationRepository(session)
                    ),
                )
                if await service.reconcile(transaction_id) is not None:
                    settled += 1
        except Exception:
            logger.exception("Reconciling promotion payment %s failed", transaction_id)
    if settled:
        logger.info("Reconciled %d pending promotion payments", settled)
    return settled
