"""Localized push notification texts.

The stored notification keeps its English title and message for the web, which re-renders them
with the frontend's own translations. A push is shown by Android itself, so the backend renders
it in the language the device registered with. Wording mirrors what the web app shows for the
same notification (frontend `notifications.json`).
"""

from pydantic import BaseModel, Field

from app.modules.notifications.enums import (
    NotificationType,
    PushLanguage,
    PushVariant,
)


class PushCopy(BaseModel):
    """Values for the push text of a notification, which is written per notification type."""

    params: dict[str, str] = Field(default_factory=dict)
    variant: PushVariant | None = Field(
        default=None,
        description="Another wording of the type, for a different situation",
    )


_TITLES: dict[PushLanguage, dict[NotificationType, str]] = {
    PushLanguage.EN: {
        NotificationType.BOOKING_REQUESTED: "New Booking Request",
        NotificationType.BOOKING_APPROVED: "Application Approved",
        NotificationType.BOOKING_REJECTED: "Application Declined",
        NotificationType.BOOKING_CANCELLED_BY_PLAYER: "Booking Cancelled",
        NotificationType.BOOKING_CANCELLED_BY_SYSTEM: "Booking Closed",
        NotificationType.BOOKING_REMOVED_BY_ORGANIZER: "Removed from Event",
        NotificationType.WAITLIST_PROMOTED: "Added to Waitlist",
        NotificationType.EVENT_APPROVED: "Event Approved",
        NotificationType.EVENT_REJECTED: "Event Declined",
        NotificationType.REMINDER_24H: "Event Tomorrow",
        NotificationType.REMINDER_2H: "Event Starting Soon",
        NotificationType.EVENT_UPDATED: "Venue Details Updated",
        NotificationType.EVENT_CANCELLED: "Event Cancelled",
        NotificationType.NEW_EVENT_FROM_FOLLOWED: "New Event Created",
        NotificationType.REVIEW_REMINDER: "Rate Your Game Night",
        NotificationType.ATTENDANCE_MARKED: "Attendance Confirmed",
        NotificationType.PROMOTION_ACTIVATED: "Event Promoted",
        NotificationType.PROMOTION_FAILED: "Promotion Payment Failed",
        NotificationType.PROMOTION_REFUNDED: "Promotion Refunded",
        NotificationType.USER_VIOLATION_RECORDED: "Account Violation Recorded",
        NotificationType.ACCOUNT_TEMPORARILY_BANNED: "Account Temporarily Banned",
        NotificationType.ACCOUNT_UNBANNED: "Account Ban Expired",
    },
    PushLanguage.UK: {
        NotificationType.BOOKING_REQUESTED: "Нова заявка",
        NotificationType.BOOKING_APPROVED: "Заявку підтверджено",
        NotificationType.BOOKING_REJECTED: "Заявку відхилено",
        NotificationType.BOOKING_CANCELLED_BY_PLAYER: "Бронювання скасовано",
        NotificationType.BOOKING_CANCELLED_BY_SYSTEM: "Заявку закрито",
        NotificationType.BOOKING_REMOVED_BY_ORGANIZER: "Вас вилучено з події",
        NotificationType.WAITLIST_PROMOTED: "Вас додано в чергу",
        NotificationType.EVENT_APPROVED: "Подію схвалено",
        NotificationType.EVENT_REJECTED: "Подію відхилено",
        NotificationType.REMINDER_24H: "Подія вже завтра",
        NotificationType.REMINDER_2H: "Подія скоро почнеться",
        NotificationType.EVENT_UPDATED: "Деталі події оновлено",
        NotificationType.EVENT_CANCELLED: "Подію скасовано",
        NotificationType.NEW_EVENT_FROM_FOLLOWED: "Створено нову подію",
        NotificationType.REVIEW_REMINDER: "Оцініть ігровий вечір",
        NotificationType.ATTENDANCE_MARKED: "Присутність підтверджено",
        NotificationType.PROMOTION_ACTIVATED: "Подію просунуто",
        NotificationType.PROMOTION_FAILED: "Оплата просування не пройшла",
        NotificationType.PROMOTION_REFUNDED: "Кошти за просування повернено",
        NotificationType.USER_VIOLATION_RECORDED: "Зафіксовано порушення",
        NotificationType.ACCOUNT_TEMPORARILY_BANNED: "Акаунт тимчасово заблоковано",
        NotificationType.ACCOUNT_UNBANNED: "Блокування акаунта завершено",
    },
}

_MESSAGES: dict[PushLanguage, dict[NotificationType | PushVariant, str]] = {
    PushLanguage.EN: {
        NotificationType.BOOKING_REQUESTED: "{player} requested a seat at {event}.",
        NotificationType.BOOKING_APPROVED: (
            "Great news! {host} approved your request. Your seat is confirmed."
        ),
        NotificationType.BOOKING_REJECTED: (
            "Your booking request for {event} was declined by the organizer."
        ),
        NotificationType.BOOKING_CANCELLED_BY_PLAYER: (
            "A player cancelled their booking for {event}."
        ),
        NotificationType.BOOKING_CANCELLED_BY_SYSTEM: (
            "Your open booking for {event} was closed because the event has started."
        ),
        NotificationType.BOOKING_REMOVED_BY_ORGANIZER: (
            "The organizer has removed your confirmed seat for {event}."
        ),
        NotificationType.WAITLIST_PROMOTED: (
            "{event} is full. You've been added to the waitlist."
        ),
        NotificationType.EVENT_APPROVED: (
            "Your event {event} has been approved and published."
        ),
        NotificationType.EVENT_REJECTED: "Your event {event} was rejected: {reason}",
        NotificationType.EVENT_UPDATED: "Event details updated for {event}.",
        NotificationType.EVENT_CANCELLED: (
            "The event {event} has been cancelled by the organizer."
        ),
        PushVariant.EVENT_CANCELLED_BY_ACCOUNT_DELETION: "The event {event} has been cancelled.",
        PushVariant.REVIEW_REMINDER_FOR_ORGANIZER: (
            "{event} has finished. Mark attendance and rate your players "
            "within 48 hours."
        ),
        NotificationType.REVIEW_REMINDER: (
            "How was {event}? Rate the organizer within 48 hours."
        ),
        NotificationType.ATTENDANCE_MARKED: (
            "Your attendance at {event} was confirmed. You can now rate the "
            "organizer until 48 hours after the event ends."
        ),
        NotificationType.REMINDER_24H: (
            "{event} starts tomorrow at {time} ({address})."
        ),
        NotificationType.REMINDER_2H: (
            "{event} starts in 2 hours at {time} ({address})."
        ),
        NotificationType.NEW_EVENT_FROM_FOLLOWED: (
            "{host} published a new event: {event}."
        ),
        NotificationType.PROMOTION_ACTIVATED: (
            "Event {event} is promoted until {until}."
        ),
        NotificationType.PROMOTION_FAILED: (
            "Payment failed, the event was not promoted."
        ),
        NotificationType.PROMOTION_REFUNDED: (
            "The event {event} can no longer be promoted, so the payment has been refunded."
        ),
        NotificationType.USER_VIOLATION_RECORDED: (
            "A violation was recorded on your account: {reason}"
        ),
        NotificationType.ACCOUNT_TEMPORARILY_BANNED: (
            "Your account has been temporarily banned for 30 days until {until}."
        ),
        NotificationType.ACCOUNT_UNBANNED: (
            "Your temporary account ban has expired. You can sign in again."
        ),
    },
    PushLanguage.UK: {
        NotificationType.BOOKING_REQUESTED: (
            "{player} подав(ла) заявку на участь у події «{event}»."
        ),
        NotificationType.BOOKING_APPROVED: (
            "Чудові новини! {host} підтвердив вашу заявку. Місце за вами."
        ),
        NotificationType.BOOKING_REJECTED: (
            "Організатор відхилив вашу заявку на участь у події «{event}»."
        ),
        NotificationType.BOOKING_CANCELLED_BY_PLAYER: (
            "Гравець скасував бронювання на «{event}»."
        ),
        NotificationType.BOOKING_CANCELLED_BY_SYSTEM: (
            "Вашу відкриту заявку на подію «{event}» закрито, бо подія вже розпочалася."
        ),
        NotificationType.BOOKING_REMOVED_BY_ORGANIZER: (
            "Організатор скасував ваше підтверджене місце на події «{event}»."
        ),
        NotificationType.WAITLIST_PROMOTED: (
            "Стіл на «{event}» заповнений. Вас додано в чергу."
        ),
        NotificationType.EVENT_APPROVED: "Вашу подію «{event}» схвалено й опубліковано.",
        NotificationType.EVENT_REJECTED: "Вашу подію «{event}» відхилено: {reason}",
        NotificationType.EVENT_UPDATED: "Деталі події «{event}» оновлено.",
        NotificationType.EVENT_CANCELLED: ("Організатор скасував подію «{event}»."),
        PushVariant.EVENT_CANCELLED_BY_ACCOUNT_DELETION: "Подію «{event}» скасовано.",
        PushVariant.REVIEW_REMINDER_FOR_ORGANIZER: (
            "Подія «{event}» завершилася. Відмітьте присутність і оцініть "
            "гравців протягом 48 годин."
        ),
        NotificationType.REVIEW_REMINDER: (
            "Як пройшла подія «{event}»? Оцініть організатора протягом 48 годин."
        ),
        NotificationType.ATTENDANCE_MARKED: (
            "Вашу присутність на події «{event}» підтверджено. Ви можете оцінити "
            "організатора протягом 48 годин після завершення події."
        ),
        NotificationType.REMINDER_24H: (
            "Подія «{event}» розпочнеться завтра о {time} ({address})."
        ),
        NotificationType.REMINDER_2H: (
            "Подія «{event}» розпочнеться за 2 години о {time} ({address})."
        ),
        NotificationType.NEW_EVENT_FROM_FOLLOWED: (
            "{host} опублікував(ла) нову подію: «{event}»."
        ),
        NotificationType.PROMOTION_ACTIVATED: ("Подію «{event}» просунуто до {until}."),
        NotificationType.PROMOTION_FAILED: (
            "Оплата не пройшла, просування події не активовано."
        ),
        NotificationType.PROMOTION_REFUNDED: (
            "Подію «{event}» більше не можна просувати, тому оплату повернуто."
        ),
        NotificationType.USER_VIOLATION_RECORDED: (
            "На вашому акаунті зафіксовано порушення: {reason}"
        ),
        NotificationType.ACCOUNT_TEMPORARILY_BANNED: (
            "Ваш акаунт тимчасово заблоковано на 30 днів до {until}."
        ),
        NotificationType.ACCOUNT_UNBANNED: (
            "Термін тимчасового блокування минув. Ви знову можете увійти."
        ),
    },
}

_REASON: dict[PushLanguage, str] = {
    PushLanguage.EN: "Reason: {reason}",
    PushLanguage.UK: "Причина: {reason}",
}

# Messages that end with the organizer's optional reason, as the web app shows them.
_APPENDS_OPTIONAL_REASON = frozenset(
    {NotificationType.BOOKING_REJECTED, NotificationType.BOOKING_REMOVED_BY_ORGANIZER}
)


def render_push_copy(
    notification_type: NotificationType, copy: PushCopy, language: PushLanguage
) -> tuple[str, str]:
    """Title and body of a push in the given language.

    Raises `KeyError` when the type has no push text or a parameter is missing.
    """
    title = _TITLES[language][notification_type]
    message = _MESSAGES[language][copy.variant or notification_type].format(
        **copy.params
    )
    reason = copy.params.get("reason")
    if reason and notification_type in _APPENDS_OPTIONAL_REASON:
        message = f"{message} {_REASON[language].format(reason=reason)}"
    return title, message
