import base64
import json
import uuid
from collections.abc import AsyncGenerator
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.notifications.enums import (
    PUSH_VARIANT_TYPE,
    NotificationType,
    PushLanguage,
    PushVariant,
)
from app.modules.notifications.models import PushDevice
from app.modules.notifications.push_copy import (
    _MESSAGES,
    _TITLES,
    PushCopy,
    render_push_copy,
)
from app.modules.notifications.push_repository import PushDeviceRepository
from app.modules.notifications.push_service import PushDeviceService
from app.modules.notifications.schemas import NotificationCreate, PushJob
from app.modules.notifications.service import NotificationService

ALL_PARAMS = {
    "event": "Catan Night",
    "player": "Ann",
    "host": "Bob",
    "reason": "Full",
    "address": "Main St 1",
}


# --- copy ---


@pytest.mark.parametrize("language", list(PushLanguage))
def test_every_type_has_a_title(language: PushLanguage) -> None:
    assert set(_TITLES[language]) == set(NotificationType)


def test_languages_have_the_same_texts() -> None:
    assert set(_MESSAGES[PushLanguage.EN]) == set(_MESSAGES[PushLanguage.UK])


def _wording(key: NotificationType | PushVariant) -> tuple[NotificationType, PushCopy]:
    if isinstance(key, PushVariant):
        return PUSH_VARIANT_TYPE[key], PushCopy(params=ALL_PARAMS, variant=key)
    return key, PushCopy(params=ALL_PARAMS)


@pytest.mark.parametrize("language", list(PushLanguage))
@pytest.mark.parametrize("key", list(_MESSAGES[PushLanguage.EN]))
def test_every_message_renders(
    key: NotificationType | PushVariant, language: PushLanguage
) -> None:
    notification_type, copy = _wording(key)
    _, message = render_push_copy(notification_type, copy, language)
    assert "{" not in message


def test_every_variant_has_a_message() -> None:
    assert set(PushVariant) <= set(_MESSAGES[PushLanguage.EN])


def test_variant_must_belong_to_the_type() -> None:
    with pytest.raises(ValidationError):
        NotificationCreate(
            user_id=uuid.uuid7(),
            notification_type=NotificationType.EVENT_UPDATED,
            title="t",
            message="m",
            push_copy=PushCopy(variant=PushVariant.REVIEW_REMINDER_FOR_ORGANIZER),
        )


def test_renders_in_device_language() -> None:
    copy = PushCopy(
        params={"player": "Ann", "event": "Catan Night"},
    )
    assert render_push_copy(
        NotificationType.BOOKING_REQUESTED, copy, PushLanguage.EN
    ) == ("New Booking Request", "Ann requested a seat at Catan Night.")
    assert render_push_copy(
        NotificationType.BOOKING_REQUESTED, copy, PushLanguage.UK
    ) == (
        "Нова заявка",
        "Ann подав(ла) заявку на участь у події «Catan Night».",
    )


def test_optional_reason_is_appended_like_on_the_web() -> None:
    with_reason = PushCopy(
        params={"event": "Catan Night", "reason": "Too late"},
    )
    without_reason = PushCopy(params={"event": "Catan Night"})
    _, message = render_push_copy(
        NotificationType.BOOKING_REJECTED, with_reason, PushLanguage.UK
    )
    assert message.endswith("Причина: Too late")
    _, message = render_push_copy(
        NotificationType.BOOKING_REJECTED, without_reason, PushLanguage.EN
    )
    assert (
        message == "Your booking request for Catan Night was declined by the organizer."
    )


# --- message building ---


def _device(user_id: uuid.UUID, token: str, language: PushLanguage) -> PushDevice:
    return PushDevice(id=uuid.uuid7(), user_id=user_id, token=token, language=language)


@pytest.mark.asyncio
async def test_build_messages_localizes_per_device() -> None:
    user_id = uuid.uuid7()
    repo = AsyncMock()
    repo.list_for_users.return_value = [
        _device(user_id, "token-en", PushLanguage.EN),
        _device(user_id, "token-uk", PushLanguage.UK),
        _device(uuid.uuid7(), "someone-else", PushLanguage.EN),
    ]
    job = PushJob(
        user_id=user_id,
        notification_id=uuid.uuid7(),
        notification_type=NotificationType.EVENT_CANCELLED,
        title="Event Cancelled",
        message="The event Catan Night has been cancelled by the organizer.",
        push_copy=PushCopy(
            params={"event": "Catan Night"},
        ),
        event_id="event-1",
    )

    messages = await PushDeviceService(repo).build_messages([job])

    by_token = {message.token: message for message in messages}
    assert set(by_token) == {"token-en", "token-uk"}
    assert by_token["token-uk"].title == "Подію скасовано"
    assert by_token["token-uk"].body == "Організатор скасував подію «Catan Night»."
    assert by_token["token-en"].data == {
        "notification_id": str(job.notification_id),
        "notification_type": "EVENT_CANCELLED",
        "event_id": "event-1",
    }


@pytest.mark.asyncio
async def test_build_messages_without_copy_repeats_stored_text() -> None:
    user_id = uuid.uuid7()
    repo = AsyncMock()
    repo.list_for_users.return_value = [_device(user_id, "t", PushLanguage.UK)]
    job = PushJob(
        user_id=user_id,
        notification_id=uuid.uuid7(),
        notification_type=NotificationType.EVENT_UPDATED,
        title="Stored title",
        message="Stored message",
    )

    [message] = await PushDeviceService(repo).build_messages([job])

    assert (message.title, message.body) == ("Stored title", "Stored message")
    assert "event_id" not in message.data


@pytest.mark.asyncio
async def test_build_messages_falls_back_when_a_param_is_missing() -> None:
    user_id = uuid.uuid7()
    repo = AsyncMock()
    repo.list_for_users.return_value = [_device(user_id, "t", PushLanguage.UK)]
    job = PushJob(
        user_id=user_id,
        notification_id=uuid.uuid7(),
        notification_type=NotificationType.EVENT_UPDATED,
        title="Stored title",
        message="Stored message",
        push_copy=PushCopy(params={}),
    )

    [message] = await PushDeviceService(repo).build_messages([job])

    assert (message.title, message.body) == ("Stored title", "Stored message")


# --- enqueueing ---


@pytest.mark.asyncio
async def test_notify_enqueues_push_when_enabled(tmp_path: Path) -> None:
    key_file = tmp_path / "firebase-adminsdk.json"
    key_file.write_text("{}")
    repo = AsyncMock()
    user_id = uuid.uuid7()
    notification = AsyncMock(
        id=uuid.uuid7(),
        user_id=user_id,
        notification_type=NotificationType.EVENT_APPROVED,
        title="Event Approved",
        message="Your event X has been approved and published.",
        metadata_payload={"event_id": "event-1"},
    )
    repo.create_notification.return_value = notification
    service = NotificationService(repo, realtime=AsyncMock())
    copy = PushCopy(params={"event": "X"})

    with (
        patch.object(settings, "FIREBASE_CREDENTIALS_FILE", str(key_file)),
        patch(
            "app.modules.notifications.tasks.send_push_notifications.kiq",
            new_callable=AsyncMock,
        ) as kiq,
    ):
        await service.notify(
            NotificationCreate(
                user_id=user_id,
                notification_type=NotificationType.EVENT_APPROVED,
                title="Event Approved",
                message="Your event X has been approved and published.",
                push_copy=copy,
            )
        )

    assert kiq.await_args is not None
    [jobs] = kiq.await_args.args
    assert jobs[0]["event_id"] == "event-1"
    assert jobs[0]["push_copy"] == copy.model_dump(mode="json")


@pytest.mark.parametrize(
    "raw_value",
    [
        json.dumps({"type": "service_account", "project_id": "yupiboard-test"}),
        base64.b64encode(
            json.dumps(
                {"type": "service_account", "project_id": "yupiboard-test"}
            ).encode("utf-8")
        ).decode("ascii"),
    ],
)
def test_firebase_credentials_json_parses_raw_and_base64(
    monkeypatch: pytest.MonkeyPatch, raw_value: str
) -> None:
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS_JSON", raw_value)
    assert settings.firebase_credentials_info == {
        "type": "service_account",
        "project_id": "yupiboard-test",
    }
    assert settings.is_push_enabled is True


@pytest.mark.parametrize("raw_value", ["", "   ", "not-valid-base64!", "[]"])
def test_firebase_credentials_json_ignores_invalid_values(
    monkeypatch: pytest.MonkeyPatch, raw_value: str
) -> None:
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS_JSON", raw_value)
    assert settings.firebase_credentials_info is None
    assert settings.is_push_enabled is False


@pytest.mark.asyncio
@pytest.mark.parametrize("key_file", [None, "secrets/missing-firebase-adminsdk.json"])
async def test_notify_skips_push_when_disabled(key_file: str | None) -> None:
    repo = AsyncMock()
    service = NotificationService(repo, realtime=AsyncMock())
    with (
        patch.object(settings, "FIREBASE_CREDENTIALS_FILE", key_file),
        patch(
            "app.modules.notifications.tasks.send_push_notifications.kiq",
            new_callable=AsyncMock,
        ) as kiq,
    ):
        await service.notify(
            NotificationCreate(
                user_id=uuid.uuid7(),
                notification_type=NotificationType.EVENT_UPDATED,
                title="t",
                message="m",
            )
        )
    kiq.assert_not_awaited()


# --- API ---


@pytest_asyncio.fixture(loop_scope="function")
async def push_token(db_session: AsyncSession) -> AsyncGenerator[str]:
    """A fake token whose device row is removed afterwards: tests share the dev database."""
    token = f"fcm-test-{uuid.uuid7().hex}"
    yield token
    await db_session.execute(delete(PushDevice).where(PushDevice.token == token))
    await db_session.commit()


async def _devices(db_session: AsyncSession, token: str) -> list[PushDevice]:
    db_session.expire_all()
    result = await db_session.execute(
        select(PushDevice).where(PushDevice.token == token)
    )
    return list(result.scalars().all())


@pytest.mark.asyncio
async def test_register_update_and_unregister_device(
    async_client: AsyncClient,
    db_session: AsyncSession,
    create_mock_user,
    push_token: str,
) -> None:
    user, access_token = await create_mock_user()
    user_id = user.id
    headers = {"Authorization": f"Bearer {access_token}"}
    token = push_token

    response = await async_client.put(
        "/api/v1/notifications/push-devices",
        json={"token": token, "language": "en"},
        headers=headers,
    )
    assert response.status_code == 204
    response = await async_client.put(
        "/api/v1/notifications/push-devices",
        json={"token": token, "language": "uk"},
        headers=headers,
    )
    assert response.status_code == 204
    [device] = await _devices(db_session, token)
    assert (device.user_id, device.language) == (user_id, PushLanguage.UK)

    response = await async_client.post(
        "/api/v1/notifications/push-devices/unregister",
        json={"token": token},
        headers=headers,
    )
    assert response.status_code == 204
    assert await _devices(db_session, token) == []


@pytest.mark.asyncio
async def test_token_moves_to_the_user_who_signs_in(
    async_client: AsyncClient,
    db_session: AsyncSession,
    create_mock_user,
    push_token: str,
) -> None:
    _, first_token = await create_mock_user()
    second, second_token = await create_mock_user()
    second_id = second.id
    token = push_token

    for access_token in (first_token, second_token):
        await async_client.put(
            "/api/v1/notifications/push-devices",
            json={"token": token, "language": "en"},
            headers={"Authorization": f"Bearer {access_token}"},
        )

    [device] = await _devices(db_session, token)
    assert device.user_id == second_id


@pytest.mark.asyncio
async def test_cannot_unregister_another_users_device(
    async_client: AsyncClient,
    db_session: AsyncSession,
    create_mock_user,
    push_token: str,
) -> None:
    owner, _ = await create_mock_user()
    _, other_token = await create_mock_user()
    token = push_token
    await PushDeviceRepository(db_session).upsert(
        user_id=owner.id, token=token, language=PushLanguage.EN
    )
    await db_session.commit()

    await async_client.post(
        "/api/v1/notifications/push-devices/unregister",
        json={"token": token},
        headers={"Authorization": f"Bearer {other_token}"},
    )

    assert len(await _devices(db_session, token)) == 1


@pytest.mark.asyncio
async def test_register_rejects_unknown_language(
    async_client: AsyncClient, create_mock_user
) -> None:
    _, access_token = await create_mock_user()
    response = await async_client.put(
        "/api/v1/notifications/push-devices",
        json={"token": "t", "language": "de"},
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert response.status_code == 422
