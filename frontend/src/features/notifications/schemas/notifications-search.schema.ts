import { z } from "zod";
import { pageSearchSchema } from "@/features/events";

export const NOTIFICATION_TABS = ["all", "requests", "updates", "system"] as const;

export type NotificationTab = (typeof NOTIFICATION_TABS)[number];

export const NOTIFICATIONS_PAGE_SIZE = 10;

const DEFAULT_TAB: NotificationTab = "all";

export const notificationsSearchSchema = pageSearchSchema.extend({
  tab: z.enum(NOTIFICATION_TABS).default(DEFAULT_TAB).catch(DEFAULT_TAB),
});

export type NotificationsSearch = z.infer<typeof notificationsSearchSchema>;

export const NOTIFICATIONS_SEARCH_DEFAULTS = {
  page: 1,
  tab: DEFAULT_TAB,
} as const;
