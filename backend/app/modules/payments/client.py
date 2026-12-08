import logging
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import stripe

from app.core.config import settings
from app.modules.payments.constants import (
    MAX_SESSION_LIFETIME,
    MIN_SESSION_LIFETIME,
    MINOR_UNITS_PER_MAJOR,
)
from app.modules.payments.datatypes import CheckoutSessionData, RefundData, WebhookEvent
from app.modules.payments.exceptions import (
    InvalidPaymentRequestError,
    InvalidWebhookSignatureError,
    PaymentProviderError,
    PaymentProviderNotConfiguredError,
    PaymentProviderUnavailableError,
)

logger = logging.getLogger("yupiboard.payments")


def to_minor_units(amount: Decimal) -> int:
    return int(
        (amount * MINOR_UNITS_PER_MAJOR).to_integral_value(rounding=ROUND_HALF_UP)
    )


def _as_dict(obj: Any) -> dict[str, Any]:
    # Stripe SDK objects are not dicts (no .get), so convert them first.
    return obj.to_dict() if isinstance(obj, stripe.StripeObject) else dict(obj)


def _session_data(raw_session: Any) -> CheckoutSessionData:
    session = _as_dict(raw_session)
    payment_intent = session.get("payment_intent")
    if isinstance(payment_intent, Mapping):
        payment_intent = payment_intent.get("id")
    return CheckoutSessionData(
        id=session["id"],
        url=session.get("url"),
        status=session.get("status"),
        payment_status=session.get("payment_status"),
        payment_intent_id=payment_intent,
        amount_total=session.get("amount_total"),
        currency=session.get("currency"),
        client_reference_id=session.get("client_reference_id"),
        metadata=dict(session.get("metadata") or {}),
    )


def _translate(error: stripe.StripeError) -> PaymentProviderError:
    logger.warning(
        "Stripe request failed: %s (%s)", type(error).__name__, error.user_message
    )
    if isinstance(error, (stripe.AuthenticationError, stripe.PermissionError)):
        logger.error("Stripe rejected our credentials: %s", type(error).__name__)
        return PaymentProviderNotConfiguredError("Stripe credentials are invalid")
    if isinstance(
        error,
        (stripe.APIConnectionError, stripe.RateLimitError, stripe.APIError),
    ):
        return PaymentProviderUnavailableError("Payment provider is unavailable")
    return PaymentProviderError("Payment request failed")


def _require_positive(amount_minor: int) -> None:
    if amount_minor <= 0:
        raise InvalidPaymentRequestError("Amount must be positive")


def _expires_timestamp(expires_at: datetime) -> int:
    if expires_at.tzinfo is None:
        raise InvalidPaymentRequestError("expires_at must be timezone-aware")
    delta = expires_at - datetime.now(UTC)
    if not MIN_SESSION_LIFETIME <= delta <= MAX_SESSION_LIFETIME:
        raise InvalidPaymentRequestError(
            "expires_at must be between 30 minutes and 24 hours from now"
        )
    return int(expires_at.timestamp())


class StripeClient:
    def __init__(
        self,
        *,
        secret_key: str | None = None,
        webhook_secret: str | None = None,
        currency: str | None = None,
        timeout_seconds: float | None = None,
        max_network_retries: int | None = None,
    ) -> None:
        self._secret_key = (
            settings.STRIPE_SECRET_KEY if secret_key is None else secret_key
        )
        self._webhook_secret = (
            settings.STRIPE_WEBHOOK_SECRET if webhook_secret is None else webhook_secret
        )
        self.currency = (currency or settings.STRIPE_CURRENCY).lower()
        self._timeout = (
            settings.STRIPE_TIMEOUT_SECONDS
            if timeout_seconds is None
            else timeout_seconds
        )
        self._max_network_retries = (
            settings.STRIPE_MAX_NETWORK_RETRIES
            if max_network_retries is None
            else max_network_retries
        )
        self._client: stripe.StripeClient | None = None

    @property
    def is_configured(self) -> bool:
        return bool(self._secret_key)

    def _stripe_client(self) -> stripe.StripeClient:
        if not self.is_configured:
            raise PaymentProviderNotConfiguredError("Stripe is not configured")
        if self._client is None:
            self._client = stripe.StripeClient(
                self._secret_key,
                http_client=stripe.HTTPXClient(timeout=self._timeout),
                max_network_retries=self._max_network_retries,
            )
        return self._client

    async def create_checkout_session(
        self,
        *,
        amount_minor: int,
        product_name: str,
        success_url: str,
        cancel_url: str,
        client_reference_id: str,
        idempotency_key: str,
        description: str | None = None,
        customer_email: str | None = None,
        metadata: Mapping[str, str] | None = None,
        expires_at: datetime | None = None,
    ) -> CheckoutSessionData:
        """Creates a one-time payment Checkout session (Stripe-hosted page)."""
        _require_positive(amount_minor)
        product_data: dict[str, Any] = {"name": product_name}
        if description:
            product_data["description"] = description
        params: dict[str, Any] = {
            "mode": "payment",
            "success_url": success_url,
            "cancel_url": cancel_url,
            "client_reference_id": client_reference_id,
            "line_items": [
                {
                    "quantity": 1,
                    "price_data": {
                        "currency": self.currency,
                        "unit_amount": amount_minor,
                        "product_data": product_data,
                    },
                }
            ],
        }
        if metadata:
            params["metadata"] = dict(metadata)
        if customer_email:
            params["customer_email"] = customer_email
        if expires_at is not None:
            params["expires_at"] = _expires_timestamp(expires_at)
        try:
            session = await self._stripe_client().v1.checkout.sessions.create_async(
                params=params,  # ty: ignore[invalid-argument-type]
                options={"idempotency_key": idempotency_key},
            )
        except stripe.StripeError as error:
            raise _translate(error) from error
        return _session_data(session)

    async def retrieve_checkout_session(self, session_id: str) -> CheckoutSessionData:
        try:
            session = await self._stripe_client().v1.checkout.sessions.retrieve_async(
                session_id
            )
        except stripe.StripeError as error:
            raise _translate(error) from error
        return _session_data(session)

    async def expire_checkout_session(self, session_id: str) -> CheckoutSessionData:
        try:
            session = await self._stripe_client().v1.checkout.sessions.expire_async(
                session_id
            )
        except stripe.StripeError as error:
            raise _translate(error) from error
        return _session_data(session)

    async def refund(
        self,
        payment_intent_id: str,
        *,
        idempotency_key: str,
        amount_minor: int | None = None,
    ) -> RefundData:
        """Refunds a payment; the whole amount unless amount_minor is given."""
        params: dict[str, Any] = {"payment_intent": payment_intent_id}
        if amount_minor is not None:
            _require_positive(amount_minor)
            params["amount"] = amount_minor
        try:
            refund = await self._stripe_client().v1.refunds.create_async(
                params=params,  # ty: ignore[invalid-argument-type]
                options={"idempotency_key": idempotency_key},
            )
        except stripe.StripeError as error:
            raise _translate(error) from error
        data = _as_dict(refund)
        return RefundData(
            id=data["id"],
            status=data.get("status"),
            amount=data["amount"],
            currency=data["currency"],
        )

    def parse_webhook(self, payload: bytes, signature: str | None) -> WebhookEvent:
        """Verifies the Stripe-Signature header and returns the event.

        `payload` must be the raw request body: any re-serialisation breaks the signature.
        """
        if not self._webhook_secret:
            raise PaymentProviderNotConfiguredError("Stripe webhook is not configured")
        try:
            event = stripe.Webhook.construct_event(
                payload, signature, self._webhook_secret
            )
        except (ValueError, stripe.SignatureVerificationError) as error:
            raise InvalidWebhookSignatureError("Invalid webhook signature") from error
        event_type: str = event["type"]
        session = (
            _session_data(event["data"]["object"])
            if event_type.startswith("checkout.session.")
            else None
        )
        return WebhookEvent(id=event["id"], type=event_type, session=session)


stripe_client = StripeClient()
