from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base, TimestampMixin, UUIDMixin
from app.modules.notifications.enums import NotificationType, PushLanguage


class Notification(Base, UUIDMixin):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_created", "user_id", text("created_at DESC")),
        Index(
            "ix_notifications_user_unread",
            "user_id",
            postgresql_where=text("is_read = false"),
        ),
        Index(
            "ix_notifications_metadata_payload",
            "metadata_payload",
            postgresql_using="gin",
            postgresql_ops={"metadata_payload": "jsonb_path_ops"},
        ),
        Index("ix_notifications_created_at", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    notification_type: Mapped[NotificationType] = mapped_column(
        Enum(
            NotificationType,
            name="notification_type",
            native_enum=False,
            length=50,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(
        Boolean, server_default=false(), nullable=False
    )

    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    metadata_payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    dedup_key: Mapped[str | None] = mapped_column(
        String(200), unique=True, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PushDevice(Base, UUIDMixin, TimestampMixin):
    """An app install that receives push notifications (an FCM registration token)."""

    __tablename__ = "push_devices"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # A token belongs to one install; signing in as someone else moves it to that user.
    token: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    language: Mapped[PushLanguage] = mapped_column(
        Enum(
            PushLanguage,
            name="push_language",
            native_enum=False,
            length=8,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
    )
