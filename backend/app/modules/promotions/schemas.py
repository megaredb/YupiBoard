import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import AwareDatetime, BaseModel, ConfigDict

from app.modules.promotions.models import PromotionStatus


class PromotionCheckoutRequest(BaseModel):
    promoted_until: AwareDatetime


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
