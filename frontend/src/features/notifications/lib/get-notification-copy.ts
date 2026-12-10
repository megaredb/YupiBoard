import type { TFunction } from "i18next";
import type { NotificationRead, NotificationType } from "@/shared/api/generated/model";
import { formatShortDateTime, formatTime } from "@/shared/lib/format/format-date";

const TITLE_KEYS: Record<NotificationType, `notifications.types.${NotificationType}.title`> = {
  BOOKING_REQUESTED: "notifications.types.BOOKING_REQUESTED.title",
  BOOKING_APPROVED: "notifications.types.BOOKING_APPROVED.title",
  BOOKING_REJECTED: "notifications.types.BOOKING_REJECTED.title",
  BOOKING_CANCELLED_BY_PLAYER: "notifications.types.BOOKING_CANCELLED_BY_PLAYER.title",
  BOOKING_CANCELLED_BY_SYSTEM: "notifications.types.BOOKING_CANCELLED_BY_SYSTEM.title",
  BOOKING_REMOVED_BY_ORGANIZER: "notifications.types.BOOKING_REMOVED_BY_ORGANIZER.title",
  WAITLIST_PROMOTED: "notifications.types.WAITLIST_PROMOTED.title",
  EVENT_CANCELLED: "notifications.types.EVENT_CANCELLED.title",
  EVENT_APPROVED: "notifications.types.EVENT_APPROVED.title",
  EVENT_REJECTED: "notifications.types.EVENT_REJECTED.title",
  EVENT_UPDATED: "notifications.types.EVENT_UPDATED.title",
  REMINDER_24H: "notifications.types.REMINDER_24H.title",
  REMINDER_2H: "notifications.types.REMINDER_2H.title",
  NEW_EVENT_FROM_FOLLOWED: "notifications.types.NEW_EVENT_FROM_FOLLOWED.title",
  REVIEW_REMINDER: "notifications.types.REVIEW_REMINDER.title",
  ATTENDANCE_MARKED: "notifications.types.ATTENDANCE_MARKED.title",
  PROMOTION_ACTIVATED: "notifications.types.PROMOTION_ACTIVATED.title",
  PROMOTION_FAILED: "notifications.types.PROMOTION_FAILED.title",
  PROMOTION_REFUNDED: "notifications.types.PROMOTION_REFUNDED.title",
  USER_VIOLATION_RECORDED: "notifications.types.USER_VIOLATION_RECORDED.title",
  ACCOUNT_TEMPORARILY_BANNED: "notifications.types.ACCOUNT_TEMPORARILY_BANNED.title",
  ACCOUNT_UNBANNED: "notifications.types.ACCOUNT_UNBANNED.title",
};

const REQUESTED_RE = /^(.+) requested a seat at (.+)\.$/;
const APPROVED_RE = /^Great news! Host (.+) has approved your booking request\./;
const NEW_EVENT_FROM_FOLLOWED_RE = /^(.+) created a new event: (.+)\.$/;

type EventMessageKey =
  | "notifications.types.BOOKING_REJECTED.message"
  | "notifications.types.BOOKING_CANCELLED_BY_PLAYER.message"
  | "notifications.types.BOOKING_REMOVED_BY_ORGANIZER.message"
  | "notifications.types.WAITLIST_PROMOTED.message"
  | "notifications.types.EVENT_CANCELLED.message";

const EVENT_MESSAGE_RULES: Partial<
  Record<NotificationType, { pattern: RegExp; key: EventMessageKey }>
> = {
  BOOKING_REJECTED: {
    pattern: /^Your booking request for (.+) was declined by the organizer\.$/,
    key: "notifications.types.BOOKING_REJECTED.message",
  },
  BOOKING_CANCELLED_BY_PLAYER: {
    pattern: /^A player cancelled their booking for (.+)\.$/,
    key: "notifications.types.BOOKING_CANCELLED_BY_PLAYER.message",
  },
  BOOKING_REMOVED_BY_ORGANIZER: {
    pattern: /^The organizer has removed your confirmed seat for (.+)\.$/,
    key: "notifications.types.BOOKING_REMOVED_BY_ORGANIZER.message",
  },
  WAITLIST_PROMOTED: {
    pattern: /^The table for (.+) is currently full\./,
    key: "notifications.types.WAITLIST_PROMOTED.message",
  },
  EVENT_CANCELLED: {
    pattern: /^The event (.+) has been cancelled by the organizer\.$/,
    key: "notifications.types.EVENT_CANCELLED.message",
  },
};

function readMetaString(payload: NotificationRead["metadata_payload"], key: string): string | null {
  const value = payload?.[key];
  return typeof value === "string" && value.length > 0 ? value : null;
}

function formatRequestedMessage(notification: NotificationRead, t: TFunction): string | null {
  const match = REQUESTED_RE.exec(notification.message);
  const player = readMetaString(notification.metadata_payload, "player_name") ?? match?.[1];
  const event = readMetaString(notification.metadata_payload, "event_title") ?? match?.[2];
  return player && event
    ? t("notifications.types.BOOKING_REQUESTED.message", { player, event })
    : null;
}

function formatApprovedMessage(notification: NotificationRead, t: TFunction): string | null {
  const match = APPROVED_RE.exec(notification.message);
  const host = readMetaString(notification.metadata_payload, "host_name") ?? match?.[1];
  return host ? t("notifications.types.BOOKING_APPROVED.message", { host }) : null;
}

function formatNewEventFromFollowed(notification: NotificationRead, t: TFunction): string | null {
  const match = NEW_EVENT_FROM_FOLLOWED_RE.exec(notification.message);
  const host = readMetaString(notification.metadata_payload, "host_name") ?? match?.[1];
  const event = readMetaString(notification.metadata_payload, "event_title") ?? match?.[2];
  return host && event
    ? t("notifications.types.NEW_EVENT_FROM_FOLLOWED.message", { host, event })
    : null;
}

function formatEventMessage(notification: NotificationRead, t: TFunction): string | null {
  const rule = EVENT_MESSAGE_RULES[notification.notification_type];
  if (!rule) return null;
  const event =
    readMetaString(notification.metadata_payload, "event_title") ??
    rule.pattern.exec(notification.message)?.[1];
  if (!event) return null;
  const baseMessage = t(rule.key, { event });
  const reason = readMetaString(notification.metadata_payload, "reason");
  return reason ? `${baseMessage} ${t("notifications.reason", { reason })}` : baseMessage;
}

function formatReminderMessage(notification: NotificationRead, t: TFunction): string | null {
  const payload = notification.metadata_payload;
  const event = readMetaString(payload, "event_title");
  const start = readMetaString(payload, "start_datetime");
  const address = readMetaString(payload, "location_name") ?? readMetaString(payload, "address");
  if (!event || !start || !address) return null;
  const params = { event, time: formatTime(start), address };
  return notification.notification_type === "REMINDER_24H"
    ? t("notifications.types.REMINDER_24H.message", params)
    : t("notifications.types.REMINDER_2H.message", params);
}

function formatViolationMessage(notification: NotificationRead, t: TFunction): string | null {
  const reason = readMetaString(notification.metadata_payload, "reason");
  return reason ? t("notifications.types.USER_VIOLATION_RECORDED.message", { reason }) : null;
}

function formatPromotedMessage(notification: NotificationRead, t: TFunction): string | null {
  const event = readMetaString(notification.metadata_payload, "event_title");
  const until = readMetaString(notification.metadata_payload, "promoted_until");
  return event && until
    ? t("notifications.types.PROMOTION_ACTIVATED.message", {
        event,
        until: formatShortDateTime(until),
      })
    : null;
}

function formatRefundedMessage(notification: NotificationRead, t: TFunction): string | null {
  const event = readMetaString(notification.metadata_payload, "event_title");
  return event ? t("notifications.types.PROMOTION_REFUNDED.message", { event }) : null;
}

function formatBannedMessage(notification: NotificationRead, t: TFunction): string | null {
  const until = readMetaString(notification.metadata_payload, "banned_until");
  return until
    ? t("notifications.types.ACCOUNT_TEMPORARILY_BANNED.message", {
        until: formatShortDateTime(until),
      })
    : null;
}

type MessageFormatter = (notification: NotificationRead, t: TFunction) => string | null;

const MESSAGE_FORMATTERS: Partial<Record<NotificationType, MessageFormatter>> = {
  REMINDER_24H: formatReminderMessage,
  REMINDER_2H: formatReminderMessage,
  BOOKING_REQUESTED: formatRequestedMessage,
  BOOKING_APPROVED: formatApprovedMessage,
  NEW_EVENT_FROM_FOLLOWED: formatNewEventFromFollowed,
  USER_VIOLATION_RECORDED: formatViolationMessage,
  PROMOTION_ACTIVATED: formatPromotedMessage,
  PROMOTION_REFUNDED: formatRefundedMessage,
  PROMOTION_FAILED: (_, t) => t("notifications.types.PROMOTION_FAILED.message"),
  ACCOUNT_TEMPORARILY_BANNED: formatBannedMessage,
  ACCOUNT_UNBANNED: (_, t) => t("notifications.types.ACCOUNT_UNBANNED.message"),
};

function getLocalizedMessage(notification: NotificationRead, t: TFunction): string {
  const format = MESSAGE_FORMATTERS[notification.notification_type] ?? formatEventMessage;
  return format(notification, t) ?? notification.message;
}

export function getNotificationCopy(
  notification: NotificationRead,
  t: TFunction,
): { title: string; message: string } {
  const titleKey = TITLE_KEYS[notification.notification_type];
  return {
    title: titleKey ? t(titleKey) : notification.title,
    message: getLocalizedMessage(notification, t),
  };
}
