import {
  getGetNotificationCountsApiV1NotificationsCountsGetQueryOptions,
  getListNotificationsApiV1NotificationsGetQueryOptions,
} from "@/shared/api/generated/endpoints/notifications/notifications";
import type {
  ListNotificationsApiV1NotificationsGetParams,
  NotificationCategory,
} from "@/shared/api/generated/model";
import {
  NOTIFICATIONS_PAGE_SIZE,
  type NotificationsSearch,
  type NotificationTab,
} from "@/features/notifications/schemas/notifications-search.schema";

export const CATEGORY_BY_TAB = {
  all: undefined,
  requests: "Requests",
  updates: "EventUpdates",
  system: "System",
} as const satisfies Record<NotificationTab, NotificationCategory | undefined>;

export function notificationsPageQueryOptions({ tab, page }: NotificationsSearch) {
  const params: ListNotificationsApiV1NotificationsGetParams = {
    category: CATEGORY_BY_TAB[tab],
    page,
    limit: NOTIFICATIONS_PAGE_SIZE,
  };
  return getListNotificationsApiV1NotificationsGetQueryOptions(params);
}

export function notificationCountsQueryOptions() {
  return getGetNotificationCountsApiV1NotificationsCountsGetQueryOptions();
}
