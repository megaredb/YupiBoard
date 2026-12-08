import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, status
from pydantic import AwareDatetime

from app.core.schemas import MessageResponse
from app.modules.auth.dependencies import get_current_verified_user
from app.modules.promotions.dependencies import get_promotion_service
from app.modules.promotions.schemas import (
    PromotionCheckoutRequest,
    PromotionQuote,
    PromotionTransactionRead,
)
from app.modules.promotions.service import PromotionService
from app.modules.users.models import User

router = APIRouter(prefix="/promotions", tags=["promotions"])


@router.post(
    "/webhook",
    response_model=MessageResponse,
    summary="Stripe webhook: settles promotion payments",
    include_in_schema=False,
)
async def stripe_webhook(
    request: Request,
    promotion_service: Annotated[PromotionService, Depends(get_promotion_service)],
    stripe_signature: Annotated[str | None, Header(alias="Stripe-Signature")] = None,
) -> MessageResponse:
    await promotion_service.handle_webhook(await request.body(), stripe_signature)
    return MessageResponse(message="received")


@router.get(
    "/events/{event_id}/quote",
    response_model=PromotionQuote,
    summary="Price of promoting an event until the chosen date",
)
async def quote_promotion(
    event_id: uuid.UUID,
    promoted_until: Annotated[AwareDatetime, Query()],
    current_user: Annotated[User, Depends(get_current_verified_user)],
    promotion_service: Annotated[PromotionService, Depends(get_promotion_service)],
) -> PromotionQuote:
    return await promotion_service.quote(event_id, current_user, promoted_until)


@router.post(
    "/events/{event_id}",
    response_model=PromotionTransactionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Start paying for an event promotion (returns the Stripe checkout URL)",
)
async def start_promotion_checkout(
    event_id: uuid.UUID,
    data: PromotionCheckoutRequest,
    current_user: Annotated[User, Depends(get_current_verified_user)],
    promotion_service: Annotated[PromotionService, Depends(get_promotion_service)],
) -> PromotionTransactionRead:
    transaction = await promotion_service.start_checkout(
        event_id, current_user, data.promoted_until
    )
    return PromotionTransactionRead.model_validate(transaction)


@router.get(
    "/{transaction_id}",
    response_model=PromotionTransactionRead,
    summary="Status of a promotion payment",
)
async def get_promotion_transaction(
    transaction_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_verified_user)],
    promotion_service: Annotated[PromotionService, Depends(get_promotion_service)],
) -> PromotionTransactionRead:
    transaction = await promotion_service.get_for_user(transaction_id, current_user)
    return PromotionTransactionRead.model_validate(transaction)
