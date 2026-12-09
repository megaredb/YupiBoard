import type { QueryClient } from "@tanstack/react-query";
import {
  getGetNotificationCountsApiV1NotificationsCountsGetQueryKey,
  getGetUnreadCountApiV1NotificationsUnreadCountGetQueryKey,
  getListNotificationsApiV1NotificationsGetQueryKey,
} from "@/shared/api/generated/endpoints/notifications/notifications";

export async function invalidateNotificationQueries(queryClient: QueryClient): Promise<void> {
  const queryKeys = [
    getListNotificationsApiV1NotificationsGetQueryKey(),
    getGetUnreadCountApiV1NotificationsUnreadCountGetQueryKey(),
    getGetNotificationCountsApiV1NotificationsCountsGetQueryKey(),
  ];
  await Promise.all(queryKeys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
}
