import uuid
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.events.schemas import EventRead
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


class UserViolationCreate(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        if isinstance(value, str):
            stripped = value.strip()
            if len(stripped) < 3:
                raise ValueError("Violation reason must be at least 3 characters")
            return stripped
        return value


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


class UserViolationRecordResult(BaseModel):
    violation: AdminUserViolationRead
    violations_in_last_30_days: int
    auto_banned: bool
