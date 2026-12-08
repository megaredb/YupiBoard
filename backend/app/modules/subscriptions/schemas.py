from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, field_serializer

from app.core.media_url import resolve_media_url
from app.core.types import UUID7


class SubscribedOrganizerRead(BaseModel):
    id: UUID7
    first_name: str | None = None
    last_name: str | None = None
    avatar_url: str | None = None
    city: str | None = None
    rating_as_organizer: Decimal | None = None
    rating_as_organizer_count: int = 0
    subscribed_at: datetime

    @field_serializer("avatar_url")
    @classmethod
    def serialize_media_url(cls, value: str | None) -> str | None:
        return resolve_media_url(value)

    model_config = ConfigDict(from_attributes=True)


class SubscriptionPage(BaseModel):
    items: list[SubscribedOrganizerRead]
    total: int
    page: int
    total_pages: int


class SubscriptionStatusRead(BaseModel):
    organizer_id: UUID7
    is_following: bool
    followers_count: int
