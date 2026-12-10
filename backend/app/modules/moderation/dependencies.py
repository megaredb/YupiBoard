from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.bookings.repository import BookingRepository
from app.modules.events.dependencies import get_event_repository
from app.modules.events.repository import EventRepository
from app.modules.moderation.ban_service import BanManagementService
from app.modules.moderation.repository import (
    AccountBanRepository,
    AuditLogRepository,
    ComplaintRepository,
    UserViolationRepository,
)
from app.modules.moderation.service import ModerationService
from app.modules.moderation.violation_service import UserViolationService
from app.modules.notifications.dependencies import get_notification_service
from app.modules.notifications.push_repository import PushDeviceRepository
from app.modules.notifications.service import NotificationService
from app.modules.users.repository import UserRepository


def get_audit_log_repository(session: SessionDep) -> AuditLogRepository:
    return AuditLogRepository(session)


def get_user_violation_repository(session: SessionDep) -> UserViolationRepository:
    return UserViolationRepository(session)


def get_moderation_service(
    event_repo: Annotated[EventRepository, Depends(get_event_repository)],
    audit_repo: Annotated[AuditLogRepository, Depends(get_audit_log_repository)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> ModerationService:
    return ModerationService(
        event_repo=event_repo,
        audit_repo=audit_repo,
        notification_service=notification_service,
    )


def get_user_violation_service(
    violation_repo: Annotated[
        UserViolationRepository, Depends(get_user_violation_repository)
    ],
) -> UserViolationService:
    return UserViolationService(violation_repo=violation_repo)


def get_ban_management_service(
    session: SessionDep,
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> BanManagementService:
    return BanManagementService(
        user_repo=UserRepository(session),
        ban_repo=AccountBanRepository(session),
        complaint_repo=ComplaintRepository(session),
        violation_repo=UserViolationRepository(session),
        audit_repo=AuditLogRepository(session),
        refresh_token_repo=RefreshTokenRepository(session),
        event_repo=EventRepository(session),
        booking_repo=BookingRepository(session),
        notification_service=notification_service,
        push_device_repo=PushDeviceRepository(session),
    )
