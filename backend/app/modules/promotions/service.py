import logging
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
    ServiceUnavailableException,
)
from app.modules.events.models import Event, EventStatus
from app.modules.events.repository import EventRepository
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.push_copy import PushCopy
from app.modules.notifications.schemas import NotificationCreate
from app.modules.notifications.service import NotificationService
from app.modules.payments.client import StripeClient, to_minor_units
from app.modules.payments.datatypes import CheckoutSessionData
from app.modules.payments.exceptions import (
    InvalidWebhookSignatureError,
    PaymentProviderError,
    PaymentProviderNotConfiguredError,
    PaymentProviderUnavailableError,
)
from app.modules.promotions.models import PromotionStatus, PromotionTransaction
from app.modules.promotions.repository import PromotionTransactionRepository
from app.modules.promotions.schemas import MAX_PROMOTION_DAYS, PromotionQuote
from app.modules.users.enums import UserStatus
from app.modules.users.models import User

logger = logging.getLogger("yupiboard.promotions")

ONE_DAY = timedelta(days=1)
# An open checkout is handed out again instead of a new one while it stays payable this long.
CHECKOUT_REUSE_MARGIN = timedelta(minutes=5)

SESSION_SUCCEEDED_EVENTS = frozenset(
    {"checkout.session.completed", "checkout.session.async_payment_succeeded"}
)
SESSION_FAILED_EVENTS = frozenset(
    {"checkout.session.expired", "checkout.session.async_payment_failed"}
)

# A paid session for these is a repeat delivery: nothing more to do.
SETTLED_STATUSES = frozenset({PromotionStatus.SUCCESS, PromotionStatus.REFUNDED})

NOT_VERIFIED_MESSAGE = "Only verified events can be promoted"
PROVIDER_UNAVAILABLE_MESSAGE = "Payment provider is unavailable, try again later"


def paid_days(start: datetime, end: datetime) -> int:
    """Days between start and end; a started day counts as a full one (SRS 3.2.12)."""
    return -(-(end - start) // ONE_DAY)


def _format_date(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%d.%m.%Y %H:%M UTC")


def _is_eligible(
    event: Event | None,
    now: datetime,
    *,
    promoted_until: datetime | None = None,
    organizer: User | None = None,
) -> bool:
    if (
        event is None
        or event.is_deleted
        or event.status != EventStatus.PUBLISHED
        or not event.is_verified
        or event.start_datetime <= now
    ):
        return False
    if promoted_until is not None and promoted_until <= now:
        return False
    return not (
        organizer is not None
        and (organizer.status != UserStatus.ACTIVE or organizer.is_deleted)
    )


def _matches(
    pending: PromotionTransaction, quote: PromotionQuote, now: datetime
) -> bool:
    return (
        pending.checkout_url is not None
        and pending.days == quote.days
        and pending.amount == quote.amount
        and pending.promoted_until <= quote.promoted_until
        and pending.checkout_expires_at is not None
        and pending.checkout_expires_at > now + CHECKOUT_REUSE_MARGIN
    )


def _check_amount(
    transaction: PromotionTransaction, session: CheckoutSessionData
) -> None:
    expected = to_minor_units(transaction.amount)
    currency = (session.currency or "").upper()
    if session.amount_total != expected or currency != transaction.currency:
        # Amounts come from our own checkout, so a mismatch is a bug, not fraud.
        logger.error(
            "Promotion %s paid %s %s, expected %s %s",
            transaction.id,
            session.amount_total,
            currency,
            expected,
            transaction.currency,
        )


class PromotionService:
    def __init__(
        self,
        promotion_repo: PromotionTransactionRepository,
        event_repo: EventRepository,
        stripe_client: StripeClient,
        *,
        notification_service: NotificationService | None = None,
    ) -> None:
        self.promotion_repo = promotion_repo
        self.event_repo = event_repo
        self.stripe_client = stripe_client
        self.notification_service = notification_service

    # Organizer side

    async def quote(self, event_id: uuid.UUID, user: User, days: int) -> PromotionQuote:
        event = await self.event_repo.get_by_id(event_id)
        return self._quote_check(event, user, days, datetime.now(UTC))

    async def start_checkout(
        self, event_id: uuid.UUID, user: User, days: int
    ) -> PromotionTransaction:
        # The event row lock serialises concurrent checkouts of the same event.
        event = await self.event_repo.lock_event(event_id)
        now = datetime.now(UTC)
        quote = self._quote_check(event, user, days, now)

        pending = await self.promotion_repo.lock_pending_for_event(event_id)
        if pending is not None:
            if _matches(pending, quote, now):
                # Our record may be stale (e.g. Stripe closed the session meanwhile).
                session = await self._retrieve_or_unavailable(
                    pending.payment_gateway_id
                )
                if session.status == "open":
                    return pending
                await self._close_pending(pending, session)
            else:
                await self._discard_pending(pending)

        transaction_id = uuid.uuid7()
        expires_at = now + timedelta(minutes=settings.PROMOTION_CHECKOUT_TTL_MINUTES)
        event_url = f"{settings.FRONTEND_URL}/events/{event_id}"
        try:
            session = await self.stripe_client.create_checkout_session(
                amount_minor=to_minor_units(quote.amount),
                product_name="Event promotion",
                description=(
                    f"{quote.days} day(s) on top for the event until "
                    f"{_format_date(quote.promoted_until)}"
                ),
                success_url=(
                    f"{event_url}?promotion=success&transaction_id={transaction_id}"
                ),
                cancel_url=f"{event_url}?promotion=cancelled",
                client_reference_id=str(transaction_id),
                idempotency_key=f"promotion-checkout-{transaction_id}",
                customer_email=user.email,
                metadata={
                    "transaction_id": str(transaction_id),
                    "event_id": str(event_id),
                },
                expires_at=expires_at,
            )
        except PaymentProviderError as error:
            logger.warning("Could not start a promotion checkout: %s", error)
            raise ServiceUnavailableException(PROVIDER_UNAVAILABLE_MESSAGE) from error

        return await self.promotion_repo.create(
            id=transaction_id,
            organizer_id=user.id,
            event_id=event_id,
            amount=quote.amount,
            currency=quote.currency,
            days=quote.days,
            promoted_until=quote.promoted_until,
            payment_gateway_id=session.id,
            checkout_url=session.url,
            checkout_expires_at=expires_at,
            status=PromotionStatus.PENDING,
        )

    async def get_for_user(
        self, transaction_id: uuid.UUID, user: User
    ) -> PromotionTransaction:
        transaction = await self.promotion_repo.get_by_id(transaction_id)
        if transaction is None:
            raise NotFoundException("Payment not found")
        if transaction.organizer_id != user.id and not user.is_superuser:
            raise ForbiddenException("You can view only your own payments")
        return transaction

    # Provider side

    async def handle_webhook(self, payload: bytes, signature: str | None) -> None:
        try:
            event = self.stripe_client.parse_webhook(payload, signature)
        except InvalidWebhookSignatureError as error:
            raise BadRequestException("Invalid webhook signature") from error
        except PaymentProviderNotConfiguredError as error:
            raise ServiceUnavailableException("Payments are not configured") from error

        if event.session is None:
            return
        if event.type in SESSION_SUCCEEDED_EVENTS:
            await self.settle(event.session)
        elif event.type in SESSION_FAILED_EVENTS:
            await self._settle_failed(event.session.id)

    async def reconcile(self, transaction_id: uuid.UUID) -> PromotionStatus | None:
        transaction = await self.promotion_repo.get_by_id(transaction_id)
        if transaction is None or transaction.status != PromotionStatus.PENDING:
            return None
        try:
            session = await self.stripe_client.retrieve_checkout_session(
                transaction.payment_gateway_id
            )
        except PaymentProviderError as error:
            logger.warning("Could not reconcile payment %s: %s", transaction_id, error)
            return None
        if session.status == "expired":
            settled = await self._settle_failed(session.id)
        else:
            settled = await self.settle(session)
        return settled.status if settled is not None else None

    async def settle(self, session: CheckoutSessionData) -> PromotionTransaction | None:
        if session.status != "complete" or session.payment_status != "paid":
            return None
        found = await self.promotion_repo.get_by_gateway_id(session.id)
        if found is None:
            logger.warning("Paid Stripe session %s matches no promotion", session.id)
            return None
        # Same lock order as start_checkout: the event first, then the transaction.
        event = await self.event_repo.lock_event(found.event_id)
        transaction = await self.promotion_repo.lock_by_id(found.id)
        if transaction is None or transaction.status in SETTLED_STATUSES:
            return transaction
        _check_amount(transaction, session)

        organizer: User | None = None
        if event is not None:
            session_obj = getattr(self.event_repo, "session", None)
            if isinstance(session_obj, AsyncSession):
                organizer = await session_obj.get(User, event.organizer_id)

        if event is not None and _is_eligible(
            event,
            datetime.now(UTC),
            promoted_until=transaction.promoted_until,
            organizer=organizer,
        ):
            return await self._activate(transaction, event, session)
        return await self._refund(transaction, event, session)

    # Helpers

    def _quote_check(
        self,
        event: Event | None,
        user: User,
        days: int,
        now: datetime,
    ) -> PromotionQuote:
        if event is None or event.is_deleted:
            raise NotFoundException("Event not found")
        if event.organizer_id != user.id:
            raise ForbiddenException("Only the event organizer can promote this event")
        if event.status != EventStatus.PUBLISHED or not event.is_verified:
            raise BadRequestException(NOT_VERIFIED_MESSAGE)
        if event.start_datetime <= now:
            raise BadRequestException("Started or finished events cannot be promoted")

        current_end = event.promoted_to_datetime
        promoted_from = current_end if current_end and current_end > now else now
        # A promotion never reaches past the 16-day horizon from now, counted in whole days,
        # and never outlasts the event start, where the last day may be shorter.
        horizon_days = max(
            (now + MAX_PROMOTION_DAYS * ONE_DAY - promoted_from) // ONE_DAY, 0
        )
        limit = min(event.start_datetime, promoted_from + horizon_days * ONE_DAY)
        if promoted_from >= limit:
            if limit == event.start_datetime:
                raise ConflictException(
                    "Event is already promoted until it starts; "
                    "the promotion cannot be extended"
                )
            raise ConflictException(
                f"Event is already promoted for the maximum {MAX_PROMOTION_DAYS} days "
                "ahead; the promotion cannot be extended yet"
            )
        promoted_until = min(promoted_from + days * ONE_DAY, limit)
        days = paid_days(promoted_from, promoted_until)
        price_per_day = settings.PROMOTION_PRICE_PER_DAY
        return PromotionQuote(
            event_id=event.id,
            promoted_from=promoted_from,
            promoted_until=promoted_until,
            days=days,
            price_per_day=price_per_day,
            amount=(price_per_day * days).quantize(Decimal("0.01")),
            currency=self.stripe_client.currency.upper(),
        )

    async def _discard_pending(self, pending: PromotionTransaction) -> None:
        try:
            session = await self.stripe_client.expire_checkout_session(
                pending.payment_gateway_id
            )
        except PaymentProviderUnavailableError as error:
            raise ServiceUnavailableException(PROVIDER_UNAVAILABLE_MESSAGE) from error
        except PaymentProviderError:
            # Stripe refuses to expire a session that is already paid or expired.
            session = await self._retrieve_or_unavailable(pending.payment_gateway_id)
        await self._close_pending(pending, session)

    async def _close_pending(
        self, pending: PromotionTransaction, session: CheckoutSessionData
    ) -> None:
        """Marks a pending payment failed, but only once Stripe confirms it is closed."""
        if session.status == "complete":
            raise ConflictException(
                "The previous payment for this event is being processed, "
                "try again in a minute"
            )
        if session.status != "expired":
            # Still payable: failing it here would let a later payment go unnoticed.
            raise ServiceUnavailableException(PROVIDER_UNAVAILABLE_MESSAGE)
        await self.promotion_repo.update(pending, status=PromotionStatus.FAILED)

    async def _retrieve_or_unavailable(self, session_id: str) -> CheckoutSessionData:
        try:
            return await self.stripe_client.retrieve_checkout_session(session_id)
        except PaymentProviderError as error:
            raise ServiceUnavailableException(PROVIDER_UNAVAILABLE_MESSAGE) from error

    async def _activate(
        self,
        transaction: PromotionTransaction,
        event: Event,
        session: CheckoutSessionData,
    ) -> PromotionTransaction:
        current_end = event.promoted_to_datetime
        promoted_until = (
            current_end
            if current_end and current_end > transaction.promoted_until
            else transaction.promoted_until
        )
        await self.event_repo.update(event, promoted_to_datetime=promoted_until)
        transaction = await self.promotion_repo.update(
            transaction,
            status=PromotionStatus.SUCCESS,
            payment_intent_id=session.payment_intent_id,
        )
        formatted_until = _format_date(promoted_until)
        await self._notify(
            transaction,
            NotificationType.PROMOTION_ACTIVATED,
            "Event Promoted",
            f"Event {event.title} is promoted until {formatted_until}.",
            push_copy=PushCopy(params={"event": event.title}),
            extra_metadata={
                "event_title": event.title,
                "promoted_until": promoted_until.astimezone(UTC).isoformat(),
            },
        )
        return transaction

    async def _refund(
        self,
        transaction: PromotionTransaction,
        event: Event | None,
        session: CheckoutSessionData,
    ) -> PromotionTransaction:
        if session.payment_intent_id is None:
            logger.error("Paid session %s has no payment intent", session.id)
            return transaction
        try:
            refund = await self.stripe_client.refund(
                session.payment_intent_id,
                idempotency_key=f"promotion-refund-{transaction.id}",
            )
        except PaymentProviderError as error:
            # Rolled back with the request; Stripe redelivers the webhook later.
            logger.error("Refund of promotion %s failed: %s", transaction.id, error)
            raise ServiceUnavailableException(PROVIDER_UNAVAILABLE_MESSAGE) from error
        transaction = await self.promotion_repo.update(
            transaction,
            status=PromotionStatus.REFUNDED,
            payment_intent_id=session.payment_intent_id,
            refund_id=refund.id,
        )
        title = event.title if event is not None else "your event"
        await self._notify(
            transaction,
            NotificationType.PROMOTION_REFUNDED,
            "Promotion Refunded",
            f"The event {title} can no longer be promoted, "
            "so the payment has been refunded.",
            push_copy=PushCopy(params={"event": title}),
            extra_metadata={"event_title": event.title} if event is not None else None,
        )
        return transaction

    async def _settle_failed(self, session_id: str) -> PromotionTransaction | None:
        found = await self.promotion_repo.get_by_gateway_id(session_id)
        if found is None:
            return None
        transaction = await self.promotion_repo.lock_by_id(found.id)
        if transaction is None or transaction.status != PromotionStatus.PENDING:
            return transaction
        transaction = await self.promotion_repo.update(
            transaction, status=PromotionStatus.FAILED
        )
        await self._notify(
            transaction,
            NotificationType.PROMOTION_FAILED,
            "Promotion Payment Failed",
            "Payment failed, the event was not promoted.",
            push_copy=PushCopy(),
        )
        return transaction

    async def _notify(
        self,
        transaction: PromotionTransaction,
        notification_type: NotificationType,
        title: str,
        message: str,
        *,
        push_copy: PushCopy | None = None,
        extra_metadata: dict[str, str] | None = None,
    ) -> None:
        if self.notification_service is None:
            return
        await self.notification_service.notify(
            NotificationCreate(
                user_id=transaction.organizer_id,
                notification_type=notification_type,
                title=title,
                message=message,
                metadata_payload={
                    "event_id": str(transaction.event_id),
                    "transaction_id": str(transaction.id),
                    **(extra_metadata or {}),
                },
                push_copy=push_copy,
            )
        )
