import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.modules.auth.dependencies import get_current_user
from app.modules.subscriptions.dependencies import get_subscription_service
from app.modules.subscriptions.schemas import SubscriptionPage, SubscriptionStatusRead
from app.modules.subscriptions.service import SubscriptionService
from app.modules.users.models import User

router = APIRouter(tags=["subscriptions"])


@router.post(
    "/users/{organizer_id}/subscription",
    response_model=SubscriptionStatusRead,
    status_code=status.HTTP_201_CREATED,
    summary="Follow an organizer to receive notifications about their new events",
)
async def subscribe_to_organizer(
    organizer_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[SubscriptionService, Depends(get_subscription_service)],
) -> SubscriptionStatusRead:
    return await service.subscribe(current_user.id, organizer_id)


@router.delete(
    "/users/{organizer_id}/subscription",
    response_model=SubscriptionStatusRead,
    summary="Unfollow an organizer",
)
async def unsubscribe_from_organizer(
    organizer_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[SubscriptionService, Depends(get_subscription_service)],
) -> SubscriptionStatusRead:
    return await service.unsubscribe(current_user.id, organizer_id)


@router.get(
    "/users/me/subscriptions",
    response_model=SubscriptionPage,
    summary="List organizers the current user follows",
)
async def list_my_subscriptions(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[SubscriptionService, Depends(get_subscription_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> SubscriptionPage:
    return await service.list_for_user(current_user.id, page=page, limit=limit)
