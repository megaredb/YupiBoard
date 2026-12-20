"""Firebase Cloud Messaging delivery."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import firebase_admin
from firebase_admin import credentials, messaging

from app.core.config import settings

logger = logging.getLogger("yupiboard.push")

# FCM accepts at most 500 messages per batch request.
FCM_BATCH_SIZE = 500
_FIREBASE_APP_NAME = "yupiboard-push"
# Created by the app (frontend `PUSH_CHANNEL_ID`); users can mute it in Android settings.
ANDROID_CHANNEL_ID = "yupiboard_notifications"


@dataclass(frozen=True, slots=True)
class PushMessage:
    token: str
    title: str
    body: str
    data: dict[str, str]


def _get_app() -> firebase_admin.App:
    cred_source: dict[str, Any] | Path | None = (
        settings.firebase_credentials_info or settings.firebase_credentials_path
    )
    if cred_source is None:
        raise RuntimeError(
            "Neither FIREBASE_CREDENTIALS_JSON nor a valid FIREBASE_CREDENTIALS_FILE is set"
        )
    try:
        return firebase_admin.get_app(_FIREBASE_APP_NAME)
    except ValueError:
        return firebase_admin.initialize_app(
            credentials.Certificate(cred_source),
            name=_FIREBASE_APP_NAME,
        )


def _to_fcm(message: PushMessage) -> messaging.Message:
    return messaging.Message(
        token=message.token,
        notification=messaging.Notification(title=message.title, body=message.body),
        data=message.data,
        android=messaging.AndroidConfig(
            priority="high",
            notification=messaging.AndroidNotification(channel_id=ANDROID_CHANNEL_ID),
        ),
    )


def _is_dead_token(error: Exception | None) -> bool:
    # The app was uninstalled, the token expired, or it belongs to another Firebase project.
    return isinstance(
        error, messaging.UnregisteredError | messaging.SenderIdMismatchError
    )


@dataclass(frozen=True, slots=True)
class PushMessageResult:
    sent: bool
    dead_token: bool = False
    error: str | None = None


@dataclass(frozen=True, slots=True)
class PushSendOutcome:
    results: list[PushMessageResult]
    dead_tokens: set[str]


async def send_push_messages_detailed(
    messages: Sequence[PushMessage],
) -> PushSendOutcome:
    """Sends messages and returns a per-message outcome aligned 1-to-1 with `messages`."""
    results: list[PushMessageResult] = []
    dead_tokens: set[str] = set()
    app = _get_app()
    for start in range(0, len(messages), FCM_BATCH_SIZE):
        batch = messages[start : start + FCM_BATCH_SIZE]
        response = await messaging.send_each_async(
            [_to_fcm(message) for message in batch], app=app
        )
        for message, result in zip(batch, response.responses, strict=True):
            if result.success:
                results.append(PushMessageResult(sent=True))
            elif _is_dead_token(result.exception):
                dead_tokens.add(message.token)
                results.append(
                    PushMessageResult(
                        sent=False,
                        dead_token=True,
                        error="Device token invalid",
                    )
                )
            else:
                err_msg = (
                    str(result.exception) if result.exception else "Unknown FCM error"
                )
                results.append(PushMessageResult(sent=False, error=err_msg))
                logger.warning("FCM push failed: %s", err_msg)
    return PushSendOutcome(results=results, dead_tokens=dead_tokens)


async def send_push_messages(messages: Sequence[PushMessage]) -> set[str]:
    """Sends the messages and returns the tokens FCM reported as no longer valid."""
    outcome = await send_push_messages_detailed(messages)
    return outcome.dead_tokens
