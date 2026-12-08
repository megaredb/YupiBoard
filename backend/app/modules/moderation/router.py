import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.exceptions import BadRequestException
from app.modules.auth.dependencies import get_current_superuser
from app.modules.events.models import EventStatus
from app.modules.events.schemas import EventRead, Latitude, Longitude, SortOrder
from app.modules.moderation.dependencies import (
    get_moderation_service,
    get_user_violation_service,
)
from app.modules.moderation.schemas import (
    AdminAuditLogPage,
    AdminUserViolationPage,
    EventRejectRequest,
    ModerationQueuePage,
    ModerationSortBy,
    UserViolationCreate,
    UserViolationRecordResult,
)
from app.modules.moderation.service import ModerationService
from app.modules.moderation.violation_service import UserViolationService
from app.modules.users.models import User

router = APIRouter(
    prefix="/moderation",
    tags=["moderation"],
    dependencies=[Depends(get_current_superuser)],
)


@router.get(
    "/events",
    response_model=ModerationQueuePage,
    summary="List events awaiting or matching moderation status (admin only)",
)
async def list_moderation_events(
    service: Annotated[ModerationService, Depends(get_moderation_service)],
    event_status: Annotated[
        EventStatus | None, Query(alias="status")
    ] = EventStatus.ON_MODERATION,
    q: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=100,
            description="Search in title, game title and organizer name",
        ),
    ] = None,
    sort_by: Annotated[ModerationSortBy, Query()] = ModerationSortBy.CREATED,
    sort_order: Annotated[SortOrder, Query()] = SortOrder.ASC,
    lat: Annotated[
        Latitude | None, Query(description="Origin for distance sort")
    ] = None,
    lon: Annotated[
        Longitude | None, Query(description="Origin for distance sort")
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ModerationQueuePage:
    if sort_by == ModerationSortBy.DISTANCE and (lat is None or lon is None):
        raise BadRequestException("lat and lon are required to sort by distance")
    return await service.list_queue(
        status=event_status,
        query=q,
        sort_by=sort_by,
        sort_order=sort_order,
        origin=(lat, lon) if lat is not None and lon is not None else None,
        page=page,
        limit=limit,
    )


@router.post(
    "/events/{event_id}/approve",
    response_model=EventRead,
    summary="Approve an event in moderation and publish it (admin only)",
)
async def approve_event(
    event_id: uuid.UUID,
    admin: Annotated[User, Depends(get_current_superuser)],
    service: Annotated[ModerationService, Depends(get_moderation_service)],
) -> EventRead:
    return await service.approve_event(event_id, admin)


@router.post(
    "/events/{event_id}/reject",
    response_model=EventRead,
    summary="Reject an event in moderation with mandatory reason (admin only)",
)
async def reject_event(
    event_id: uuid.UUID,
    payload: EventRejectRequest,
    admin: Annotated[User, Depends(get_current_superuser)],
    service: Annotated[ModerationService, Depends(get_moderation_service)],
) -> EventRead:
    return await service.reject_event(event_id, admin, payload.reason)


@router.get(
    "/audit-logs",
    response_model=AdminAuditLogPage,
    summary="List administrative moderation audit logs (admin only)",
)
async def list_audit_logs(
    service: Annotated[ModerationService, Depends(get_moderation_service)],
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    target_entity: Annotated[str | None, Query()] = None,
    action_type: Annotated[str | None, Query()] = None,
) -> AdminAuditLogPage:
    return await service.list_audit_logs(
        page=page,
        limit=limit,
        target_entity=target_entity,
        action_type=action_type,
    )


@router.get(
    "/violations",
    response_model=AdminUserViolationPage,
    summary="List recorded user violations (admin only)",
)
async def list_user_violations(
    service: Annotated[
        UserViolationService, Depends(get_user_violation_service)
    ],
    user_id: Annotated[uuid.UUID | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AdminUserViolationPage:
    items, total, total_pages = await service.list_for_admin(
        user_id=user_id, page=page, limit=limit
    )
    return AdminUserViolationPage(
        items=list(items), total=total, page=page, total_pages=total_pages
    )


@router.post(
    "/users/{user_id}/violations",
    response_model=UserViolationRecordResult,
    status_code=status.HTTP_201_CREATED,
    summary="Record a user violation (admin only)",
)
async def record_user_violation(
    user_id: uuid.UUID,
    payload: UserViolationCreate,
    admin: Annotated[User, Depends(get_current_superuser)],
    service: Annotated[
        UserViolationService, Depends(get_user_violation_service)
    ],
) -> UserViolationRecordResult:
    violation, user, recent_count, auto_banned = await service.record_violation(
        user_id, admin, payload.reason
    )
    return UserViolationRecordResult(
        violation={
            "id": violation.id,
            "user_id": user.id,
            "user_email": user.email,
            "admin_id": violation.admin_id,
            "reason": violation.reason,
            "created_at": violation.created_at,
            "user_status": user.status,
            "banned_until": user.banned_until,
        },
        violations_in_last_30_days=recent_count,
        auto_banned=auto_banned,
    )
