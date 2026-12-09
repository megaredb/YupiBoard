import { Check, ChevronRight, CircleCheck } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { NotificationRead } from "@/shared/api/generated/model";
import { cn } from "@/shared/lib/cn";
import { formatShortDateTime } from "@/shared/lib/format/format-date";
import { getNotificationCopy } from "@/features/notifications/lib/get-notification-copy";

interface NotificationPageRowProps {
  notification: NotificationRead;
  onSelect: (notification: NotificationRead) => void;
}

export function NotificationPageRow({ notification, onSelect }: NotificationPageRowProps) {
  const { t } = useTranslation();
  const { title, message } = getNotificationCopy(notification, t);
  const isUnread = !notification.is_read;
  const handleSelect = () => onSelect(notification);

  return (
    <li className="border-b border-border/60 last:border-b-0">
      <button
        type="button"
        onClick={handleSelect}
        className={cn(
          "flex w-full items-center gap-4 px-5 py-4 text-left transition-colors outline-none hover:bg-muted/60 focus-visible:bg-muted/60",
          isUnread && "bg-primary/3",
        )}
      >
        <span
          aria-hidden
          className={cn(
            "flex size-9 shrink-0 items-center justify-center rounded-full",
            isUnread ? "bg-muted text-primary" : "bg-foreground/5 text-muted-foreground",
          )}
        >
          {isUnread ? <CircleCheck className="size-5" /> : <Check className="size-5" />}
        </span>
        <span className="flex min-w-0 flex-1 flex-col gap-1.5">
          <span
            className={cn(
              "truncate",
              isUnread
                ? "text-[15px] font-semibold text-foreground"
                : "text-sm font-medium text-muted-foreground",
            )}
          >
            {title}
          </span>
          <span
            className={cn(
              "line-clamp-2 text-sm",
              isUnread ? "text-foreground/80" : "text-muted-foreground",
            )}
          >
            {message}
          </span>
          <span className="text-xs text-muted-foreground">
            {formatShortDateTime(notification.created_at)}
          </span>
        </span>
        <ChevronRight aria-hidden className="size-5 shrink-0 text-primary" />
      </button>
    </li>
  );
}
