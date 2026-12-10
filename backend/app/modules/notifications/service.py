import asyncio
import logging
import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import NotFoundException
from app.core.realtime import RealtimeBroker, realtime_broker
from app.modules.notifications.enums import (
    NOTIFICATION_CATEGORY,
    NotificationCategory,
    types_for,
)
from app.modules.notifications.models import Notification
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.schemas import (
    CategoryCount,
    NotificationCountsRead,
    NotificationCreate,
    NotificationFilterParams,
    NotificationRead,
    PushJob,
)

logger = logging.getLogger("yupiboard.notifications")
_PENDING_PUSH_JOBS_KEY = "_pending_push_jobs"
_PUSH_HOOKS_REGISTERED_KEY = "_push_hooks_registered"
_background_push_tasks: set[asyncio.Task[None]] = set()


async def _dispatch_push_jobs(jobs: list[dict[str, Any]]) -> None:
    try:
        from app.modules.notifications.tasks import send_push_notifications

        await send_push_notifications.kiq(jobs)
    except Exception as exc:  # noqa: BLE001
        # Like the SSE publish: the stored notification + delivery rows stay the source of truth,
        # and the 1-minute retry cron will pick up any un-dispatched deliveries.
        logger.warning("Failed to enqueue push notifications: %s", exc)


def _schedule_post_commit_push(sync_session: Session) -> None:
    jobs: list[dict[str, Any]] | None = sync_session.info.pop(
        _PENDING_PUSH_JOBS_KEY, None
    )
    if not jobs:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    task = loop.create_task(_dispatch_push_jobs(jobs))
    _background_push_tasks.add(task)
    task.add_done_callback(_background_push_tasks.discard)


def _discard_rolled_back_push(sync_session: Session) -> None:
    sync_session.info.pop(_PENDING_PUSH_JOBS_KEY, None)


def _register_session_push_hooks(session: AsyncSession) -> None:
    sync_session = session.sync_session
    if sync_session.info.get(_PUSH_HOOKS_REGISTERED_KEY):
        return
    event.listen(sync_session, "after_commit", _schedule_post_commit_push)
    event.listen(sync_session, "after_rollback", _discard_rolled_back_push)
    sync_session.info[_PUSH_HOOKS_REGISTERED_KEY] = True


def _event_id(metadata_payload: dict[str, Any] | None) -> str | None:
    value = (metadata_payload or {}).get("event_id")
    return value if isinstance(value, str) and value else None


class NotificationService:
    def __init__(
        self,
        notification_repo: NotificationRepository,
        realtime: RealtimeBroker | None = None,
    ) -> None:
        self.notification_repo = notification_repo
        self.realtime = realtime if realtime is not None else realtime_broker

    async def notify(self, data: NotificationCreate) -> Notification:
        """Called by other modules' services."""
        kwargs: dict[str, Any] = {
            "user_id": data.user_id,
            "notification_type": data.notification_type,
            "title": data.title,
            "message": data.message,
            "metadata_payload": data.metadata_payload,
        }
        if data.dedup_key is not None:
            kwargs["dedup_key"] = data.dedup_key
        notification = await self.notification_repo.create_notification(**kwargs)
        await self._create_deliveries([notification], [data])
        await self._publish_created(notification)
        await self._enqueue_push([notification], [data])
        return notification

    async def notify_many(
        self, items: Sequence[NotificationCreate]
    ) -> Sequence[Notification]:
        """Store several notifications in one flush (e.g. fan-out to attendees).

        When any item carries a `dedup_key`, duplicates are skipped at the DB level
        and SSE / push delivery runs only for the newly inserted rows.
        """
        if not items:
            return []

        has_dedup = any(item.dedup_key is not None for item in items)
        if not has_dedup:
            notifications = await self.notification_repo.create_many(
                [
                    {
                        "user_id": item.user_id,
                        "notification_type": item.notification_type,
                        "title": item.title,
                        "message": item.message,
                        "metadata_payload": item.metadata_payload,
                    }
                    for item in items
                ]
            )
            matched_items = list(items)
        else:
            unique_items: list[NotificationCreate] = []
            seen_keys: set[str] = set()
            for item in items:
                if item.dedup_key is not None:
                    if item.dedup_key in seen_keys:
                        continue
                    seen_keys.add(item.dedup_key)
                unique_items.append(item)

            rows = [
                {
                    "id": uuid.uuid7(),
                    "user_id": item.user_id,
                    "notification_type": item.notification_type,
                    "title": item.title,
                    "message": item.message,
                    "metadata_payload": item.metadata_payload,
                    "dedup_key": item.dedup_key,
                }
                for item in unique_items
            ]
            by_id = {
                row["id"]: item for row, item in zip(rows, unique_items, strict=True)
            }
            notifications = await self.notification_repo.create_many_dedup(rows)
            matched_items = [by_id[n.id] for n in notifications if n.id in by_id]

        await self._create_deliveries(notifications, matched_items)
        for notification in notifications:
            await self._publish_created(notification)
        if notifications and len(matched_items) == len(notifications):
            await self._enqueue_push(notifications, matched_items)
        return notifications

    async def _create_deliveries(
        self,
        notifications: Sequence[Notification],
        items: Sequence[NotificationCreate] = (),
    ) -> None:
        """Persist per-device push deliveries in the same transaction (SRS 3.2.14 / BR-21)."""
        if not notifications or not hasattr(self.notification_repo, "session"):
            return
        try:
            session = getattr(self.notification_repo, "session", None)
            if not isinstance(session, AsyncSession):
                return
            from app.modules.notifications.delivery_repository import (
                NotificationDeliveryRepository,
            )

            push_copy_map: dict[uuid.UUID, dict[str, Any] | None] = {}
            if len(items) == len(notifications):
                for notification, item in zip(notifications, items, strict=True):
                    push_copy_map[notification.id] = (
                        item.push_copy.model_dump(mode="json")
                        if item.push_copy is not None
                        else None
                    )

            await NotificationDeliveryRepository(session).create_for_notifications(
                notifications,
                push_copy_by_notification=push_copy_map,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to record notification deliveries: %s", exc)

    async def _publish_created(self, notification: Notification) -> None:
        if getattr(notification, "id", None) is None:
            return
        try:
            payload = NotificationRead.model_validate(notification).model_dump(
                mode="json"
            )
        except Exception:  # noqa: BLE001
            return
        await self.realtime.publish_user_event(
            notification.user_id, "notification.created", payload
        )

    async def _enqueue_push(
        self,
        notifications: Sequence[Notification],
        items: Sequence[NotificationCreate],
    ) -> None:
        """Hands the push to the worker so FCM latency never slows the request."""
        if not settings.is_push_enabled:
            return
        jobs = [
            PushJob(
                user_id=notification.user_id,
                notification_id=notification.id,
                notification_type=notification.notification_type,
                title=notification.title,
                message=notification.message,
                push_copy=data.push_copy,
                event_id=_event_id(notification.metadata_payload),
            ).model_dump(mode="json")
            for notification, data in zip(notifications, items, strict=True)
        ]
        session = getattr(self.notification_repo, "session", None)
        if isinstance(session, AsyncSession) and session.in_transaction():
            # Enqueue only after commit so the worker always sees committed delivery rows
            # and rolled-back transactions never trigger pushes.
            _register_session_push_hooks(session)
            pending: list[dict[str, Any]] = session.sync_session.info.setdefault(
                _PENDING_PUSH_JOBS_KEY, []
            )
            pending.extend(jobs)
            return
        await _dispatch_push_jobs(jobs)

    async def list_for_user(
        self, user_id: uuid.UUID, filters: NotificationFilterParams
    ) -> tuple[Sequence[Notification], int, int]:
        if filters.notification_type is not None:
            if (
                filters.category is not None
                and NOTIFICATION_CATEGORY[filters.notification_type]
                is not filters.category
            ):
                return [], 0, 1
            types = [filters.notification_type]
        elif filters.category is not None:
            types = types_for(filters.category)
        else:
            types = None
        return await self.notification_repo.list_for_user(
            user_id,
            types=types,
            is_read=filters.is_read,
            page=filters.page,
            limit=filters.limit,
        )

    async def get_counts(self, user_id: uuid.UUID) -> NotificationCountsRead:
        by_category = {
            category: CategoryCount(total=0, unread=0)
            for category in NotificationCategory
        }
        rows = await self.notification_repo.count_by_type(user_id)
        for notification_type, total, unread in rows:
            bucket = by_category[NOTIFICATION_CATEGORY[notification_type]]
            bucket.total += total
            bucket.unread += unread
        return NotificationCountsRead(
            total=sum(c.total for c in by_category.values()),
            unread=sum(c.unread for c in by_category.values()),
            by_category=by_category,
        )

    async def get_unread_count(self, user_id: uuid.UUID) -> int:
        return await self.notification_repo.count_unread(user_id)

    async def mark_as_read(
        self, notification_id: uuid.UUID, user_id: uuid.UUID
    ) -> Notification:
        notification = await self.notification_repo.mark_read(notification_id, user_id)
        if notification is None:
            raise NotFoundException("Notification not found")
        return notification

    async def mark_as_unread(
        self, notification_id: uuid.UUID, user_id: uuid.UUID
    ) -> Notification:
        notification = await self.notification_repo.mark_unread(
            notification_id, user_id
        )
        if notification is None:
            raise NotFoundException("Notification not found")
        return notification

    async def mark_many_as_read(
        self, notification_ids: Sequence[uuid.UUID], user_id: uuid.UUID
    ) -> int:
        return await self.notification_repo.mark_many_read(notification_ids, user_id)

    async def mark_all_as_read(self, user_id: uuid.UUID) -> int:
        return await self.notification_repo.mark_all_read(user_id)

    async def list_by_metadata(
        self,
        user_id: uuid.UUID,
        key: str,
        value: str | int | bool | uuid.UUID,
        *,
        is_read: bool | None = None,
    ) -> Sequence[Notification]:
        return await self.notification_repo.list_by_metadata(
            user_id, key, value, is_read=is_read
        )

    async def mark_as_read_by_metadata(
        self,
        user_id: uuid.UUID,
        key: str,
        value: str | int | bool | uuid.UUID,
    ) -> int:
        """Mark everything tied to a metadata pair (e.g. booking_id) as read."""
        return await self.notification_repo.mark_read_by_metadata(user_id, key, value)

    async def delete(self, notification_id: uuid.UUID, user_id: uuid.UUID) -> None:
        deleted = await self.notification_repo.delete_for_user(notification_id, user_id)
        if not deleted:
            raise NotFoundException("Notification not found")

    async def delete_all(self, user_id: uuid.UUID, *, only_read: bool = False) -> int:
        return await self.notification_repo.delete_all_for_user(
            user_id, only_read=only_read
        )

    async def purge_expired(self) -> int:
        """Retention cleanup (2 years). Meant for a scheduled job, not the API."""
        return await self.notification_repo.delete_expired()
