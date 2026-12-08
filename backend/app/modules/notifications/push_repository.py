import uuid
from collections.abc import Collection, Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.enums import PushLanguage
from app.modules.notifications.models import PushDevice


class PushDeviceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def upsert(
        self, *, user_id: uuid.UUID, token: str, language: PushLanguage
    ) -> None:
        statement = insert(PushDevice).values(
            id=uuid.uuid7(), user_id=user_id, token=token, language=language
        )
        await self.session.execute(
            statement.on_conflict_do_update(
                index_elements=[PushDevice.token],
                set_={
                    "user_id": statement.excluded.user_id,
                    "language": statement.excluded.language,
                    "updated_at": func.now(),
                },
            )
        )

    async def delete_for_user(self, user_id: uuid.UUID, token: str) -> None:
        await self.session.execute(
            delete(PushDevice).where(
                PushDevice.user_id == user_id, PushDevice.token == token
            )
        )

    async def delete_all_for_user(self, user_id: uuid.UUID) -> int:
        result = await self.session.execute(
            delete(PushDevice)
            .where(PushDevice.user_id == user_id)
            .returning(PushDevice.id)
            .execution_options(synchronize_session=False)
        )
        return len(result.all())

    async def delete_tokens(self, tokens: Collection[str]) -> None:
        if not tokens:
            return
        await self.session.execute(
            delete(PushDevice).where(PushDevice.token.in_(tokens))
        )

    async def list_for_users(
        self, user_ids: Collection[uuid.UUID]
    ) -> Sequence[PushDevice]:
        if not user_ids:
            return []
        result = await self.session.execute(
            select(PushDevice).where(PushDevice.user_id.in_(user_ids))
        )
        return result.scalars().all()
