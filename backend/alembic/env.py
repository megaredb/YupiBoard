import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.core.config import settings

# Import all models to ensure they are registered in Base.metadata
from app.core.models import Base
from app.modules.auth.models import ActionToken, RefreshToken  # noqa: F401
from app.modules.bookings.models import Booking  # noqa: F401
from app.modules.events.models import Event  # noqa: F401
from app.modules.favorites.models import Favorite  # noqa: F401
from app.modules.locations.models import City, Country  # noqa: F401
from app.modules.maintenance.models import MaintenanceNotice  # noqa: F401
from app.modules.moderation.models import (  # noqa: F401
    AccountBan,
    AdminAuditLog,
    Complaint,
    UserViolation,
)
from app.modules.notifications.models import (  # noqa: F401
    Notification,
    NotificationDelivery,
    PushDevice,
)
from app.modules.promotions.models import PromotionTransaction  # noqa: F401
from app.modules.reviews.models import Review  # noqa: F401
from app.modules.subscriptions.models import OrganizerSubscription  # noqa: F401
from app.modules.users.models import User  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Set database URL dynamically from app settings
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations in 'online' mode with async engine."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
