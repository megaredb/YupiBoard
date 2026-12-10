import uuid
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.events.schemas import EventRead
from app.modules.moderation.models import ComplaintStatus
from app.modules.users.enums import UserStatus


class EventRejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        if isinstance(value, str):
            stripped = value.strip()
            if len(stripped) < 3:
                raise ValueError("Rejection reason must be at least 3 characters")
            return stripped
        return value


class ModerationSortBy(StrEnum):
    CREATED = "created_at"
    DATE = "start_datetime"
    TITLE = "title"
    COST = "cost"
    DISTANCE = "distance"


class ModerationEventRead(EventRead):
    """A queue entry: the event plus who decided on it and when."""

    moderated_at: datetime | None = None
    moderator_name: str | None = None


class ModerationQueuePage(BaseModel):
    items: list[ModerationEventRead]
    total: int
    page: int
    total_pages: int


class AdminAuditLogRead(BaseModel):
    id: uuid.UUID
    admin_id: uuid.UUID | None = None
    action_type: str
    target_entity: str
    target_id: uuid.UUID
    justification_reason: str | None = None
    executed_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AdminAuditLogPage(BaseModel):
    items: list[AdminAuditLogRead]
    total: int
    page: int
    total_pages: int


class UserViolationHistoryItem(BaseModel):
    id: uuid.UUID
    reason: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserViolationHistoryPage(BaseModel):
    items: list[UserViolationHistoryItem]
    total: int
    page: int
    total_pages: int


class AdminUserViolationRead(UserViolationHistoryItem):
    user_id: uuid.UUID
    user_email: str
    admin_id: uuid.UUID | None
    user_status: UserStatus
    banned_until: datetime | None


class AdminUserViolationPage(BaseModel):
    items: list[AdminUserViolationRead]
    total: int
    page: int
    total_pages: int


class ComplaintCreate(BaseModel):
    event_id: uuid.UUID
    reason: str = Field(min_length=3, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        if isinstance(value, str):
            stripped = value.strip()
            if len(stripped) < 3:
                raise ValueError("Complaint reason must be at least 3 characters")
            return stripped
        return value


class ComplaintRead(BaseModel):
    id: uuid.UUID
    author_id: uuid.UUID
    target_user_id: uuid.UUID
    target_entity: str
    target_id: uuid.UUID
    reason: str
    status: ComplaintStatus
    created_at: datetime
    resolved_at: datetime | None
    ban_id: uuid.UUID | None

    model_config = ConfigDict(from_attributes=True)


class ComplaintQueueItem(ComplaintRead):
    """A complaint as the admin queue shows it, with names and the organizer's strikes."""

    author_name: str | None = None
    target_user_name: str | None = None
    target_strikes: int = Field(
        description="Confirmed violations of the organizer that count toward the next automatic ban"
    )


class ComplaintPage(BaseModel):
    items: list[ComplaintQueueItem]
    total: int
    page: int
    total_pages: int


class ComplaintResolveRequest(BaseModel):
    status: Literal["Violation_Confirmed", "Rejected"]


class AccountBanCreate(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        if isinstance(value, str):
            stripped = value.strip()
            if len(stripped) < 3:
                raise ValueError("Ban reason must be at least 3 characters")
            return stripped
        return value


class AccountBanRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    admin_id: uuid.UUID | None
    reason: str
    issued_at: datetime
    expires_at: datetime
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class ComplaintResolveResult(BaseModel):
    complaint: ComplaintRead
    ban: AccountBanRead | None = None
