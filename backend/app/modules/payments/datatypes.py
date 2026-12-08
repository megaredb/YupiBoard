from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CheckoutSessionData:
    id: str
    url: str | None
    # open | complete | expired
    status: str | None
    # paid | unpaid | no_payment_required
    payment_status: str | None
    payment_intent_id: str | None
    amount_total: int | None
    currency: str | None
    client_reference_id: str | None
    metadata: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class RefundData:
    id: str
    status: str | None
    amount: int
    currency: str


@dataclass(frozen=True, slots=True)
class WebhookEvent:
    id: str
    type: str
    # Set for checkout.session.* events, None for every other event type.
    session: CheckoutSessionData | None
