import hashlib
import hmac
import json
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
import stripe

from app.modules.payments.client import (
    InvalidPaymentRequestError,
    InvalidWebhookSignatureError,
    PaymentProviderError,
    PaymentProviderNotConfiguredError,
    PaymentProviderUnavailableError,
    StripeClient,
    _translate,
    to_minor_units,
)

WEBHOOK_SECRET = "whsec_test_secret"


def _signed(payload: bytes, secret: str = WEBHOOK_SECRET) -> str:
    timestamp = int(time.time())
    digest = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    return f"t={timestamp},v1={digest}"


def _client() -> StripeClient:
    return StripeClient(secret_key="sk_test_x", webhook_secret=WEBHOOK_SECRET)


def _event(event_type: str, obj: dict) -> bytes:
    return json.dumps(
        {
            "id": "evt_1",
            "object": "event",
            "type": event_type,
            "data": {"object": obj},
        }
    ).encode()


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (Decimal(50), 5000),
        (Decimal("49.99"), 4999),
        (Decimal("0.005"), 1),
        (Decimal(0), 0),
    ],
)
def test_to_minor_units(amount: Decimal, expected: int) -> None:
    assert to_minor_units(amount) == expected


def test_webhook_checkout_session_is_parsed() -> None:
    payload = _event(
        "checkout.session.completed",
        {
            "id": "cs_test_1",
            "object": "checkout.session",
            "status": "complete",
            "payment_status": "paid",
            "payment_intent": "pi_1",
            "amount_total": 5000,
            "currency": "uah",
            "client_reference_id": "tx-1",
            "metadata": {"transaction_id": "tx-1"},
        },
    )
    event = _client().parse_webhook(payload, _signed(payload))

    assert event.type == "checkout.session.completed"
    assert event.session is not None
    assert event.session.id == "cs_test_1"
    assert event.session.payment_intent_id == "pi_1"
    assert event.session.payment_status == "paid"
    assert event.session.metadata == {"transaction_id": "tx-1"}


def test_webhook_other_event_has_no_session() -> None:
    payload = _event("charge.refunded", {"id": "ch_1", "object": "charge"})
    event = _client().parse_webhook(payload, _signed(payload))

    assert event.type == "charge.refunded"
    assert event.session is None


def test_webhook_rejects_wrong_signature() -> None:
    payload = _event("checkout.session.completed", {"id": "cs_1"})
    with pytest.raises(InvalidWebhookSignatureError):
        _client().parse_webhook(payload, _signed(payload, secret="whsec_other"))


def test_webhook_rejects_tampered_payload() -> None:
    payload = _event("checkout.session.completed", {"id": "cs_1"})
    signature = _signed(payload)
    with pytest.raises(InvalidWebhookSignatureError):
        _client().parse_webhook(payload + b" ", signature)


def test_webhook_rejects_missing_signature() -> None:
    payload = _event("checkout.session.completed", {"id": "cs_1"})
    with pytest.raises(InvalidWebhookSignatureError):
        _client().parse_webhook(payload, None)


def test_webhook_without_secret_is_not_configured() -> None:
    with pytest.raises(PaymentProviderNotConfiguredError):
        StripeClient(secret_key="sk_test_x", webhook_secret="").parse_webhook(
            b"{}", "t=1,v1=x"
        )


@pytest.mark.asyncio
async def test_api_calls_without_key_are_not_configured() -> None:
    client = StripeClient(secret_key="", webhook_secret="")
    assert not client.is_configured
    with pytest.raises(PaymentProviderNotConfiguredError):
        await client.retrieve_checkout_session("cs_test_1")


_CHECKOUT = {
    "product_name": "p",
    "success_url": "https://a",
    "cancel_url": "https://b",
    "client_reference_id": "tx-1",
    "idempotency_key": "k",
}


@pytest.mark.asyncio
@pytest.mark.parametrize("amount", [0, -5])
async def test_checkout_rejects_non_positive_amount(amount: int) -> None:
    with pytest.raises(InvalidPaymentRequestError):
        await _client().create_checkout_session(amount_minor=amount, **_CHECKOUT)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "expires_at",
    [
        datetime.now() + timedelta(hours=1),  # naive
        datetime.now(UTC) + timedelta(minutes=5),  # too soon
        datetime.now(UTC) + timedelta(days=2),  # too late
    ],
)
async def test_checkout_rejects_bad_expires_at(expires_at: datetime) -> None:
    with pytest.raises(InvalidPaymentRequestError):
        await _client().create_checkout_session(
            amount_minor=100, expires_at=expires_at, **_CHECKOUT
        )


@pytest.mark.asyncio
async def test_refund_rejects_non_positive_amount() -> None:
    with pytest.raises(InvalidPaymentRequestError):
        await _client().refund("pi_1", idempotency_key="k", amount_minor=0)


def test_translate_error_classes() -> None:
    assert isinstance(
        _translate(stripe.AuthenticationError("bad key")),
        PaymentProviderNotConfiguredError,
    )
    assert isinstance(
        _translate(stripe.PermissionError("restricted")),
        PaymentProviderNotConfiguredError,
    )
    assert isinstance(
        _translate(stripe.RateLimitError("slow down")), PaymentProviderUnavailableError
    )
    generic = _translate(stripe.InvalidRequestError("No such session: cs_x", "id"))
    assert type(generic) is PaymentProviderError
    assert "cs_x" not in str(generic)
