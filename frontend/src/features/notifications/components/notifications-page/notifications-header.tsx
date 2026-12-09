import { useTranslation } from "react-i18next";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";

interface NotificationsHeaderProps {
  unreadCount: number;
  onMarkAllRead: () => void;
}

export function NotificationsHeader({ unreadCount, onMarkAllRead }: NotificationsHeaderProps) {
  const { t } = useTranslation();

  return (
    <div className="flex items-center justify-between gap-4">
      <div className="flex min-w-0 items-center gap-3">
        <h1 className="text-2xl font-bold tracking-tight desktop:text-4xl">
          {t("notifications.title")}
        </h1>
        {unreadCount > 0 && (
          <Badge className="px-2.5 py-1 text-xs">
            {t("notifications.page.newCount", { count: unreadCount })}
          </Badge>
        )}
      </div>
      {unreadCount > 0 && (
        <Button variant="link" size="sm" className="shrink-0 px-0" onClick={onMarkAllRead}>
          {t("notifications.page.markAllRead")}
        </Button>
      )}
    </div>
  );
}
