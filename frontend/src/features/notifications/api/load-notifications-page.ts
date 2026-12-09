import type { QueryClient } from "@tanstack/react-query";
import { loadQuery } from "@/shared/api/load-query";
import { notificationsPageQueryOptions } from "@/features/notifications/api/notification-queries";
import type { NotificationsSearch } from "@/features/notifications/schemas/notifications-search.schema";

export async function loadNotificationsPage(
  queryClient: QueryClient,
  search: NotificationsSearch,
): Promise<void> {
  await loadQuery(queryClient, notificationsPageQueryOptions(search));
}
