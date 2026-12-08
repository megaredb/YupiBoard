from enum import StrEnum


class NotificationType(StrEnum):
    # Requests & Approvals
    BOOKING_REQUESTED = "BOOKING_REQUESTED"
    BOOKING_APPROVED = "BOOKING_APPROVED"
    BOOKING_REJECTED = "BOOKING_REJECTED"
    BOOKING_CANCELLED_BY_PLAYER = "BOOKING_CANCELLED_BY_PLAYER"
    BOOKING_CANCELLED_BY_SYSTEM = "BOOKING_CANCELLED_BY_SYSTEM"
    BOOKING_REMOVED_BY_ORGANIZER = "BOOKING_REMOVED_BY_ORGANIZER"
    WAITLIST_PROMOTED = "WAITLIST_PROMOTED"
    EVENT_APPROVED = "EVENT_APPROVED"
    EVENT_REJECTED = "EVENT_REJECTED"
    USER_VIOLATION_RECORDED = "USER_VIOLATION_RECORDED"
    ACCOUNT_TEMPORARILY_BANNED = "ACCOUNT_TEMPORARILY_BANNED"
    ACCOUNT_UNBANNED = "ACCOUNT_UNBANNED"
    # Event Updates
    REMINDER_24H = "REMINDER_24H"
    REMINDER_2H = "REMINDER_2H"
    EVENT_UPDATED = "EVENT_UPDATED"
    EVENT_CANCELLED = "EVENT_CANCELLED"
    NEW_EVENT_FROM_FOLLOWED = "NEW_EVENT_FROM_FOLLOWED"
    REVIEW_REMINDER = "REVIEW_REMINDER"
    ATTENDANCE_MARKED = "ATTENDANCE_MARKED"
    # Payments
    PROMOTION_ACTIVATED = "PROMOTION_ACTIVATED"
    PROMOTION_FAILED = "PROMOTION_FAILED"
    PROMOTION_REFUNDED = "PROMOTION_REFUNDED"


class NotificationCategory(StrEnum):
    REQUESTS = "Requests"
    EVENT_UPDATES = "EventUpdates"
    SYSTEM = "System"


NOTIFICATION_CATEGORY: dict[NotificationType, NotificationCategory] = {
    NotificationType.BOOKING_REQUESTED: NotificationCategory.REQUESTS,
    NotificationType.BOOKING_APPROVED: NotificationCategory.REQUESTS,
    NotificationType.BOOKING_REJECTED: NotificationCategory.REQUESTS,
    NotificationType.BOOKING_CANCELLED_BY_PLAYER: NotificationCategory.REQUESTS,
    NotificationType.BOOKING_CANCELLED_BY_SYSTEM: NotificationCategory.REQUESTS,
    NotificationType.BOOKING_REMOVED_BY_ORGANIZER: NotificationCategory.REQUESTS,
    NotificationType.WAITLIST_PROMOTED: NotificationCategory.REQUESTS,
    NotificationType.EVENT_APPROVED: NotificationCategory.REQUESTS,
    NotificationType.EVENT_REJECTED: NotificationCategory.REQUESTS,
    NotificationType.USER_VIOLATION_RECORDED: NotificationCategory.SYSTEM,
    NotificationType.ACCOUNT_TEMPORARILY_BANNED: NotificationCategory.SYSTEM,
    NotificationType.ACCOUNT_UNBANNED: NotificationCategory.SYSTEM,
    NotificationType.REMINDER_24H: NotificationCategory.EVENT_UPDATES,
    NotificationType.REMINDER_2H: NotificationCategory.EVENT_UPDATES,
    NotificationType.EVENT_UPDATED: NotificationCategory.EVENT_UPDATES,
    NotificationType.EVENT_CANCELLED: NotificationCategory.EVENT_UPDATES,
    NotificationType.NEW_EVENT_FROM_FOLLOWED: NotificationCategory.EVENT_UPDATES,
    NotificationType.REVIEW_REMINDER: NotificationCategory.EVENT_UPDATES,
    NotificationType.ATTENDANCE_MARKED: NotificationCategory.EVENT_UPDATES,
    NotificationType.PROMOTION_ACTIVATED: NotificationCategory.SYSTEM,
    NotificationType.PROMOTION_FAILED: NotificationCategory.SYSTEM,
    NotificationType.PROMOTION_REFUNDED: NotificationCategory.SYSTEM,
}


def types_for(category: NotificationCategory) -> list[NotificationType]:
    return [t for t, c in NOTIFICATION_CATEGORY.items() if c is category]


class PushLanguage(StrEnum):
    """App languages a push notification can be written in (the frontend's locales)."""

    EN = "en"
    UK = "uk"


class PushVariant(StrEnum):
    """Another wording for a notification type that is sent in more than one situation."""

    EVENT_CANCELLED_BY_ACCOUNT_DELETION = "EVENT_CANCELLED_BY_ACCOUNT_DELETION"
    REVIEW_REMINDER_FOR_ORGANIZER = "REVIEW_REMINDER_FOR_ORGANIZER"


PUSH_VARIANT_TYPE: dict[PushVariant, NotificationType] = {
    PushVariant.EVENT_CANCELLED_BY_ACCOUNT_DELETION: NotificationType.EVENT_CANCELLED,
    PushVariant.REVIEW_REMINDER_FOR_ORGANIZER: NotificationType.REVIEW_REMINDER,
}
