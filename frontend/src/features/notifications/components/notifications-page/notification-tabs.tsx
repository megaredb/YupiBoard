import { useTranslation } from "react-i18next";
import { ToggleGroup } from "@/shared/ui/toggle-group";
import { NOTIFICATION_TAB_LABEL_KEYS } from "@/features/notifications/lib/notification-tab-label-keys";
import {
  NOTIFICATION_TABS,
  type NotificationTab,
} from "@/features/notifications/schemas/notifications-search.schema";

interface NotificationTabsProps {
  value: NotificationTab;
  /** Notifications per tab, shown in the labels; `null` until the counters have loaded. */
  totalByTab: Record<NotificationTab, number> | null;
  onChange: (tab: NotificationTab) => void;
}

function isNotificationTab(value: string | undefined): value is NotificationTab {
  return NOTIFICATION_TABS.some((tab) => tab === value);
}

export function NotificationTabs({ value, totalByTab, onChange }: NotificationTabsProps) {
  const { t } = useTranslation();
  // Pressing the chosen tab again would clear the group; that is not a tab change.
  const handleChange = (next: string[]) => {
    if (isNotificationTab(next[0])) onChange(next[0]);
  };

  return (
    <ToggleGroup
      aria-label={t("notifications.page.tabs.label")}
      value={[value]}
      onValueChange={handleChange}
      className="w-full flex-nowrap gap-1 overflow-x-auto overflow-y-hidden rounded-xl bg-muted p-1"
    >
      {NOTIFICATION_TABS.map((tab) => (
        <ToggleGroup.Item
          key={tab}
          value={tab}
          className="h-8 min-w-fit flex-1 rounded-lg border-transparent bg-transparent px-2 text-xs text-muted-foreground hover:bg-transparent data-pressed:border-transparent data-pressed:bg-primary data-pressed:text-primary-foreground desktop:px-3 desktop:text-sm"
        >
          {t(NOTIFICATION_TAB_LABEL_KEYS[tab])}
          {totalByTab && ` (${totalByTab[tab]})`}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup>
  );
}
