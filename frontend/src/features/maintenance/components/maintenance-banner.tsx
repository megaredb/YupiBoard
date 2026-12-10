import { Wrench } from "lucide-react";
import { useTranslation } from "react-i18next";
import { formatShortDateTime } from "@/shared/lib/format/format-date";
import { useActiveMaintenanceNotices } from "@/features/maintenance/hooks/use-maintenance";

/** Public banner for scheduled maintenance windows (SRS 3.5.3.3). */
export function MaintenanceBanner() {
  const { t } = useTranslation();
  const notices = useActiveMaintenanceNotices();

  if (notices.length === 0) return null;

  return (
    <div className="border-b border-warning/30 bg-warning/10 px-4 py-2.5 text-sm text-foreground">
      <div className="mx-auto max-w-7xl space-y-1">
        {notices.map((notice) => (
          <div key={notice.id} className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
            <Wrench className="size-4 shrink-0 text-warning" aria-hidden />
            <span className="font-medium">{notice.title}</span>
            <span className="text-muted-foreground">{notice.message}</span>
            <span className="text-xs text-muted-foreground">
              {t("shell.maintenanceWindow", {
                start: formatShortDateTime(notice.starts_at),
                end: formatShortDateTime(notice.ends_at),
              })}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
