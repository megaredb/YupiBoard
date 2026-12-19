from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_serializer,
    field_validator,
)

from app.core.media_url import resolve_media_url
from app.core.types import UUID7
from app.modules.users.enums import UserStatus


class UserBase(BaseModel):
    email: EmailStr
    first_name: str | None = Field(default=None, max_length=50)
    last_name: str | None = Field(default=None, max_length=50)


class UserUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=2, max_length=50)
    last_name: str | None = Field(default=None, min_length=2, max_length=50)
    avatar_url: str | None = Field(default=None, max_length=1024)
    banner_url: str | None = Field(default=None, max_length=2048)
    city: str | None = Field(default=None, max_length=100)
    contact_info: str | None = Field(default=None, max_length=500)
    bio: str | None = Field(default=None, max_length=1000)

    @field_validator("avatar_url", "banner_url", mode="before")
    @classmethod
    def check_media_url(cls, v: str | None) -> str | None:
        if v is not None:
            v_str = str(v).strip()
            if not v_str:
                return None
            if not (
                v_str.startswith(("/media/", "http://"))
                or (v_str.startswith("https://") and "/media/" in v_str)
            ):
                raise ValueError(
                    "Image URL must point to uploaded media storage (/media/...)"
                )
            return v_str
        return v

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def disallow_explicit_null_names(cls, v: Any) -> Any:
        if v is None:
            raise ValueError("Name field cannot be null")
        return v


class PasswordChangeRequest(BaseModel):
    old_password: str | None = Field(default=None, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserPublicRead(BaseModel):
    id: UUID7
    first_name: str | None = None
    last_name: str | None = None
    avatar_url: str | None = None
    banner_url: str | None = None
    city: str | None = None
    contact_info: str | None = None
    bio: str | None = None
    rating_as_player: Decimal | None = None
    rating_as_organizer: Decimal | None = None
    rating_as_player_count: int = 0
    rating_as_organizer_count: int = 0
    events_played_count: int = 0
    events_hosted_count: int = 0
    followers_count: int = 0
    is_following: bool = False
    is_banned: bool = False
    created_at: datetime

    @field_serializer("avatar_url", "banner_url")
    @classmethod
    def serialize_media_url(cls, value: str | None) -> str | None:
        return resolve_media_url(value)

    model_config = ConfigDict(from_attributes=True)


class UserRead(UserBase):
    id: UUID7
    avatar_url: str | None = None
    banner_url: str | None = None
    created_at: datetime
    updated_at: datetime
    city: str | None = None
    contact_info: str | None = None
    bio: str | None = None
    rating_as_player: Decimal | None = None
    rating_as_organizer: Decimal | None = None
    rating_as_player_count: int = 0
    rating_as_organizer_count: int = 0
    events_played_count: int = 0
    events_hosted_count: int = 0
    status: UserStatus = UserStatus.ACTIVE
    is_verified: bool
    is_superuser: bool
    has_password: bool
    profile_completed_at: datetime | None = None
    terms_version: str | None = None
    terms_accepted_at: datetime | None = None

    @field_serializer("avatar_url", "banner_url")
    @classmethod
    def serialize_media_url(cls, value: str | None) -> str | None:
        return resolve_media_url(value)

    model_config = ConfigDict(from_attributes=True)


class EmailChangeRequest(BaseModel):
    new_email: EmailStr
    current_password: str | None = Field(default=None, max_length=128)


class AcceptTermsRequest(BaseModel):
    terms_version: str = Field(min_length=1, max_length=20)


class DeleteAccountRequest(BaseModel):
    password: str | None = Field(default=None, max_length=128)
    google_id_token: str | None = Field(default=None, max_length=4096)
