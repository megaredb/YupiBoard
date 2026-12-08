import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import StreamingResponse

from app.core.realtime import realtime_broker, user_channel
from app.modules.auth.dependencies import get_current_user
from app.modules.notifications.dependencies import (
    get_notification_service,
    get_push_device_service,
)
from app.modules.notifications.push_service import PushDeviceService
from app.modules.notifications.schemas import (
    DeletedCountResponse,
    MarkAllReadResponse,
    NotificationCountsRead,
    NotificationFilterParams,
    NotificationIdsRequest,
    NotificationMetadataFilter,
    NotificationPage,
    NotificationRead,
    PushDeviceRegister,
    PushDeviceUnregister,
    UnreadCountResponse,
)
from app.modules.notifications.service import NotificationService
from app.modules.users.models import User

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get(
    "/stream",
    summary="Server-Sent Events stream for real-time user notifications",
)
async def stream_notifications(
    current_user: Annotated[User, Depends(get_current_user)],
) -> StreamingResponse:
    return StreamingResponse(
        realtime_broker.subscribe(user_channel(current_user.id)),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.put(
    "/push-devices",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Register this device for push notifications, or update its language",
)
async def register_push_device(
    data: PushDeviceRegister,
    current_user: Annotated[User, Depends(get_current_user)],
    push_device_service: Annotated[PushDeviceService, Depends(get_push_device_service)],
) -> None:
    await push_device_service.register(current_user.id, data)


@router.post(
    "/push-devices/unregister",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Stop push notifications to this device (call before logging out)",
)
async def unregister_push_device(
    data: PushDeviceUnregister,
    current_user: Annotated[User, Depends(get_current_user)],
    push_device_service: Annotated[PushDeviceService, Depends(get_push_device_service)],
) -> None:
    # The token travels in the body: as a path segment it would end up in access logs.
    await push_device_service.unregister(current_user.id, data.token)


@router.get(
    "",
    response_model=NotificationPage,
    summary="List the current user's notifications, newest first",
)
async def list_notifications(
    filters: Annotated[NotificationFilterParams, Query()],
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> NotificationPage:
    items, total, total_pages = await notification_service.list_for_user(
        current_user.id, filters
    )
    return NotificationPage(
        items=[NotificationRead.model_validate(n) for n in items],
        total=total,
        page=filters.page,
        total_pages=total_pages,
    )


@router.get(
    "/counts",
    response_model=NotificationCountsRead,
    summary="Total and unread counters per notification tab",
)
async def get_notification_counts(
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> NotificationCountsRead:
    return await notification_service.get_counts(current_user.id)


@router.get(
    "/unread-count",
    response_model=UnreadCountResponse,
    summary="Number of unread notifications (bell badge)",
)
async def get_unread_count(
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> UnreadCountResponse:
    unread = await notification_service.get_unread_count(current_user.id)
    return UnreadCountResponse(unread=unread)


@router.post(
    "/read",
    response_model=MarkAllReadResponse,
    summary="Mark the given notifications as read",
)
async def mark_notifications_read(
    data: NotificationIdsRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> MarkAllReadResponse:
    updated = await notification_service.mark_many_as_read(data.ids, current_user.id)
    return MarkAllReadResponse(updated=updated)


@router.post(
    "/read-by-metadata",
    response_model=MarkAllReadResponse,
    summary="Mark notifications linked to an entity as read (e.g. booking_id)",
)
async def mark_notifications_read_by_metadata(
    data: NotificationMetadataFilter,
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> MarkAllReadResponse:
    updated = await notification_service.mark_as_read_by_metadata(
        current_user.id, data.key, data.value
    )
    return MarkAllReadResponse(updated=updated)


@router.post(
    "/read-all",
    response_model=MarkAllReadResponse,
    summary="Mark all of the current user's notifications as read",
)
async def mark_all_notifications_read(
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> MarkAllReadResponse:
    updated = await notification_service.mark_all_as_read(current_user.id)
    return MarkAllReadResponse(updated=updated)


@router.post(
    "/{notification_id}/read",
    response_model=NotificationRead,
    summary="Mark a single notification as read",
)
async def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> NotificationRead:
    notification = await notification_service.mark_as_read(
        notification_id, current_user.id
    )
    return NotificationRead.model_validate(notification)


@router.post(
    "/{notification_id}/unread",
    response_model=NotificationRead,
    summary="Mark a single notification as unread",
)
async def mark_notification_unread(
    notification_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> NotificationRead:
    notification = await notification_service.mark_as_unread(
        notification_id, current_user.id
    )
    return NotificationRead.model_validate(notification)


@router.delete(
    "",
    response_model=DeletedCountResponse,
    summary="Delete all (or only read) notifications of the current user",
)
async def delete_notifications(
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
    only_read: Annotated[
        bool, Query(description="Delete only already read notifications")
    ] = False,
) -> DeletedCountResponse:
    deleted = await notification_service.delete_all(
        current_user.id, only_read=only_read
    )
    return DeletedCountResponse(deleted=deleted)


@router.delete(
    "/{notification_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a single notification",
)
async def delete_notification(
    notification_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    notification_service: Annotated[
        NotificationService, Depends(get_notification_service)
    ],
) -> None:
    await notification_service.delete(notification_id, current_user.id)
