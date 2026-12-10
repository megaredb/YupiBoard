import logging
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from app.core.config import settings
from app.core.database import async_session_maker
from app.core.taskiq import broker
from app.modules.events.models import Event
from app.modules.notifications.delivery_repository import NotificationDeliveryRepository
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.models import (
    Notification,
    NotificationDelivery,
    PushDevice,
)
from app.modules.notifications.push_copy import PushCopy, render_push_copy
from app.modules.notifications.push_repository import PushDeviceRepository
from app.modules.notifications.push_sender import (
    PushMessage,
    PushSendOutcome,
    send_push_messages,
    send_push_messages_detailed,
)
from app.modules.notifications.push_service import PushDeviceService, _build_message
from app.modules.notifications.reminders import EventReminderService
from app.modules.notifications.repository import NotificationRepository
from app.modules.notifications.schemas import PushJob
from app.modules.notifications.service import NotificationService

logger = logging.getLogger("yupiboard.notifications")

REMINDER_TYPES = frozenset(
    {NotificationType.REMINDER_24H, NotificationType.REMINDER_2H}
)


def _render_delivery_message(
    delivery: NotificationDelivery,
    notification: Notification,
    device: PushDevice,
    job: PushJob | None = None,
) -> PushMessage:
    if job is not None:
        return _build_message(job, device)

    title, body = notification.title, notification.message
    if delivery.push_copy is not None:
        try:
            copy = PushCopy.model_validate(delivery.push_copy)
            title, body = render_push_copy(
                notification.notification_type, copy, device.language
            )
        except Exception:
            logger.exception(
                "Failed to render localized push copy for %s",
                notification.notification_type,
            )

    event_id_raw = (notification.metadata_payload or {}).get("event_id")
    data = {
        "notification_id": str(notification.id),
        "notification_type": notification.notification_type.value,
    }
    if isinstance(event_id_raw, str) and event_id_raw:
        data["event_id"] = event_id_raw
    return PushMessage(token=device.token, title=title, body=body, data=data)


async def _apply_delivery_outcomes(
    delivery_repo: NotificationDeliveryRepository,
    push_repo: PushDeviceRepository,
    sendable: Sequence[tuple[NotificationDelivery, PushMessage]],
    outcome: PushSendOutcome,
    now: datetime,
) -> int:
    sent_count = 0
    for (delivery, _msg), result in zip(sendable, outcome.results, strict=True):
        if result.sent:
            await delivery_repo.mark_sent(delivery)
            sent_count += 1
        elif result.dead_token:
            await delivery_repo.record_failure(
                delivery,
                result.error or "Device token invalid",
                now=now,
                permanent=True,
            )
        else:
            await delivery_repo.record_failure(
                delivery,
                result.error or "Push delivery failed",
                now=now,
            )
    if outcome.dead_tokens:
        await push_repo.delete_tokens(outcome.dead_tokens)
    return sent_count


@broker.task(schedule=[{"cron": "0 3 * * *"}])
async def purge_expired_notifications() -> int:
    async with async_session_maker() as session, session.begin():
        return await NotificationService(
            NotificationRepository(session)
        ).purge_expired()


@broker.task(schedule=[{"cron": "*/5 * * * *"}])
async def send_event_reminders() -> int:
    """Sends 24h and 2h upcoming event reminders (SRS 3.2.9)."""
    async with async_session_maker() as session, session.begin():
        service = EventReminderService(
            session,
            NotificationService(NotificationRepository(session)),
        )
        sent = await service.dispatch_due_reminders(datetime.now(UTC))
    if sent:
        logger.info("Sent %d upcoming event reminders", sent)
    return sent


@broker.task(schedule=[{"cron": "* * * * *"}])
async def dispatch_pending_push_deliveries() -> int:
    """Dispatches due notification_deliveries with 1/5/15 min retries (SRS 3.2.14 / BR-21)."""
    if not settings.is_push_enabled:
        return 0
    now = datetime.now(UTC)
    async with async_session_maker() as session, session.begin():
        repo = NotificationDeliveryRepository(session)
        push_repo = PushDeviceRepository(session)
        due = await repo.lock_due_pending(now)
        if not due:
            return 0

        sendable: list[tuple[NotificationDelivery, PushMessage]] = []
        for delivery, notification, device in due:
            event_id_raw = (notification.metadata_payload or {}).get("event_id")
            if notification.notification_type in REMINDER_TYPES and isinstance(
                event_id_raw, str
            ):
                try:
                    event = await session.get(Event, uuid.UUID(event_id_raw))
                    if event is not None and event.start_datetime <= now:
                        await repo.record_failure(
                            delivery,
                            "Reminder skipped: event already started",
                            now=now,
                            permanent=True,
                        )
                        continue
                except ValueError:
                    pass

            sendable.append(
                (delivery, _render_delivery_message(delivery, notification, device))
            )

        if not sendable:
            return 0

        try:
            outcome = await send_push_messages_detailed([msg for _, msg in sendable])
        except Exception as exc:  # noqa: BLE001
            for delivery, _ in sendable:
                await repo.record_failure(delivery, str(exc), now=now)
            logger.warning("Push batch dispatch failed: %s", exc)
            return 0

        return await _apply_delivery_outcomes(repo, push_repo, sendable, outcome, now)


@broker.task
async def send_push_notifications(jobs: list[dict[str, Any]]) -> int:
    """Delivers freshly stored notifications to the users' Android devices and tracks deliveries."""
    parsed = [PushJob.model_validate(job) for job in jobs]
    jobs_by_notification_id = {job.notification_id: job for job in parsed}
    now = datetime.now(UTC)

    async with async_session_maker() as session, session.begin():
        delivery_repo = NotificationDeliveryRepository(session)
        push_repo = PushDeviceRepository(session)
        notification_ids = list(jobs_by_notification_id.keys())
        due = (
            await delivery_repo.lock_due_pending(now, notification_ids=notification_ids)
            if notification_ids
            else []
        )
        if not due:
            # If delivery rows already exist (already sent, failed, or waiting for scheduled
            # retry), never fall back to untracked sends that could cause duplicate pushes.
            if notification_ids and await delivery_repo.exists_for_notifications(
                notification_ids
            ):
                return 0
            # Legacy fallback for callers/tests invoking send_push_notifications directly without
            # persisted NotificationDelivery rows.
            push_service = PushDeviceService(push_repo)
            messages = await push_service.build_messages(parsed)
            if not messages:
                return 0
            dead_tokens = await send_push_messages(messages)
            if dead_tokens:
                await push_service.forget_tokens(dead_tokens)
            return len(messages) - len(dead_tokens)

        sendable = [
            (
                delivery,
                _render_delivery_message(
                    delivery,
                    notification,
                    device,
                    job=jobs_by_notification_id.get(notification.id),
                ),
            )
            for delivery, notification, device in due
        ]

        try:
            outcome = await send_push_messages_detailed([msg for _, msg in sendable])
        except Exception as exc:  # noqa: BLE001
            for delivery, _ in sendable:
                await delivery_repo.record_failure(delivery, str(exc), now=now)
            logger.warning("Push batch dispatch failed: %s", exc)
            return 0

        return await _apply_delivery_outcomes(
            delivery_repo, push_repo, sendable, outcome, now
        )
