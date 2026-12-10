from datetime import datetime
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.core.types import UUID7


class MaintenanceNoticeCreate(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    message: str = Field(min_length=3, max_length=2000)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    is_active: bool = True

    @model_validator(mode="after")
    def _validate_window(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be later than starts_at")
        return self


class MaintenanceNoticeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=150)
    message: str | None = Field(default=None, min_length=3, max_length=2000)
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    is_active: bool | None = None


class MaintenanceNoticeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID7
    title: str
    message: str
    starts_at: datetime
    ends_at: datetime
    is_active: bool
    created_by_id: UUID7 | None
    created_at: datetime
    updated_at: datetime
