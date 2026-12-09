import type { TranslationKey } from "@/shared/i18n/translation-key";
import type { NotificationTab } from "@/features/notifications/schemas/notifications-search.schema";

export const NOTIFICATION_TAB_LABEL_KEYS = {
  all: "notifications.page.tabs.all",
  requests: "notifications.page.tabs.requests",
  updates: "notifications.page.tabs.updates",
  system: "notifications.page.tabs.system",
} as const satisfies Record<NotificationTab, TranslationKey>;
