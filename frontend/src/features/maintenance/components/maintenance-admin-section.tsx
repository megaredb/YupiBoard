import { Trash2 } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { MaintenanceNoticeRead } from "@/shared/api/generated/model";
import { formatShortDateTime } from "@/shared/lib/format/format-date";
import { Badge } from "@/shared/ui/badge";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";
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
          onClick={() => onToggle(notice.id, !notice.is_active)}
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
          onClick={() => onDelete(notice.id)}
        >
          <Trash2 className="size-4" aria-hidden />
        </Button>
      </div>
    </div>
  );
}

export function MaintenanceAdminSection() {
  const { t } = useTranslation();
  const { notices, createNotice, isCreating, toggleNotice, deleteNotice, isMutating } =
    useAdminMaintenanceNotices();

  return (
    <Card size="lg">
      <Card.Header>
        <Card.Title size="lg">{t("moderation.maintenance.title")}</Card.Title>
        <Card.Description>{t("moderation.maintenance.description")}</Card.Description>
      </Card.Header>
      <Card.Content className="space-y-6">
        <MaintenanceNoticeForm isCreating={isCreating} onCreate={createNotice} />
        <div className="space-y-2">
          {notices.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("moderation.maintenance.empty")}</p>
          ) : (
            notices.map((notice) => (
              <NoticeRow
                key={notice.id}
                notice={notice}
                isMutating={isMutating}
                onToggle={toggleNotice}
                onDelete={deleteNotice}
              />
            ))
          )}
        </div>
      </Card.Content>
    </Card>
  );
}
