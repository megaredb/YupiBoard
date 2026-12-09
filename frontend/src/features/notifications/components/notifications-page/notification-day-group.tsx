import { useTranslation } from "react-i18next";
import type { NotificationRead } from "@/shared/api/generated/model";
import { formatShortDate } from "@/shared/lib/format/format-date";
import { NotificationPageRow } from "@/features/notifications/components/notifications-page/notification-page-row";
import type { NotificationDayGroup as DayGroup } from "@/features/notifications/lib/group-notifications-by-day";

interface NotificationDayGroupProps {
  group: DayGroup;
  onSelect: (notification: NotificationRead) => void;
}

export function NotificationDayGroup({ group, onSelect }: NotificationDayGroupProps) {
  const { t } = useTranslation();
  const label =
    group.label.kind === "today" ? t("notifications.page.today") : formatShortDate(group.label.iso);

  return (
    <li>
      <h2 className="bg-background px-5 py-3 text-[13px] font-semibold text-muted-foreground">
        {label}
      </h2>
      <ul>
        {group.items.map((item) => (
          <NotificationPageRow key={item.id} notification={item} onSelect={onSelect} />
        ))}
      </ul>
    </li>
  );
}
