import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.models import (
    DeliveryStatus,
    Notification,
    NotificationDelivery,
    PushDevice,
)

# SRS 3.2.14.3.4: 1st send + 3 retries after 1, 5, and 15 minutes (4 attempts max).
RETRY_DELAYS: tuple[timedelta, ...] = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=15),
)
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1


class NotificationDeliveryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_for_notifications(
        self,
        notifications: Sequence[Notification],
        *,
        push_copy_by_notification: Mapping[uuid.UUID, dict[str, Any] | None]
        | None = None,
        now: datetime | None = None,
    ) -> list[NotificationDelivery]:
        if not notifications:
            return []
        current = now or datetime.now(UTC)
        user_ids = {n.user_id for n in notifications}
        devices_result = await self.session.execute(
            select(PushDevice).where(PushDevice.user_id.in_(user_ids))
        )
        devices_by_user: dict[uuid.UUID, list[PushDevice]] = {}
        for device in devices_result.scalars().all():
            devices_by_user.setdefault(device.user_id, []).append(device)

        copy_map = push_copy_by_notification or {}
        deliveries: list[NotificationDelivery] = []
        for notification in notifications:
            push_copy = copy_map.get(notification.id)
            for device in devices_by_user.get(notification.user_id, ()):
                delivery = NotificationDelivery(
                    notification_id=notification.id,
                    device_registration_id=device.id,
                    status=DeliveryStatus.PENDING,
                    attempts=0,
                    next_attempt_at=current,
                    push_copy=push_copy,
                )
                self.session.add(delivery)
                deliveries.append(delivery)
        if deliveries:
            await self.session.flush()
        return deliveries

    async def exists_for_notifications(
        self, notification_ids: Sequence[uuid.UUID]
    ) -> bool:
        if not notification_ids:
            return False
        stmt = (
            select(NotificationDelivery.id)
            .where(NotificationDelivery.notification_id.in_(notification_ids))
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def lock_due_pending(
        self,
        now: datetime,
        *,
        notification_ids: Sequence[uuid.UUID] | None = None,
        limit: int = 200,
    ) -> list[tuple[NotificationDelivery, Notification, PushDevice]]:
        stmt = (
            select(NotificationDelivery, Notification, PushDevice)
            .join(Notification, Notification.id == NotificationDelivery.notification_id)
            .join(
                PushDevice,
                PushDevice.id == NotificationDelivery.device_registration_id,
            )
            .where(
                NotificationDelivery.status == DeliveryStatus.PENDING,
                (
                    NotificationDelivery.next_attempt_at.is_(None)
                    | (NotificationDelivery.next_attempt_at <= now)
                ),
            )
        )
        if notification_ids is not None:
            stmt = stmt.where(
                NotificationDelivery.notification_id.in_(notification_ids)
            )
        stmt = (
            stmt.order_by(
                NotificationDelivery.next_attempt_at.asc().nullsfirst(),
                NotificationDelivery.id.asc(),
            )
            .limit(limit)
            .with_for_update(of=NotificationDelivery, skip_locked=True)
        )
        result = await self.session.execute(stmt)
        return [(row[0], row[1], row[2]) for row in result.all()]

    async def mark_sent(self, delivery: NotificationDelivery) -> None:
        delivery.status = DeliveryStatus.SENT
        delivery.attempts += 1
        delivery.next_attempt_at = None
        delivery.last_error = None
        self.session.add(delivery)
        await self.session.flush()

    async def record_failure(
        self,
        delivery: NotificationDelivery,
        error: str,
        *,
        now: datetime,
        permanent: bool = False,
    ) -> None:
        delivery.attempts += 1
        delivery.last_error = error[:500]
        if permanent or delivery.attempts >= MAX_ATTEMPTS:
            delivery.status = DeliveryStatus.FAILED
            delivery.next_attempt_at = None
        else:
            delay = RETRY_DELAYS[delivery.attempts - 1]
            delivery.status = DeliveryStatus.PENDING
            delivery.next_attempt_at = now + delay
        self.session.add(delivery)
        await self.session.flush()
