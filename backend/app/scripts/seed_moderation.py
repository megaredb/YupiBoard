"""Seed scenarios for reports, warnings (confirmed violations), bans and ban expiry.

Kept apart from ``seed.py`` so that file stays readable. Times are relative to "now", like the
rest of the seed data, so the ban that expires shortly after seeding is lifted by the scheduler
(``pnpm be scheduler`` + ``pnpm be worker``) within a couple of minutes.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event
from app.modules.moderation.models import (
    AccountBan,
    AdminAuditLog,
    AuditActionType,
    Complaint,
    ComplaintStatus,
    UserViolation,
)
from app.modules.notifications.enums import NotificationType
from app.modules.notifications.models import Notification
from app.modules.users.enums import UserStatus
from app.modules.users.models import User

DAY = timedelta(days=1)
MINUTE = timedelta(minutes=1)
AUTO_BAN_REASON = "Automatic ban: 3 confirmed violations within 90 days"


@dataclass(frozen=True)
class SeedComplaint:
    author: str
    event: str
    reason: str
    # None keeps the report pending in the admin queue.
    resolved_ago: timedelta | None = None
    status: ComplaintStatus = ComplaintStatus.VIOLATION_CONFIRMED


@dataclass(frozen=True)
class SeedBan:
    user: str
    reason: str
    issued_ago: timedelta
    duration: timedelta = 30 * DAY
    by_admin: bool = True
    # Reports whose confirmed violations caused an automatic ban.
    complaint_events: tuple[str, ...] = ()


SEED_COMPLAINTS = [
    # warned@: one warning.
    SeedComplaint("p1", "uno", "Asked players to pay outside the platform", 6 * DAY),
    SeedComplaint("p4", "uno", "Spam links in the event description"),
    # strikes@: two warnings; confirming the pending report bans the account.
    SeedComplaint("p1", "mafia", "Event description is misleading", 20 * DAY),
    SeedComplaint("p2", "mafia", "Organizer was rude to players", 5 * DAY),
    SeedComplaint("p3", "mafia", "Event is gambling for real money"),
    SeedComplaint(
        "p5", "mafia", "Started late", 2 * DAY, status=ComplaintStatus.REJECTED
    ),
    # autobanned@: three warnings led to an automatic ban.
    SeedComplaint("p1", "poker", "Gambling with real stakes", 40 * DAY),
    SeedComplaint("p2", "poker", "Collected entry fees in cash only", 30 * DAY),
    SeedComplaint("p4", "poker", "Event did not take place", 10 * DAY),
]  # fmt: skip

SEED_BANS = [
    SeedBan("banned", "Repeated harassment of players", issued_ago=5 * DAY),
    SeedBan("autobanned", AUTO_BAN_REASON, issued_ago=10 * DAY, by_admin=False,
            complaint_events=("poker",)),
    # Expires two minutes after seeding: the scheduler lifts it and sends a notification.
    SeedBan("banexpiring", "Fake events", issued_ago=30 * DAY - 2 * MINUTE),
    # Already lifted three days ago: the account is active again.
    SeedBan("unbanned", "No-shows at own events", issued_ago=33 * DAY),
]  # fmt: skip


def _note(
    user: User, kind: NotificationType, title: str, message: str, meta: dict[str, str]
) -> Notification:
    return Notification(
        user_id=user.id,
        notification_type=kind,
        title=title,
        message=message,
        metadata_payload=meta,
    )


def _add_complaints(
    session: AsyncSession,
    users: dict[str, User],
    events: dict[str, Event],
    now: datetime,
) -> list[tuple[SeedComplaint, Complaint]]:
    admin = users["admin"]
    created: list[tuple[SeedComplaint, Complaint]] = []
    for spec in SEED_COMPLAINTS:
        event = events[spec.event]
        resolved_at = now - spec.resolved_ago if spec.resolved_ago else None
        complaint = Complaint(
            id=uuid.uuid7(),
            author_id=users[spec.author].id,
            target_user_id=event.organizer_id,
            target_entity="Event",
            target_id=event.id,
            reason=spec.reason,
            status=spec.status if resolved_at else ComplaintStatus.PENDING,
            created_at=(resolved_at or now) - DAY,
            resolved_at=resolved_at,
        )
        session.add(complaint)
        created.append((spec, complaint))
        if resolved_at is None:
            continue
        session.add(
            AdminAuditLog(
                admin_id=admin.id,
                action_type=AuditActionType.COMPLAINT_RESOLVED,
                target_entity="Complaint",
                target_id=complaint.id,
                justification_reason=spec.status.value,
                executed_at=resolved_at,
            )
        )
    return created


def _add_violations(
    session: AsyncSession,
    users: dict[str, User],
    complaints: list[tuple[SeedComplaint, Complaint]],
    banned_events: set[str],
) -> None:
    by_id = {user.id: user for user in users.values()}
    for spec, complaint in complaints:
        if (
            spec.status != ComplaintStatus.VIOLATION_CONFIRMED
            or not complaint.resolved_at
        ):
            continue
        session.add(
            UserViolation(
                user_id=complaint.target_user_id,
                admin_id=users["admin"].id,
                reason=complaint.reason,
                complaint_id=complaint.id,
                created_at=complaint.resolved_at,
            )
        )
        # A violation that triggers a ban is announced by the ban notice instead.
        if spec.event in banned_events:
            continue
        session.add(
            _note(
                by_id[complaint.target_user_id],
                NotificationType.USER_VIOLATION_RECORDED,
                "Account Violation Recorded",
                f"A violation was recorded on your account: {complaint.reason}",
                {
                    "complaint_id": str(complaint.id),
                    "event_id": str(complaint.target_id),
                    "reason": complaint.reason,
                },
            )
        )


def _add_ban(
    session: AsyncSession,
    users: dict[str, User],
    spec: SeedBan,
    now: datetime,
) -> AccountBan:
    user = users[spec.user]
    issued_at = now - spec.issued_ago
    expires_at = issued_at + spec.duration
    is_active = expires_at > now
    admin_id = users["admin"].id if spec.by_admin else None
    ban = AccountBan(
        id=uuid.uuid7(),
        user_id=user.id,
        admin_id=admin_id,
        reason=spec.reason,
        issued_at=issued_at,
        expires_at=expires_at,
        is_active=is_active,
        # Already processed: the worker must not cancel events or notify again.
        effects_processed_at=issued_at,
    )
    session.add(ban)
    user.status = UserStatus.BANNED if is_active else UserStatus.ACTIVE
    user.banned_until = expires_at if is_active else None
    session.add(
        AdminAuditLog(
            admin_id=admin_id,
            action_type=AuditActionType.USER_BANNED,
            target_entity="User",
            target_id=user.id,
            justification_reason=spec.reason,
            executed_at=issued_at,
        )
    )
    session.add(
        _note(
            user,
            NotificationType.ACCOUNT_TEMPORARILY_BANNED,
            "Account temporarily banned",
            f"Your account has been temporarily banned for 30 days until "
            f"{expires_at.isoformat()}.",
            {"banned_until": expires_at.isoformat()},
        )
    )
    if not is_active:
        session.add(
            AdminAuditLog(
                admin_id=None,
                action_type=AuditActionType.BAN_EXPIRED,
                target_entity="User",
                target_id=user.id,
                justification_reason="Temporary ban expired",
                executed_at=expires_at,
            )
        )
        session.add(
            _note(
                user,
                NotificationType.ACCOUNT_UNBANNED,
                "Account ban expired",
                "Your temporary account ban has expired. You can sign in again.",
                {},
            )
        )
    return ban


async def seed_moderation(
    session: AsyncSession,
    users: dict[str, User],
    events: dict[str, Event],
    now: datetime,
) -> None:
    banned_events = {event for ban in SEED_BANS for event in ban.complaint_events}
    complaints = _add_complaints(session, users, events, now)
    _add_violations(session, users, complaints, banned_events)
    for spec in SEED_BANS:
        ban = _add_ban(session, users, spec, now)
        for complaint_spec, complaint in complaints:
            if complaint_spec.event in spec.complaint_events and complaint.resolved_at:
                complaint.ban_id = ban.id
