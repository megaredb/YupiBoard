import logging
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from app.core.exceptions import ConflictException, ForbiddenException, NotFoundException
from app.core.realtime import realtime_broker
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.bookings.repository import BookingRepository
from app.modules.bookings.service import BookingService
from app.modules.events.models import EventStatus
from app.modules.events.repository import EventRepository
from app.modules.moderation.models import (
    AccountBan,
    AuditActionType,
    Complaint,
    ComplaintStatus,
)
from app.modules.moderation.repository import (
    AccountBanRepository,
    AuditLogRepository,
    ComplaintRepository,
    UserViolationRepository,
)
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.push_copy import PushCopy
from app.modules.notifications.push_repository import PushDeviceRepository
from app.modules.notifications.schemas import NotificationCreate
from app.modules.notifications.service import NotificationService
from app.modules.users.enums import UserStatus
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

logger = logging.getLogger("yupiboard.moderation")

BAN_DURATION = timedelta(days=30)


class BanManagementService:
    def __init__(
        self,
        *,
        user_repo: UserRepository,
        ban_repo: AccountBanRepository,
        complaint_repo: ComplaintRepository,
        violation_repo: UserViolationRepository,
        audit_repo: AuditLogRepository,
        refresh_token_repo: RefreshTokenRepository,
        event_repo: EventRepository,
        booking_repo: BookingRepository,
        notification_service: NotificationService,
        push_device_repo: PushDeviceRepository | None = None,
    ) -> None:
        self.user_repo = user_repo
        self.ban_repo = ban_repo
        self.complaint_repo = complaint_repo
        self.violation_repo = violation_repo
        self.audit_repo = audit_repo
        self.refresh_token_repo = refresh_token_repo
        self.event_repo = event_repo
        self.booking_repo = booking_repo
        self.notification_service = notification_service
        self.push_device_repo = push_device_repo

    async def submit_complaint(
        self, *, event_id: uuid.UUID, author: User, reason: str
    ) -> Complaint:
        event = await self.event_repo.lock_event(event_id)
        if event is None or event.is_deleted:
            raise NotFoundException("Event not found")
        now = datetime.now(UTC)
        if (
            event.status
            not in (EventStatus.PUBLISHED, EventStatus.ONGOING, EventStatus.COMPLETED)
            or now < event.end_datetime
            or now > event.end_datetime + timedelta(days=14)
        ):
            raise ConflictException(
                "Complaints can only be submitted within 14 days after an event ends"
            )
        if event.organizer_id == author.id:
            raise ForbiddenException(
                "Complaints can be submitted only about event organizers"
            )
        if not await self.booking_repo.has_complaint_eligible_booking(
            event.id, author.id
        ):
            raise ForbiddenException(
                "Only users with a booking for this event can submit a complaint"
            )
        if await self.complaint_repo.get_for_event_author(event.id, author.id):
            raise ConflictException("You have already reported this event")
        return await self.complaint_repo.create(
            author_id=author.id,
            target_user_id=event.organizer_id,
            target_entity="Event",
            target_id=event.id,
            reason=reason,
            status=ComplaintStatus.PENDING,
        )

    async def list_complaints(
        self,
        *,
        status: ComplaintStatus | None = None,
        target_user_id: uuid.UUID | None = None,
        query: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[Sequence[tuple[Complaint, str | None, str | None, int]], int, int]:
        return await self.complaint_repo.list_for_admin(
            status=status,
            target_user_id=target_user_id,
            query=query,
            at=datetime.now(UTC),
            page=page,
            limit=limit,
        )

    async def resolve_complaint(
        self,
        complaint_id: uuid.UUID,
        admin: User,
        decision: ComplaintStatus,
    ) -> tuple[Complaint, AccountBan | None]:
        if decision == ComplaintStatus.PENDING:
            raise ConflictException("A complaint can only be resolved or rejected")
        complaint = await self.complaint_repo.get_by_id_for_update(complaint_id)
        if complaint is None:
            raise NotFoundException("Complaint not found")
        if complaint.status != ComplaintStatus.PENDING:
            raise ConflictException("Resolved complaints cannot be changed")

        user = await self.user_repo.lock_by_id(complaint.target_user_id)
        if user is None or user.is_deleted:
            raise NotFoundException("User not found")

        now = datetime.now(UTC)
        await self.complaint_repo.update(
            complaint,
            status=decision,
            resolved_at=now,
        )
        await self.audit_repo.create_log(
            admin_id=admin.id,
            action_type=AuditActionType.COMPLAINT_RESOLVED,
            target_entity="Complaint",
            target_id=complaint.id,
            justification_reason=decision.value,
        )

        new_ban = None
        if decision == ComplaintStatus.VIOLATION_CONFIRMED:
            await self.violation_repo.create_violation(
                user_id=user.id,
                admin_id=admin.id,
                reason=complaint.reason,
                created_at=now,
                complaint_id=complaint.id,
            )
            counted = await self.complaint_repo.get_counted_for_auto_ban(user.id, now)
            if len(counted) >= 3 and not user.is_superuser:
                new_ban = await self._issue_ban(
                    user=user,
                    admin_id=None,
                    reason="Automatic ban: 3 confirmed violations within 90 days",
                    now=now,
                    complaints=counted[:3],
                )
            else:
                # A ban sends its own notice once its effects are processed.
                await self._notify_violation_recorded(complaint)
        return complaint, new_ban

    async def _notify_violation_recorded(self, complaint: Complaint) -> None:
        try:
            await self.notification_service.notify(
                NotificationCreate(
                    user_id=complaint.target_user_id,
                    notification_type=NotificationType.USER_VIOLATION_RECORDED,
                    title="Account Violation Recorded",
                    message=(
                        f"A violation was recorded on your account: {complaint.reason}"
                    ),
                    metadata_payload={
                        "complaint_id": str(complaint.id),
                        "event_id": str(complaint.target_id),
                        "reason": complaint.reason,
                    },
                    dedup_key=f"USER_VIOLATION_RECORDED:{complaint.id}",
                    push_copy=PushCopy(params={"reason": complaint.reason}),
                )
            )
        except Exception:
            logger.exception(
                "Could not notify user %s about violation %s",
                complaint.target_user_id,
                complaint.id,
            )

    async def ban_user(
        self, user_id: uuid.UUID, admin: User, reason: str
    ) -> AccountBan:
        user = await self.user_repo.lock_by_id(user_id)
        if user is None or user.is_deleted:
            raise NotFoundException("User not found")
        if user.is_superuser:
            raise ForbiddenException("Administrators cannot be banned")
        now = datetime.now(UTC)
        # An expired ban the scheduler has not lifted yet does not block a new one.
        if user.status == UserStatus.BANNED and (
            user.banned_until is None or user.banned_until > now
        ):
            raise ConflictException("User is already banned")
        return await self._issue_ban(
            user=user,
            admin_id=admin.id,
            reason=reason,
            now=now,
        )

    async def _issue_ban(
        self,
        *,
        user: User,
        admin_id: uuid.UUID | None,
        reason: str,
        now: datetime,
        complaints: Sequence[Complaint] = (),
    ) -> AccountBan:
        previous_ban = await self.ban_repo.lock_active_for_user(user.id)
        if previous_ban is not None:
            await self.ban_repo.update(previous_ban, is_active=False)

        expires_at = now + BAN_DURATION
        ban = await self.ban_repo.create(
            user_id=user.id,
            admin_id=admin_id,
            reason=reason,
            issued_at=now,
            expires_at=expires_at,
            is_active=True,
        )
        await self.user_repo.update(
            user,
            status=UserStatus.BANNED,
            banned_until=expires_at,
            session_version=user.session_version + 1,
        )
        await self.refresh_token_repo.revoke_all_for_user(user.id)
        if self.push_device_repo is not None:
            await self.push_device_repo.delete_all_for_user(user.id)
        for complaint in complaints:
            await self.complaint_repo.update(complaint, ban_id=ban.id)
        await self.audit_repo.create_log(
            admin_id=admin_id,
            action_type=AuditActionType.USER_BANNED,
            target_entity="User",
            target_id=user.id,
            justification_reason=reason,
        )
        # SRS V1.4 (3.2.24 / BR-18): apply event & booking cancellations atomically in the ban operation.
        await self._apply_ban_effects(ban, now, user=user)
        return ban

    async def expire_bans(self, at: datetime | None = None) -> int:
        now = at or datetime.now(UTC)
        expired = await self.ban_repo.lock_expired(now)
        unbanned_count = 0
        for ban in expired:
            user = await self.user_repo.lock_by_id(ban.user_id)
            await self.ban_repo.update(ban, is_active=False)
            if (
                user is None
                or user.status != UserStatus.BANNED
                or user.banned_until != ban.expires_at
            ):
                continue
            await self.user_repo.update(
                user,
                exclude_none=False,
                status=UserStatus.ACTIVE,
                banned_until=None,
            )
            unbanned_count += 1
            await self.audit_repo.create_log(
                admin_id=None,
                action_type=AuditActionType.BAN_EXPIRED,
                target_entity="User",
                target_id=user.id,
                justification_reason="Temporary ban expired",
            )
            try:
                await self.notification_service.notify(
                    NotificationCreate(
                        user_id=user.id,
                        notification_type=NotificationType.ACCOUNT_UNBANNED,
                        title="Account ban expired",
                        message=(
                            "Your temporary account ban has expired. "
                            "You can sign in again."
                        ),
                        dedup_key=f"ACCOUNT_UNBANNED:{ban.id}",
                        push_copy=PushCopy(),
                    )
                )
            except Exception:
                logger.exception(
                    "Could not notify user %s that their ban expired", user.id
                )
        return unbanned_count

    async def _apply_ban_effects(
        self, ban: AccountBan, now: datetime, *, user: User | None = None
    ) -> None:
        booking_service = BookingService(
            booking_repo=self.booking_repo,
            event_repo=self.event_repo,
            notification_service=self.notification_service,
        )
        if self.push_device_repo is not None:
            await self.push_device_repo.delete_all_for_user(ban.user_id)
        await self._cancel_banned_organizer_events(ban.user_id, now)
        bookings = await self.booking_repo.list_active_upcoming_for_user(ban.user_id)
        for booking in bookings:
            await booking_service.cancel_for_account_ban(
                booking.event_id,
                booking.id,
                ban.user_id,
                now,
            )
        if user is None:
            user = await self.user_repo.get_by_id(ban.user_id)
        if (
            ban.is_active
            and user is not None
            and user.status == UserStatus.BANNED
            and user.banned_until == ban.expires_at
            and now < ban.expires_at
        ):
            try:
                await self.notification_service.notify(
                    NotificationCreate(
                        user_id=ban.user_id,
                        notification_type=NotificationType.ACCOUNT_TEMPORARILY_BANNED,
                        title="Account temporarily banned",
                        message=(
                            "Your account has been temporarily banned for 30 days "
                            f"until {ban.expires_at.isoformat()}."
                        ),
                        metadata_payload={
                            "ban_id": str(ban.id),
                            "banned_until": ban.expires_at.isoformat(),
                        },
                        dedup_key=f"ACCOUNT_TEMPORARILY_BANNED:{ban.id}",
                        push_copy=PushCopy(),
                    )
                )
            except Exception:
                logger.exception(
                    "Could not notify user %s about account ban %s",
                    ban.user_id,
                    ban.id,
                )
        await self.ban_repo.update(ban, effects_processed_at=now)

    async def process_pending_effects(self, at: datetime | None = None) -> int:
        now = at or datetime.now(UTC)
        pending = await self.ban_repo.lock_pending_effects()
        for ban in pending:
            await self._apply_ban_effects(ban, now)
        return len(pending)

    async def _cancel_banned_organizer_events(
        self, organizer_id: uuid.UUID, now: datetime
    ) -> None:
        events = await self.event_repo.lock_cancellable_for_organizer(organizer_id, now)
        for event in events:
            if event.status == EventStatus.PUBLISHED and event.start_datetime <= now:
                continue
            recipient_ids = await self.event_repo.get_active_booking_user_ids(event.id)
            await self.event_repo.cancel_event(event)
            if recipient_ids:
                try:
                    await self.notification_service.notify_many(
                        [
                            NotificationCreate(
                                user_id=recipient_id,
                                notification_type=NotificationType.EVENT_CANCELLED,
                                title="Event Cancelled",
                                message=(
                                    f"The event {event.title} has been cancelled."
                                ),
                                metadata_payload={"event_id": str(event.id)},
                                dedup_key=(
                                    f"EVENT_CANCELLED_BAN:{event.id}:{recipient_id}"
                                ),
                                push_copy=PushCopy(params={"event": event.title}),
                            )
                            for recipient_id in recipient_ids
                        ]
                    )
                except Exception:
                    logger.exception(
                        "Could not notify participants of cancelled event %s", event.id
                    )
            await realtime_broker.publish_event_update(
                event.id,
                "event.updated",
                {
                    "event_id": str(event.id),
                    "status": EventStatus.CANCELLED.value,
                    "current_confirmed": 0,
                    "available_seats": event.max_players,
                    "is_verified": False,
                },
            )
