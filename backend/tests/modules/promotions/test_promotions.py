import hashlib
import hmac
import json
import time
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
    ServiceUnavailableException,
)
from app.main import app
from app.modules.events.models import Event, EventStatus
from app.modules.notifications.enums import NotificationType
from app.modules.payments.client import StripeClient
from app.modules.payments.datatypes import (
    CheckoutSessionData,
    RefundData,
    WebhookEvent,
)
from app.modules.payments.dependencies import get_stripe_client
from app.modules.payments.exceptions import (
    InvalidPaymentRequestError,
    InvalidWebhookSignatureError,
    PaymentProviderUnavailableError,
)
from app.modules.promotions.models import PromotionStatus, PromotionTransaction
from app.modules.promotions.schemas import MAX_PROMOTION_DAYS
from app.modules.promotions.service import PromotionService, paid_days
from app.modules.users.models import User

PRICE = settings.PROMOTION_PRICE_PER_DAY


def _user() -> User:
    return User(id=uuid.uuid7(), email=f"org_{uuid.uuid4().hex[:8]}@example.com")


def _event(
    organizer: User,
    *,
    starts_in: timedelta = timedelta(days=10),
    status: EventStatus = EventStatus.PUBLISHED,
    is_verified: bool = True,
    promoted_to: datetime | None = None,
) -> Event:
    start = datetime.now(UTC) + starts_in
    return Event(
        id=uuid.uuid7(),
        organizer_id=organizer.id,
        title="Catan night",
        start_datetime=start,
        end_datetime=start + timedelta(hours=4),
        status=status,
        is_verified=is_verified,
        is_deleted=False,
        promoted_to_datetime=promoted_to,
    )


def _transaction(
    event: Event,
    *,
    status: PromotionStatus = PromotionStatus.PENDING,
    amount: Decimal = Decimal("150.00"),
    promoted_until: datetime | None = None,
    checkout_expires_at: datetime | None = None,
) -> PromotionTransaction:
    return PromotionTransaction(
        id=uuid.uuid7(),
        organizer_id=event.organizer_id,
        event_id=event.id,
        amount=amount,
        currency="UAH",
        days=3,
        promoted_until=promoted_until or datetime.now(UTC) + timedelta(days=3),
        payment_gateway_id=f"cs_test_{uuid.uuid4().hex}",
        checkout_url="https://checkout.stripe.com/c/pay/cs_test",
        checkout_expires_at=checkout_expires_at,
        status=status,
    )


def _session(
    session_id: str,
    *,
    status: str = "complete",
    payment_status: str = "paid",
    amount_total: int = 15000,
) -> CheckoutSessionData:
    return CheckoutSessionData(
        id=session_id,
        url="https://checkout.stripe.com/c/pay/" + session_id,
        status=status,
        payment_status=payment_status,
        payment_intent_id="pi_test_1",
        amount_total=amount_total,
        currency="uah",
        client_reference_id=None,
        metadata={},
    )


def _apply_update(obj: Any, **kwargs: Any) -> Any:
    for key, value in kwargs.items():
        setattr(obj, key, value)
    return obj


async def _update(obj: Any, *, exclude_none: bool = True, **kwargs: Any) -> Any:
    return _apply_update(obj, **kwargs)


async def _create(**kwargs: Any) -> PromotionTransaction:
    return PromotionTransaction(**kwargs)


def _service(
    *,
    event: Event | None = None,
    pending: PromotionTransaction | None = None,
    transaction: PromotionTransaction | None = None,
) -> tuple[PromotionService, AsyncMock, AsyncMock, MagicMock, AsyncMock]:
    promotion_repo = AsyncMock()
    promotion_repo.create.side_effect = _create
    promotion_repo.update.side_effect = _update
    promotion_repo.lock_pending_for_event.return_value = pending
    promotion_repo.get_by_gateway_id.return_value = transaction
    promotion_repo.lock_by_id.return_value = transaction
    promotion_repo.get_by_id.return_value = transaction

    event_repo = AsyncMock()
    event_repo.get_by_id.return_value = event
    event_repo.lock_event.return_value = event
    event_repo.update.side_effect = _update

    stripe = MagicMock(spec=StripeClient)
    stripe.currency = "uah"
    stripe.create_checkout_session = AsyncMock(
        side_effect=lambda **kw: _session(
            "cs_test_new", status="open", payment_status="unpaid"
        )
    )
    stripe.expire_checkout_session = AsyncMock(
        side_effect=lambda session_id: _session(
            session_id, status="expired", payment_status="unpaid"
        )
    )
    stripe.retrieve_checkout_session = AsyncMock()
    stripe.refund = AsyncMock(
        return_value=RefundData(id="re_1", status="succeeded", amount=1, currency="uah")
    )

    notifications = AsyncMock()
    service = PromotionService(
        promotion_repo, event_repo, stripe, notification_service=notifications
    )
    return service, promotion_repo, event_repo, stripe, notifications


# Pricing


@pytest.mark.parametrize(
    ("duration", "expected"),
    [
        (timedelta(hours=1), 1),
        (timedelta(days=1), 1),
        (timedelta(days=1, seconds=1), 2),
        (timedelta(days=3), 3),
    ],
)
def test_paid_days_counts_started_day_as_full(
    duration: timedelta, expected: int
) -> None:
    start = datetime.now(UTC)
    assert paid_days(start, start + duration) == expected


@pytest.mark.asyncio
async def test_quote_prices_whole_days() -> None:
    user = _user()
    event = _event(user)
    service, *_ = _service(event=event)

    quote = await service.quote(event.id, user, 3)

    assert quote.days == 3
    assert quote.amount == PRICE * 3
    assert quote.currency == "UAH"
    assert quote.promoted_until == quote.promoted_from + timedelta(days=3)


@pytest.mark.asyncio
async def test_quote_ends_at_event_start() -> None:
    user = _user()
    event = _event(user, starts_in=timedelta(days=1, hours=5))
    service, *_ = _service(event=event)

    quote = await service.quote(event.id, user, 30)

    assert quote.promoted_until == event.start_datetime
    assert quote.days == 2
    assert quote.amount == PRICE * 2


@pytest.mark.asyncio
async def test_quote_same_day_event_pays_one_day() -> None:
    user = _user()
    event = _event(user, starts_in=timedelta(hours=3))
    service, *_ = _service(event=event)

    quote = await service.quote(event.id, user, 1)

    assert quote.promoted_until == event.start_datetime
    assert quote.days == 1


@pytest.mark.asyncio
async def test_quote_extension_pays_only_added_days() -> None:
    user = _user()
    now = datetime.now(UTC)
    current_end = now + timedelta(days=2)
    event = _event(user, promoted_to=current_end)
    service, *_ = _service(event=event)

    quote = await service.quote(event.id, user, 1)

    assert quote.promoted_from == current_end
    assert quote.promoted_until == current_end + timedelta(days=1)
    assert quote.days == 1
    assert quote.amount == PRICE


@pytest.mark.asyncio
async def test_quote_rejects_promotion_already_reaching_event_start() -> None:
    user = _user()
    event = _event(user, starts_in=timedelta(days=2))
    event.promoted_to_datetime = event.start_datetime
    service, *_ = _service(event=event)

    with pytest.raises(ConflictException, match="already promoted"):
        await service.quote(event.id, user, 1)


@pytest.mark.asyncio
async def test_quote_caps_extension_at_sixteen_day_horizon() -> None:
    user = _user()
    before = datetime.now(UTC)
    current_end = before + timedelta(days=10)
    event = _event(user, starts_in=timedelta(days=40), promoted_to=current_end)
    service, *_ = _service(event=event)

    quote = await service.quote(event.id, user, MAX_PROMOTION_DAYS)

    after = datetime.now(UTC)
    assert quote.promoted_from == current_end
    assert before + timedelta(days=16) <= quote.promoted_until
    assert quote.promoted_until <= after + timedelta(days=16)
    assert quote.days == 6


@pytest.mark.asyncio
async def test_quote_rejects_promotion_already_reaching_horizon() -> None:
    user = _user()
    event = _event(
        user,
        starts_in=timedelta(days=40),
        promoted_to=datetime.now(UTC) + timedelta(days=16, minutes=1),
    )
    service, *_ = _service(event=event)

    with pytest.raises(ConflictException, match="already promoted"):
        await service.quote(event.id, user, 1)


@pytest.mark.asyncio
async def test_quote_rejects_missing_event() -> None:
    service, *_ = _service(event=None)
    with pytest.raises(NotFoundException):
        await service.quote(uuid.uuid7(), _user(), 1)


@pytest.mark.asyncio
async def test_quote_rejects_not_owner() -> None:
    event = _event(_user())
    service, *_ = _service(event=event)
    with pytest.raises(ForbiddenException):
        await service.quote(event.id, _user(), 1)


@pytest.mark.parametrize(
    ("status", "is_verified"),
    [
        (EventStatus.ON_MODERATION, False),
        (EventStatus.REJECTED, False),
        (EventStatus.PUBLISHED, False),
        (EventStatus.CANCELLED, True),
        (EventStatus.COMPLETED, True),
    ],
)
@pytest.mark.asyncio
async def test_quote_rejects_not_promotable_event(
    status: EventStatus, is_verified: bool
) -> None:
    user = _user()
    event = _event(user, status=status, is_verified=is_verified)
    service, *_ = _service(event=event)

    with pytest.raises(BadRequestException, match="Only verified events"):
        await service.quote(event.id, user, 1)


@pytest.mark.asyncio
async def test_quote_rejects_started_event() -> None:
    user = _user()
    event = _event(user, starts_in=timedelta(hours=-1))
    service, *_ = _service(event=event)

    with pytest.raises(BadRequestException, match="Started or finished"):
        await service.quote(event.id, user, 1)


# Checkout


@pytest.mark.asyncio
async def test_start_checkout_creates_pending_transaction() -> None:
    user = _user()
    event = _event(user)
    service, promotion_repo, _, stripe, _ = _service(event=event)

    transaction = await service.start_checkout(event.id, user, 3)

    assert transaction.status == PromotionStatus.PENDING
    assert transaction.payment_gateway_id == "cs_test_new"
    assert transaction.amount == PRICE * 3
    assert transaction.checkout_url is not None
    kwargs = stripe.create_checkout_session.await_args.kwargs
    assert kwargs["amount_minor"] == int(PRICE * 3 * 100)
    assert kwargs["customer_email"] == user.email
    assert kwargs["client_reference_id"] == str(transaction.id)
    assert kwargs["metadata"]["transaction_id"] == str(transaction.id)
    promotion_repo.create.assert_awaited_once()


@pytest.mark.asyncio
async def test_start_checkout_provider_unavailable_records_nothing() -> None:
    user = _user()
    event = _event(user)
    service, promotion_repo, _, stripe, _ = _service(event=event)
    stripe.create_checkout_session.side_effect = PaymentProviderUnavailableError()

    with pytest.raises(ServiceUnavailableException):
        await service.start_checkout(event.id, user, 1)
    promotion_repo.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_start_checkout_reuses_matching_open_checkout() -> None:
    user = _user()
    event = _event(user)
    until = datetime.now(UTC) + timedelta(days=3)
    pending = _transaction(
        event,
        amount=PRICE * 3,
        promoted_until=until,
        checkout_expires_at=datetime.now(UTC) + timedelta(minutes=50),
    )
    service, promotion_repo, _, stripe, _ = _service(event=event, pending=pending)
    stripe.retrieve_checkout_session.return_value = _session(
        pending.payment_gateway_id, status="open", payment_status="unpaid"
    )

    transaction = await service.start_checkout(event.id, user, 3)

    assert transaction is pending
    stripe.create_checkout_session.assert_not_awaited()
    promotion_repo.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_start_checkout_replaces_different_open_checkout() -> None:
    user = _user()
    event = _event(user)
    pending = _transaction(
        event, checkout_expires_at=datetime.now(UTC) + timedelta(minutes=50)
    )
    service, _, _, stripe, _ = _service(event=event, pending=pending)

    transaction = await service.start_checkout(event.id, user, 5)

    stripe.expire_checkout_session.assert_awaited_once_with(pending.payment_gateway_id)
    assert pending.status == PromotionStatus.FAILED
    assert transaction is not pending
    assert transaction.status == PromotionStatus.PENDING


@pytest.mark.asyncio
async def test_start_checkout_conflicts_when_previous_checkout_was_paid() -> None:
    user = _user()
    event = _event(user)
    pending = _transaction(event)
    service, _, _, stripe, _ = _service(event=event, pending=pending)
    stripe.expire_checkout_session.side_effect = InvalidPaymentRequestError()
    stripe.retrieve_checkout_session.return_value = _session(pending.payment_gateway_id)

    with pytest.raises(ConflictException, match="being processed"):
        await service.start_checkout(event.id, user, 5)
    assert pending.status == PromotionStatus.PENDING
    stripe.create_checkout_session.assert_not_awaited()


@pytest.mark.asyncio
async def test_start_checkout_does_not_reuse_session_closed_in_stripe() -> None:
    user = _user()
    event = _event(user)
    until = datetime.now(UTC) + timedelta(days=3)
    pending = _transaction(
        event,
        amount=PRICE * 3,
        promoted_until=until,
        checkout_expires_at=datetime.now(UTC) + timedelta(minutes=50),
    )
    service, _, _, stripe, _ = _service(event=event, pending=pending)
    stripe.retrieve_checkout_session.return_value = _session(
        pending.payment_gateway_id, status="expired", payment_status="unpaid"
    )

    transaction = await service.start_checkout(event.id, user, 3)

    assert pending.status == PromotionStatus.FAILED
    assert transaction is not pending
    stripe.create_checkout_session.assert_awaited_once()


@pytest.mark.asyncio
async def test_start_checkout_reuse_conflicts_when_session_was_paid() -> None:
    user = _user()
    event = _event(user)
    until = datetime.now(UTC) + timedelta(days=3)
    pending = _transaction(
        event,
        amount=PRICE * 3,
        promoted_until=until,
        checkout_expires_at=datetime.now(UTC) + timedelta(minutes=50),
    )
    service, _, _, stripe, _ = _service(event=event, pending=pending)
    stripe.retrieve_checkout_session.return_value = _session(pending.payment_gateway_id)

    with pytest.raises(ConflictException, match="being processed"):
        await service.start_checkout(event.id, user, 3)
    assert pending.status == PromotionStatus.PENDING


@pytest.mark.asyncio
async def test_start_checkout_keeps_pending_when_old_session_is_still_open() -> None:
    user = _user()
    event = _event(user)
    pending = _transaction(event)
    service, promotion_repo, _, stripe, _ = _service(event=event, pending=pending)
    stripe.expire_checkout_session.side_effect = InvalidPaymentRequestError()
    stripe.retrieve_checkout_session.return_value = _session(
        pending.payment_gateway_id, status="open", payment_status="unpaid"
    )

    with pytest.raises(ServiceUnavailableException):
        await service.start_checkout(event.id, user, 5)
    assert pending.status == PromotionStatus.PENDING
    stripe.create_checkout_session.assert_not_awaited()
    promotion_repo.create.assert_not_awaited()


# Settlement


@pytest.mark.asyncio
async def test_settle_paid_session_promotes_event() -> None:
    user = _user()
    event = _event(user)
    transaction = _transaction(event)
    service, _, _, _, notifications = _service(event=event, transaction=transaction)

    result = await service.settle(_session(transaction.payment_gateway_id))

    assert result is transaction
    assert transaction.status == PromotionStatus.SUCCESS
    assert transaction.payment_intent_id == "pi_test_1"
    assert event.promoted_to_datetime == transaction.promoted_until
    sent = notifications.notify.await_args.args[0]
    assert sent.notification_type == NotificationType.PROMOTION_ACTIVATED
    assert sent.user_id == user.id


@pytest.mark.asyncio
async def test_settle_keeps_later_existing_promotion_end() -> None:
    user = _user()
    later = datetime.now(UTC) + timedelta(days=7)
    event = _event(user, promoted_to=later)
    transaction = _transaction(event)
    service, *_ = _service(event=event, transaction=transaction)

    await service.settle(_session(transaction.payment_gateway_id))

    assert event.promoted_to_datetime == later


@pytest.mark.asyncio
async def test_settle_is_idempotent() -> None:
    user = _user()
    event = _event(user)
    transaction = _transaction(event, status=PromotionStatus.SUCCESS)
    service, promotion_repo, event_repo, _, notifications = _service(
        event=event, transaction=transaction
    )

    await service.settle(_session(transaction.payment_gateway_id))

    promotion_repo.update.assert_not_awaited()
    event_repo.update.assert_not_awaited()
    notifications.notify.assert_not_awaited()


@pytest.mark.asyncio
async def test_settle_ignores_unpaid_session() -> None:
    service, promotion_repo, *_ = _service()

    result = await service.settle(
        _session("cs_x", status="complete", payment_status="unpaid")
    )

    assert result is None
    promotion_repo.get_by_gateway_id.assert_not_awaited()


@pytest.mark.asyncio
async def test_settle_unknown_session_is_ignored() -> None:
    service, _, event_repo, *_ = _service(transaction=None)

    assert await service.settle(_session("cs_unknown")) is None
    event_repo.lock_event.assert_not_awaited()


@pytest.mark.asyncio
async def test_settle_refunds_when_event_no_longer_eligible() -> None:
    user = _user()
    event = _event(user, status=EventStatus.CANCELLED)
    transaction = _transaction(event)
    service, _, event_repo, stripe, notifications = _service(
        event=event, transaction=transaction
    )

    await service.settle(_session(transaction.payment_gateway_id))

    stripe.refund.assert_awaited_once()
    assert stripe.refund.await_args.args == ("pi_test_1",)
    assert transaction.status == PromotionStatus.REFUNDED
    assert transaction.refund_id == "re_1"
    assert event.promoted_to_datetime is None
    event_repo.update.assert_not_awaited()
    sent = notifications.notify.await_args.args[0]
    assert sent.notification_type == NotificationType.PROMOTION_REFUNDED


@pytest.mark.asyncio
async def test_settle_refund_failure_keeps_transaction_pending() -> None:
    user = _user()
    transaction = _transaction(_event(user))
    # lock_event returns None: the event was deleted.
    service, _, _, stripe, _ = _service(event=None, transaction=transaction)
    stripe.refund.side_effect = PaymentProviderUnavailableError()

    with pytest.raises(ServiceUnavailableException):
        await service.settle(_session(transaction.payment_gateway_id))
    assert transaction.status == PromotionStatus.PENDING


@pytest.mark.asyncio
async def test_settle_paid_session_of_failed_transaction_still_promotes() -> None:
    user = _user()
    event = _event(user)
    transaction = _transaction(event, status=PromotionStatus.FAILED)
    service, *_ = _service(event=event, transaction=transaction)

    await service.settle(_session(transaction.payment_gateway_id))

    assert transaction.status == PromotionStatus.SUCCESS
    assert event.promoted_to_datetime == transaction.promoted_until


@pytest.mark.asyncio
async def test_settle_paid_session_of_failed_transaction_refunds_if_ineligible() -> (
    None
):
    user = _user()
    event = _event(user, status=EventStatus.CANCELLED)
    transaction = _transaction(event, status=PromotionStatus.FAILED)
    service, _, _, stripe, _ = _service(event=event, transaction=transaction)

    await service.settle(_session(transaction.payment_gateway_id))

    stripe.refund.assert_awaited_once()
    assert transaction.status == PromotionStatus.REFUNDED


@pytest.mark.asyncio
async def test_settle_refunded_transaction_is_not_refunded_twice() -> None:
    user = _user()
    transaction = _transaction(_event(user), status=PromotionStatus.REFUNDED)
    service, _, _, stripe, _ = _service(event=None, transaction=transaction)

    await service.settle(_session(transaction.payment_gateway_id))

    stripe.refund.assert_not_awaited()


# Webhook and reconciliation


@pytest.mark.asyncio
async def test_webhook_invalid_signature_is_bad_request() -> None:
    service, _, _, stripe, _ = _service()
    stripe.parse_webhook.side_effect = InvalidWebhookSignatureError()

    with pytest.raises(BadRequestException, match="signature"):
        await service.handle_webhook(b"{}", "t=1,v1=bad")


@pytest.mark.asyncio
async def test_webhook_expired_session_fails_transaction() -> None:
    user = _user()
    transaction = _transaction(_event(user))
    service, _, _, stripe, notifications = _service(transaction=transaction)
    stripe.parse_webhook.return_value = WebhookEvent(
        id="evt_1",
        type="checkout.session.expired",
        session=_session(transaction.payment_gateway_id, status="expired"),
    )

    await service.handle_webhook(b"{}", "sig")

    assert transaction.status == PromotionStatus.FAILED
    sent = notifications.notify.await_args.args[0]
    assert sent.notification_type == NotificationType.PROMOTION_FAILED


@pytest.mark.asyncio
async def test_webhook_completed_session_promotes_event() -> None:
    user = _user()
    event = _event(user)
    transaction = _transaction(event)
    service, _, _, stripe, _ = _service(event=event, transaction=transaction)
    stripe.parse_webhook.return_value = WebhookEvent(
        id="evt_1",
        type="checkout.session.completed",
        session=_session(transaction.payment_gateway_id),
    )

    await service.handle_webhook(b"{}", "sig")

    assert transaction.status == PromotionStatus.SUCCESS
    assert event.promoted_to_datetime == transaction.promoted_until


@pytest.mark.asyncio
async def test_webhook_ignores_unrelated_events() -> None:
    service, promotion_repo, _, stripe, _ = _service()
    stripe.parse_webhook.return_value = WebhookEvent(
        id="evt_1", type="charge.refunded", session=None
    )

    await service.handle_webhook(b"{}", "sig")

    promotion_repo.get_by_gateway_id.assert_not_awaited()


@pytest.mark.asyncio
async def test_reconcile_settles_paid_session() -> None:
    user = _user()
    event = _event(user)
    transaction = _transaction(event)
    service, _, _, stripe, _ = _service(event=event, transaction=transaction)
    stripe.retrieve_checkout_session.return_value = _session(
        transaction.payment_gateway_id
    )

    assert await service.reconcile(transaction.id) == PromotionStatus.SUCCESS
    assert event.promoted_to_datetime == transaction.promoted_until


@pytest.mark.asyncio
async def test_reconcile_fails_expired_session() -> None:
    transaction = _transaction(_event(_user()))
    service, _, _, stripe, _ = _service(transaction=transaction)
    stripe.retrieve_checkout_session.return_value = _session(
        transaction.payment_gateway_id, status="expired", payment_status="unpaid"
    )

    assert await service.reconcile(transaction.id) == PromotionStatus.FAILED


@pytest.mark.asyncio
async def test_reconcile_leaves_open_session_pending() -> None:
    transaction = _transaction(_event(_user()))
    service, _, _, stripe, _ = _service(transaction=transaction)
    stripe.retrieve_checkout_session.return_value = _session(
        transaction.payment_gateway_id, status="open", payment_status="unpaid"
    )

    assert await service.reconcile(transaction.id) is None
    assert transaction.status == PromotionStatus.PENDING


@pytest.mark.asyncio
async def test_get_for_user_hides_other_organizers_payments() -> None:
    transaction = _transaction(_event(_user()))
    service, *_ = _service(transaction=transaction)

    with pytest.raises(ForbiddenException):
        await service.get_for_user(transaction.id, _user())


# HTTP


def test_promotion_routes_are_registered() -> None:
    paths = app.openapi()["paths"]
    assert "get" in paths["/api/v1/promotions/events/{event_id}/quote"]
    assert "post" in paths["/api/v1/promotions/events/{event_id}"]
    assert "get" in paths["/api/v1/promotions/{transaction_id}"]
    # Stripe-only endpoint stays out of the generated client.
    assert "/api/v1/promotions/webhook" not in paths


def _signed(payload: bytes, secret: str) -> str:
    timestamp = int(time.time())
    digest = hmac.new(
        secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    return f"t={timestamp},v1={digest}"


def _stripe_event(event_type: str, obj: dict[str, Any]) -> bytes:
    return json.dumps(
        {"id": "evt_1", "object": "event", "type": event_type, "data": {"object": obj}}
    ).encode()


@pytest.mark.asyncio
async def test_webhook_endpoint_verifies_raw_body_signature(
    async_client: AsyncClient,
) -> None:
    secret = "whsec_test_endpoint"
    app.dependency_overrides[get_stripe_client] = lambda: StripeClient(
        secret_key="sk_test_x", webhook_secret=secret
    )
    forged = _stripe_event("checkout.session.completed", {"id": "cs_1"})
    # Unrelated event types are acknowledged without touching the database.
    unrelated = _stripe_event("customer.created", {"id": "cus_1"})
    try:
        rejected = await async_client.post(
            "/api/v1/promotions/webhook",
            content=forged,
            headers={"Stripe-Signature": _signed(forged, "whsec_other")},
        )
        unsigned = await async_client.post(
            "/api/v1/promotions/webhook", content=unrelated
        )
        accepted = await async_client.post(
            "/api/v1/promotions/webhook",
            content=unrelated,
            headers={"Stripe-Signature": _signed(unrelated, secret)},
        )
    finally:
        app.dependency_overrides.pop(get_stripe_client, None)

    assert rejected.status_code == 400
    assert unsigned.status_code == 400
    assert accepted.status_code == 200


@pytest.mark.parametrize("sort_by", [None, "title", "start_datetime", "cost"])
def test_catalog_ordering_keeps_promoted_events_first(sort_by: str | None) -> None:
    from sqlalchemy import select

    from app.modules.events.repository import EventRepository
    from app.modules.events.schemas import EventFilterParams

    filters = EventFilterParams(sort_by=sort_by)
    ordering = EventRepository(AsyncMock())._build_ordering(filters, None)
    sql = str(select(Event.id).order_by(*ordering).compile())

    assert sql.split("ORDER BY")[1].lstrip().startswith("CASE WHEN")
    assert "promoted_to_datetime" in sql.split("ORDER BY")[1].split(",")[0]
