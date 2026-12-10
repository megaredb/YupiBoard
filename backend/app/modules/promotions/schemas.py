import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.modules.promotions.models import PromotionStatus

# A promotion never reaches further than 16 days from now (counting already-paid days).
MAX_PROMOTION_DAYS = 16

PromotionDays = Annotated[int, Field(ge=1, le=MAX_PROMOTION_DAYS)]


class PromotionCheckoutRequest(BaseModel):
    days: PromotionDays


class PromotionQuote(BaseModel):
    event_id: uuid.UUID
    promoted_from: datetime
    promoted_until: datetime
    days: int
    price_per_day: Decimal
    amount: Decimal
    currency: str


class PromotionTransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_id: uuid.UUID
    organizer_id: uuid.UUID
    amount: Decimal
    currency: str
    days: int
    promoted_until: datetime
    status: PromotionStatus
    # Stripe-hosted payment page; only meaningful while the status is Pending.
    checkout_url: str | None
    checkout_expires_at: datetime | None
    created_at: datetime
    updated_at: datetime
