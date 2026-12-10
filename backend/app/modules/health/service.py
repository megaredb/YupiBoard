import redis.asyncio as aioredis
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.health.schemas import HealthResponse


class HealthService:
    @staticmethod
    async def check(session: AsyncSession) -> HealthResponse:
        try:
            await session.execute(text("SELECT 1"))
            db_status = "connected"
        except (SQLAlchemyError, OSError) as e:
            db_status = f"unhealthy: {e!s}"

        redis_status = "connected"
        client = aioredis.from_url(
            settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2
        )
        try:
            await client.ping()
        except Exception as e:  # noqa: BLE001
            redis_status = f"unhealthy: {e!s}"
        finally:
            await client.aclose()

        is_healthy = db_status == "connected" and (
            redis_status == "connected" or not settings.is_production
        )
        return HealthResponse(
            status="healthy" if is_healthy else "degraded",
            database=db_status,
            redis=redis_status,
            version="0.1.0",
        )
