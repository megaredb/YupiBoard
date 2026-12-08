from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.models import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.modules.events.models import Event
    from app.modules.users.models import User


class PromotionStatus(StrEnum):
    PENDING = "Pending"
    SUCCESS = "Success"
    FAILED = "Failed"
    REFUNDED = "Refunded"


class PromotionTransaction(Base, UUIDMixin, TimestampMixin):
    """One attempt to pay for promoting an event (SRS 3.4.5, 3.8.1.11)."""

    __tablename__ = "promotion_transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_promotion_transactions_amount_positive"),
        CheckConstraint("days >= 1", name="ck_promotion_transactions_days_positive"),
        # One open checkout per event: a new attempt replaces the previous one.
        Index(
            "uq_promotion_transactions_event_pending",
            "event_id",
            unique=True,
            postgresql_where=text("status = 'Pending'"),
        ),
        Index("ix_promotion_transactions_status_created", "status", "created_at"),
    )

    organizer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), index=True, nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(
        String(3), server_default="UAH", nullable=False
    )
    # Paid days (a started day counts as a full one) and the promotion end they buy.
    days: Mapped[int] = mapped_column(Integer, nullable=False)
    promoted_until: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    # Stripe Checkout session id.
    payment_gateway_id: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )
    # Known once the payment succeeds; needed for refunds.
    payment_intent_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    refund_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    checkout_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    checkout_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[PromotionStatus] = mapped_column(
        Enum(
            PromotionStatus,
            name="promotion_status",
            native_enum=False,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        server_default=PromotionStatus.PENDING.value,
        nullable=False,
    )

    event: Mapped[Event] = relationship("Event")
    organizer: Mapped[User] = relationship("User")
