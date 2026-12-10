from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.database import SessionDep
from app.core.exceptions import BadRequestException, NotFoundException
from app.core.types import UUID7
from app.modules.auth.dependencies import get_current_superuser
from app.modules.maintenance.repository import MaintenanceNoticeRepository
from app.modules.maintenance.schemas import (
    MaintenanceNoticeCreate,
    MaintenanceNoticeRead,
    MaintenanceNoticeUpdate,
)
from app.modules.users.models import User

router = APIRouter(prefix="/maintenance", tags=["maintenance"])


def get_maintenance_repository(session: SessionDep) -> MaintenanceNoticeRepository:
    return MaintenanceNoticeRepository(session)


@router.get(
    "",
    response_model=list[MaintenanceNoticeRead],
    summary="List currently active/upcoming maintenance notices (public)",
)
async def list_active_maintenance_notices(
    repo: Annotated[MaintenanceNoticeRepository, Depends(get_maintenance_repository)],
) -> list[MaintenanceNoticeRead]:
    notices = await repo.list_active()
    return [MaintenanceNoticeRead.model_validate(n) for n in notices]


@router.get(
    "/all",
    response_model=list[MaintenanceNoticeRead],
    summary="List all maintenance notices (admin only)",
)
async def list_all_maintenance_notices(
    _admin: Annotated[User, Depends(get_current_superuser)],
    repo: Annotated[MaintenanceNoticeRepository, Depends(get_maintenance_repository)],
) -> list[MaintenanceNoticeRead]:
    notices = await repo.list_all_ordered()
    return [MaintenanceNoticeRead.model_validate(n) for n in notices]


@router.post(
    "",
    response_model=MaintenanceNoticeRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a scheduled maintenance notice (admin only)",
)
async def create_maintenance_notice(
    payload: MaintenanceNoticeCreate,
    admin: Annotated[User, Depends(get_current_superuser)],
    repo: Annotated[MaintenanceNoticeRepository, Depends(get_maintenance_repository)],
) -> MaintenanceNoticeRead:
    notice = await repo.create(
        title=payload.title.strip(),
        message=payload.message.strip(),
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        is_active=payload.is_active,
        created_by_id=admin.id,
    )
    return MaintenanceNoticeRead.model_validate(notice)


@router.patch(
    "/{notice_id}",
    response_model=MaintenanceNoticeRead,
    summary="Update a scheduled maintenance notice (admin only)",
)
async def update_maintenance_notice(
    notice_id: UUID7,
    payload: MaintenanceNoticeUpdate,
    _admin: Annotated[User, Depends(get_current_superuser)],
    repo: Annotated[MaintenanceNoticeRepository, Depends(get_maintenance_repository)],
) -> MaintenanceNoticeRead:
    notice = await repo.get_by_id(notice_id)
    if notice is None:
        raise NotFoundException("Maintenance notice not found")

    updates = payload.model_dump(exclude_unset=True)
    if "title" in updates and updates["title"] is not None:
        updates["title"] = updates["title"].strip()
    if "message" in updates and updates["message"] is not None:
        updates["message"] = updates["message"].strip()

    new_starts = updates.get("starts_at", notice.starts_at)
    new_ends = updates.get("ends_at", notice.ends_at)
    if new_ends <= new_starts:
        raise BadRequestException("ends_at must be later than starts_at")

    updated = await repo.update(notice, **updates)
    return MaintenanceNoticeRead.model_validate(updated)


@router.delete(
    "/{notice_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a scheduled maintenance notice (admin only)",
)
async def delete_maintenance_notice(
    notice_id: UUID7,
    _admin: Annotated[User, Depends(get_current_superuser)],
    repo: Annotated[MaintenanceNoticeRepository, Depends(get_maintenance_repository)],
) -> None:
    notice = await repo.get_by_id(notice_id)
    if notice is None:
        raise NotFoundException("Maintenance notice not found")
    await repo.delete(notice)
