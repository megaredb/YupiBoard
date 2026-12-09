import { useState } from "react";
import type { NotificationRead } from "@/shared/api/generated/model";
import { PageContainer } from "@/shared/layout/page-container";
import { NotificationDetailDialog } from "@/features/notifications/components/notification-detail-dialog";
import { NotificationPageList } from "@/features/notifications/components/notifications-page/notification-page-list";
import { NotificationPagination } from "@/features/notifications/components/notifications-page/notification-pagination";
import { NotificationTabs } from "@/features/notifications/components/notifications-page/notification-tabs";
import { NotificationsHeader } from "@/features/notifications/components/notifications-page/notifications-header";
import { useNotificationActions } from "@/features/notifications/hooks/use-notifications";
import { useNotificationsPage } from "@/features/notifications/hooks/use-notifications-page";
import { useNotificationsSearch } from "@/features/notifications/hooks/use-notifications-search";
import type { NotificationTab } from "@/features/notifications/schemas/notifications-search.schema";

export function NotificationsPage() {
  const { search, applySearch, goToPage } = useNotificationsSearch();
  const page = useNotificationsPage(search);
  const { markAsRead, markAllAsRead } = useNotificationActions();
  const [selected, setSelected] = useState<NotificationRead | null>(null);

  const handleTabChange = (tab: NotificationTab) => applySearch({ tab });
  const handleSelect = (item: NotificationRead) => {
    if (!item.is_read) markAsRead(item.id);
    setSelected({ ...item, is_read: true });
  };
  const handleCloseDetails = () => setSelected(null);

  return (
    <PageContainer className="max-w-4xl">
      <div className="space-y-6 desktop:py-8">
        <NotificationsHeader unreadCount={page.unreadCount} onMarkAllRead={markAllAsRead} />
        <NotificationTabs
          value={search.tab}
          totalByTab={page.totalByTab}
          onChange={handleTabChange}
        />
        <NotificationPageList
          state={page.list}
          isFiltered={search.tab !== "all"}
          isRefreshing={page.isRefreshing}
          onSelect={handleSelect}
        />
        <NotificationPagination
          page={search.page}
          total={page.total}
          totalPages={page.totalPages}
          onPageChange={goToPage}
        />
      </div>
      <NotificationDetailDialog notification={selected} onClose={handleCloseDetails} />
    </PageContainer>
  );
}
