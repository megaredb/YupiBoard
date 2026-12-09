import { createFileRoute, stripSearchParams } from "@tanstack/react-router";
import {
  loadNotificationsPage,
  NOTIFICATIONS_SEARCH_DEFAULTS,
  NotificationsPage,
  notificationsSearchSchema,
} from "@/features/notifications";

export const Route = createFileRoute("/_authenticated/notifications")({
  validateSearch: notificationsSearchSchema,
  search: { middlewares: [stripSearchParams(NOTIFICATIONS_SEARCH_DEFAULTS)] },
  loaderDeps: ({ search }) => search,
  loader: ({ context, deps }) => loadNotificationsPage(context.queryClient, deps),
  staticData: { titleKey: "notifications.title" },
  component: NotificationsPage,
});
