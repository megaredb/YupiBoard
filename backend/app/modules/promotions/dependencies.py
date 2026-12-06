from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.events.dependencies import get_event_repository
from app.modules.events.repository import EventRepository
from app.modules.notifications.dependencies import get_notification_service
from app.modules.notifications.service import NotificationService
from app.modules.payments.client import StripeClient
from app.modules.payments.dependencies import get_stripe_client
from app.modules.promotions.repository import PromotionTransactionRepository
from app.modules.promotions.service import PromotionService


def get_promotion_repository(session: SessionDep) -> PromotionTransactionRepository:
    return PromotionTransactionRepository(session)


def get_promotion_service(
    promotion_repo: Annotated[
        PromotionTransactionRepository, Depends(get_promotion_repository)
    ],
    event_repo: Annotated[EventRepository, Depends(get_event_repository)],
    stripe_client: Annotated[StripeClient, Depends(get_stripe_client)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> PromotionService:
    return PromotionService(
        promotion_repo,
        event_repo,
        stripe_client,
        notification_service=notification_service,
    )
