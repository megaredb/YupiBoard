"""Firebase Cloud Messaging delivery."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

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
    key_path = settings.firebase_credentials_path
    if key_path is None:
        raise RuntimeError("FIREBASE_CREDENTIALS_FILE is unset or not a file")
    try:
        return firebase_admin.get_app(_FIREBASE_APP_NAME)
    except ValueError:
        return firebase_admin.initialize_app(
            credentials.Certificate(key_path),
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


async def send_push_messages(messages: Sequence[PushMessage]) -> set[str]:
    """Sends the messages and returns the tokens FCM reported as no longer valid."""
    dead_tokens: set[str] = set()
    app = _get_app()
    for start in range(0, len(messages), FCM_BATCH_SIZE):
        batch = messages[start : start + FCM_BATCH_SIZE]
        response = await messaging.send_each_async(
            [_to_fcm(message) for message in batch], app=app
        )
        for message, result in zip(batch, response.responses, strict=True):
            if result.success:
                continue
            if _is_dead_token(result.exception):
                dead_tokens.add(message.token)
            else:
                logger.warning("FCM push failed: %s", result.exception)
    return dead_tokens
