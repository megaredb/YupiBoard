from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.repositories import BaseRepository
from app.modules.maintenance.models import MaintenanceNotice


class MaintenanceNoticeRepository(BaseRepository[MaintenanceNotice]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(MaintenanceNotice, session)

    async def list_active(
        self, now: datetime | None = None
    ) -> Sequence[MaintenanceNotice]:
        current = now or datetime.now(UTC)
        stmt = (
            select(MaintenanceNotice)
            .where(
                MaintenanceNotice.is_active.is_(True),
                MaintenanceNotice.ends_at > current,
            )
            .order_by(MaintenanceNotice.starts_at.asc(), MaintenanceNotice.id.asc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_all_ordered(self) -> Sequence[MaintenanceNotice]:
        stmt = select(MaintenanceNotice).order_by(
            MaintenanceNotice.starts_at.desc(), MaintenanceNotice.created_at.desc()
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
