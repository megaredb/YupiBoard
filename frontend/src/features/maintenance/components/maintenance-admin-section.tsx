import { Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { MaintenanceNoticeRead } from "@/shared/api/generated/model";
import { formatShortDateTime } from "@/shared/lib/format/format-date";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";
import { Skeleton } from "@/shared/ui/skeleton";
import { MaintenanceNoticeForm } from "@/features/maintenance/components/maintenance-notice-form";
import { useAdminMaintenanceNotices } from "@/features/maintenance/hooks/use-maintenance";

function NoticeRow({
  notice,
  isMutating,
  onToggle,
  onDelete,
}: {
  notice: MaintenanceNoticeRead;
  isMutating: boolean;
  onToggle: (id: string, nextActive: boolean) => void;
  onDelete: (id: string) => void;
}) {
  const { t } = useTranslation();
  const handleToggle = () => onToggle(notice.id, !notice.is_active);
  const handleDelete = () => onDelete(notice.id);

  return (
    <div className="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-border p-3">
      <div className="space-y-1 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium text-foreground">{notice.title}</span>
          <Badge variant={notice.is_active ? "default" : "muted"}>
            {notice.is_active
              ? t("moderation.maintenance.active")
              : t("moderation.maintenance.inactive")}
          </Badge>
        </div>
        <p className="text-muted-foreground">{notice.message}</p>
        <p className="text-xs text-muted-foreground">
          {t("moderation.maintenance.windowRange", {
            start: formatShortDateTime(notice.starts_at),
            end: formatShortDateTime(notice.ends_at),
          })}
        </p>
      </div>
      <div className="flex items-center gap-2">
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={isMutating}
          onClick={handleToggle}
        >
          {notice.is_active
            ? t("moderation.maintenance.deactivate")
            : t("moderation.maintenance.activate")}
        </Button>
        <Button
          type="button"
          variant="destructive"
          size="sm"
          aria-label={t("moderation.maintenance.delete")}
          disabled={isMutating}
          onClick={handleDelete}
        >
          <Trash2 className="size-4" aria-hidden />
        </Button>
      </div>
    </div>
  );
}

interface NoticeListProps {
  notices: readonly MaintenanceNoticeRead[];
  isLoading: boolean;
  isError: boolean;
  isMutating: boolean;
  onRetry: () => void;
  onToggle: (id: string, nextActive: boolean) => void;
  onDelete: (id: string) => void;
}

function NoticeList({ notices, isLoading, isError, onRetry, ...rowProps }: NoticeListProps) {
  const { t } = useTranslation();
  if (isLoading) return <Skeleton className="h-20 w-full rounded-lg" />;
  if (isError) {
    return (
      <div className="flex flex-wrap items-center gap-3 text-sm text-destructive">
        <span>{t("moderation.maintenance.loadFailed")}</span>
        <Button type="button" variant="outline" size="sm" onClick={onRetry}>
          {t("common.retry")}
        </Button>
      </div>
    );
  }
  if (notices.length === 0) {
    return <p className="text-sm text-muted-foreground">{t("moderation.maintenance.empty")}</p>;
  }
  return (
    <div className="space-y-2">
      {notices.map((notice) => (
        <NoticeRow key={notice.id} notice={notice} {...rowProps} />
      ))}
    </div>
  );
}

export function MaintenanceAdminSection() {
  const { t } = useTranslation();
  const maintenance = useAdminMaintenanceNotices();

  return (
    <div className="space-y-6 desktop:grid desktop:grid-cols-2 desktop:items-start desktop:gap-6 desktop:space-y-0">
      <Card size="lg">
        <Card.Header>
          <Card.Title size="lg">{t("moderation.maintenance.formTitle")}</Card.Title>
        </Card.Header>
        <Card.Content>
          <MaintenanceNoticeForm
            isCreating={maintenance.isCreating}
            onCreate={maintenance.createNotice}
          />
        </Card.Content>
      </Card>
      <Card size="lg">
        <Card.Header>
          <Card.Title size="lg">{t("moderation.maintenance.listTitle")}</Card.Title>
        </Card.Header>
        <Card.Content>
          <NoticeList
            notices={maintenance.notices}
            isLoading={maintenance.isLoading}
            isError={maintenance.isError}
            isMutating={maintenance.isMutating}
            onRetry={maintenance.retry}
            onToggle={maintenance.toggleNotice}
            onDelete={maintenance.deleteNotice}
          />
        </Card.Content>
      </Card>
    </div>
  );
}
