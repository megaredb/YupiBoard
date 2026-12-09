import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { NotificationCategory, NotificationRead } from "@/shared/api/generated/model";
import { toListState, type ListState } from "@/shared/lib/list-state";
import {
  CATEGORY_BY_TAB,
  notificationCountsQueryOptions,
  notificationsPageQueryOptions,
} from "@/features/notifications/api/notification-queries";
import type {
  NotificationsSearch,
  NotificationTab,
} from "@/features/notifications/schemas/notifications-search.schema";

interface NotificationsPage {
  list: ListState<NotificationRead>;
  total: number | null;
  totalPages: number;
  unreadCount: number;
  /** Notifications per tab, shown in the tab labels; `null` until the counters have loaded. */
  totalByTab: Record<NotificationTab, number> | null;
  isRefreshing: boolean;
}

function readTotal(
  byCategory: Partial<Record<NotificationCategory, { total: number }>>,
  tab: Exclude<NotificationTab, "all">,
): number {
  const category = CATEGORY_BY_TAB[tab];
  return category ? (byCategory[category]?.total ?? 0) : 0;
}

export function useNotificationsPage(search: NotificationsSearch): NotificationsPage {
  const query = useQuery({
    ...notificationsPageQueryOptions(search),
    placeholderData: keepPreviousData,
  });
  const counts = useQuery(notificationCountsQueryOptions());
  const data = counts.data;

  return {
    list: toListState(query, query.data?.items),
    total: query.data?.total ?? null,
    totalPages: query.data?.total_pages ?? 1,
    unreadCount: data?.unread ?? 0,
    totalByTab: data
      ? {
          all: data.total,
          requests: readTotal(data.by_category, "requests"),
          updates: readTotal(data.by_category, "updates"),
          system: readTotal(data.by_category, "system"),
        }
      : null,
    isRefreshing: query.isPlaceholderData,
  };
}
