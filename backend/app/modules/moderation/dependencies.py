from typing import Annotated

from fastapi import Depends

from app.core.database import SessionDep
from app.modules.auth.repository import RefreshTokenRepository
from app.modules.events.dependencies import get_event_repository
from app.modules.events.repository import EventRepository
from app.modules.moderation.repository import (
    AuditLogRepository,
    UserViolationRepository,
)
from app.modules.moderation.service import ModerationService
from app.modules.moderation.violation_service import UserViolationService
from app.modules.notifications.dependencies import get_notification_service
from app.modules.notifications.service import NotificationService
from app.modules.users.dependencies import get_user_repository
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
    session: SessionDep,
    user_repo: Annotated[UserRepository, Depends(get_user_repository)],
    violation_repo: Annotated[
        UserViolationRepository, Depends(get_user_violation_repository)
    ],
    audit_repo: Annotated[AuditLogRepository, Depends(get_audit_log_repository)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> UserViolationService:
    return UserViolationService(
        user_repo=user_repo,
        violation_repo=violation_repo,
        audit_repo=audit_repo,
        notification_service=notification_service,
        token_repo=RefreshTokenRepository(session),
    )
