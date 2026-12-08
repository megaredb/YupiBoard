from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.subscriptions.repository import SubscriptionRepository
from app.modules.subscriptions.service import SubscriptionService
from app.modules.users.dependencies import get_user_repository
from app.modules.users.repository import UserRepository


def get_subscription_repository(session: SessionDep) -> SubscriptionRepository:
    return SubscriptionRepository(session)


def get_subscription_service(
    subscription_repo: Annotated[
        SubscriptionRepository, Depends(get_subscription_repository)
    ],
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
) -> SubscriptionService:
    return SubscriptionService(subscription_repo, user_repo)
