import logging
import uuid
from collections.abc import Sequence

from app.modules.notifications.models import PushDevice
from app.modules.notifications.push_copy import render_push_copy
from app.modules.notifications.push_repository import PushDeviceRepository
from app.modules.notifications.push_sender import PushMessage
from app.modules.notifications.schemas import PushDeviceRegister, PushJob

logger = logging.getLogger("yupiboard.push")


class PushDeviceService:
    def __init__(self, push_device_repo: PushDeviceRepository) -> None:
        self.push_device_repo = push_device_repo

    async def register(self, user_id: uuid.UUID, data: PushDeviceRegister) -> None:
        """Also called when the app language changes, to re-tag the device."""
        await self.push_device_repo.upsert(
            user_id=user_id, token=data.token, language=data.language
        )

    async def unregister(self, user_id: uuid.UUID, token: str) -> None:
        await self.push_device_repo.delete_for_user(user_id, token)

    async def build_messages(self, jobs: Sequence[PushJob]) -> list[PushMessage]:
        devices = await self.push_device_repo.list_for_users(
            {job.user_id for job in jobs}
        )
        by_user: dict[uuid.UUID, list[PushDevice]] = {}
        for device in devices:
            by_user.setdefault(device.user_id, []).append(device)
        return [
            _build_message(job, device)
            for job in jobs
            for device in by_user.get(job.user_id, [])
        ]

    async def forget_tokens(self, tokens: set[str]) -> None:
        await self.push_device_repo.delete_tokens(tokens)


def _build_message(job: PushJob, device: PushDevice) -> PushMessage:
    title, body = _render(job, device)
    data = {
        "notification_id": str(job.notification_id),
        "notification_type": job.notification_type.value,
    }
    if job.event_id is not None:
        data["event_id"] = job.event_id
    return PushMessage(token=device.token, title=title, body=body, data=data)


def _render(job: PushJob, device: PushDevice) -> tuple[str, str]:
    """The localized text, or the stored English one when there is none for this job."""
    if job.push_copy is None:
        return job.title, job.message
    try:
        return render_push_copy(job.notification_type, job.push_copy, device.language)
    except KeyError:
        # A missing text or parameter must not cost the user the push, nor the rest of the batch.
        logger.exception("No push text for %s", job.notification_type)
        return job.title, job.message
