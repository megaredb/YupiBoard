from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    false,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.models import Base, TimestampMixin, UUIDMixin
from app.modules.users.enums import UserStatus

if TYPE_CHECKING:
    from app.modules.auth.models import RefreshToken


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "rating_as_player BETWEEN 1 AND 5", name="ck_users_rating_as_player"
        ),
        CheckConstraint(
            "rating_as_organizer BETWEEN 1 AND 5", name="ck_users_rating_as_organizer"
        ),
        Index("ix_users_status_banned_until", "status", "banned_until"),
    )

    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    hashed_password: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[UserStatus] = mapped_column(
        SAEnum(
            UserStatus,
            native_enum=False,
            values_callable=lambda x: [e.value for e in x],
            length=20,
        ),
        server_default=UserStatus.ACTIVE.value,
        nullable=False,
    )
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, server_default=false(), nullable=False
    )
    google_sub: Mapped[str | None] = mapped_column(
        String(255), unique=True, index=True, nullable=True
    )
    avatar_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    # Set once the user confirms their details on the "complete profile" screen; until then
    # the frontend keeps them on that screen. Google fills the names, so names alone are not
    # enough to tell a confirmed profile from a fresh Google sign-up.
    profile_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    banned_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    session_version: Mapped[int] = mapped_column(
        Integer, server_default="0", nullable=False
    )
    terms_version: Mapped[str | None] = mapped_column(String(20), nullable=True)
    terms_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    banner_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contact_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    rating_as_player: Mapped[Decimal | None] = mapped_column(
        Numeric(3, 2), nullable=True
    )
    rating_as_organizer: Mapped[Decimal | None] = mapped_column(
        Numeric(3, 2), nullable=True
    )
    rating_as_player_count: Mapped[int] = mapped_column(
        Integer, server_default="0", nullable=False
    )
    rating_as_organizer_count: Mapped[int] = mapped_column(
        Integer, server_default="0", nullable=False
    )

    refresh_tokens: Mapped[list[RefreshToken]] = relationship(
        "RefreshToken",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    @property
    def has_password(self) -> bool:
        """False for accounts created through Google that never set a password."""
        return self.hashed_password is not None
