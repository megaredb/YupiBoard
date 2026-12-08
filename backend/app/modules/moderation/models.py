from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models import Base, UUIDMixin


class AuditActionType(StrEnum):
    EVENT_APPROVED = "EVENT_APPROVED"
    EVENT_REJECTED = "EVENT_REJECTED"
    EVENT_AUTO_REJECTED = "EVENT_AUTO_REJECTED"
    USER_VIOLATION_RECORDED = "USER_VIOLATION_RECORDED"
    USER_AUTO_BANNED = "USER_AUTO_BANNED"
    USER_AUTO_UNBANNED = "USER_AUTO_UNBANNED"
    USER_BANNED = "USER_BANNED"
    BAN_EXPIRED = "BAN_EXPIRED"
    COMPLAINT_RESOLVED = "COMPLAINT_RESOLVED"
    USER_DELETED = "USER_DELETED"


class ComplaintStatus(StrEnum):
    PENDING = "Pending"
    VIOLATION_CONFIRMED = "Violation_Confirmed"
    REJECTED = "Rejected"


class AdminAuditLog(Base, UUIDMixin):
    __tablename__ = "admin_audit_logs"
    __table_args__ = (
        Index("ix_admin_audit_logs_target", "target_entity", "target_id"),
        Index("ix_admin_audit_logs_executed_at", "executed_at"),
    )

    admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    action_type: Mapped[str] = mapped_column(String(50), nullable=False)
    target_entity: Mapped[str] = mapped_column(String(50), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    justification_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class UserViolation(Base, UUIDMixin):
    __tablename__ = "user_violations"
    __table_args__ = (
        Index("ix_user_violations_user_created", "user_id", "created_at"),
        Index("ix_user_violations_created_at", "created_at"),
        UniqueConstraint("complaint_id", name="uq_user_violations_complaint"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    complaint_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("complaints.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AccountBan(Base, UUIDMixin):
    __tablename__ = "account_bans"
    __table_args__ = (
        Index(
            "uq_account_bans_user_active",
            "user_id",
            unique=True,
            postgresql_where=text("is_active = true"),
            sqlite_where=text("is_active = 1"),
        ),
        Index("ix_account_bans_expiry", "is_active", "expires_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    admin_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    effects_processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class Complaint(Base, UUIDMixin):
    __tablename__ = "complaints"
    __table_args__ = (
        UniqueConstraint("author_id", "target_id", name="uq_complaints_author_target"),
        Index(
            "ix_complaints_target_status_resolved",
            "target_user_id",
            "status",
            "resolved_at",
        ),
    )

    author_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    target_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    target_entity: Mapped[str] = mapped_column(
        String(50), default="Event", server_default="Event", nullable=False
    )
    target_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ComplaintStatus] = mapped_column(
        Enum(
            ComplaintStatus,
            name="complaint_status",
            native_enum=False,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=ComplaintStatus.PENDING,
        server_default=ComplaintStatus.PENDING.value,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ban_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("account_bans.id", ondelete="SET NULL"), nullable=True
    )
