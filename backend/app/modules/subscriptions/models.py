from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.models import Base

if TYPE_CHECKING:
    from app.modules.users.models import User


class OrganizerSubscription(Base):
    """Many-to-many follower link between a user and an organizer (SRS 3.8.1.8)."""

    __tablename__ = "organizer_subscriptions"
    __table_args__ = (
        CheckConstraint(
            "subscriber_id != organizer_id",
            name="ck_organizer_subscriptions_no_self_follow",
        ),
        Index("ix_organizer_subscriptions_organizer_id", "organizer_id"),
        Index(
            "ix_organizer_subscriptions_subscriber_created",
            "subscriber_id",
            text("created_at DESC"),
        ),
    )

    subscriber_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    organizer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    organizer: Mapped[User] = relationship("User", foreign_keys=[organizer_id])
