import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.promotions.models import PromotionStatus, PromotionTransaction


class PromotionTransactionRepository(BaseRepository[PromotionTransaction]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(PromotionTransaction, session)

    async def get_by_gateway_id(self, gateway_id: str) -> PromotionTransaction | None:
        return await self.session.scalar(
            select(PromotionTransaction).where(
                PromotionTransaction.payment_gateway_id == gateway_id
            )
        )

    async def lock_by_id(
        self, transaction_id: uuid.UUID
    ) -> PromotionTransaction | None:
        result = await self.session.execute(
            select(PromotionTransaction)
            .where(PromotionTransaction.id == transaction_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def lock_pending_for_event(
        self, event_id: uuid.UUID
    ) -> PromotionTransaction | None:
        result = await self.session.execute(
            select(PromotionTransaction)
            .where(
                PromotionTransaction.event_id == event_id,
                PromotionTransaction.status == PromotionStatus.PENDING,
            )
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def list_stale_pending_ids(
        self, created_before: datetime, limit: int
    ) -> Sequence[uuid.UUID]:
        result = await self.session.execute(
            select(PromotionTransaction.id)
            .where(
                PromotionTransaction.status == PromotionStatus.PENDING,
                PromotionTransaction.created_at < created_before,
            )
            .order_by(PromotionTransaction.created_at)
            .limit(limit)
        )
        return result.scalars().all()
