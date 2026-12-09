import { Bell } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { NotificationRead } from "@/shared/api/generated/model";
import { cn } from "@/shared/lib/cn";
import type { ListState } from "@/shared/lib/list-state";
import { Button } from "@/shared/ui/button";
import { Skeleton } from "@/shared/ui/skeleton";
import { StatusMessage } from "@/shared/ui/status-message";
import { NotificationDayGroup } from "@/features/notifications/components/notifications-page/notification-day-group";
import { groupNotificationsByDay } from "@/features/notifications/lib/group-notifications-by-day";

interface NotificationPageListProps {
  state: ListState<NotificationRead>;
  /** Whether a tab narrowed the list down, which changes what "empty" means. */
  isFiltered: boolean;
  isRefreshing: boolean;
  onSelect: (notification: NotificationRead) => void;
}

const SKELETON_COUNT = 5;

function ListEmptyState({ isFiltered }: { isFiltered: boolean }) {
  const { t } = useTranslation();

  return (
    <StatusMessage
      icon={<Bell aria-hidden className="size-12 stroke-[1.5]" />}
      title={t(isFiltered ? "notifications.page.emptyFilteredTitle" : "notifications.emptyTitle")}
      description={t(
        isFiltered
          ? "notifications.page.emptyFilteredDescription"
          : "notifications.emptyDescription",
      )}
    />
  );
}

export function NotificationPageList({
  state,
  isFiltered,
  isRefreshing,
  onSelect,
}: NotificationPageListProps) {
  const { t } = useTranslation();

  if (state.status === "error") {
    return (
      <StatusMessage
        title={t("common.loadFailed")}
        action={
          <Button variant="outline" onClick={state.retry}>
            {t("common.retry")}
          </Button>
        }
      />
    );
  }

  if (state.status === "pending") {
    return (
      <ul aria-busy className="space-y-3">
        {Array.from({ length: SKELETON_COUNT }, (_, index) => (
          <li key={index}>
            <Skeleton className="h-20 w-full rounded-xl" />
          </li>
        ))}
      </ul>
    );
  }

  if (state.items.length === 0) return <ListEmptyState isFiltered={isFiltered} />;

  return (
    <ul
      className={cn(
        "overflow-hidden rounded-2xl border border-border bg-card transition-opacity",
        isRefreshing && "opacity-60",
      )}
    >
      {groupNotificationsByDay(state.items).map((group) => (
        <NotificationDayGroup key={group.key} group={group} onSelect={onSelect} />
      ))}
    </ul>
  );
}
