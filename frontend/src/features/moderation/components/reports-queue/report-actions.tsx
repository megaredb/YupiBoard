import { useTranslation } from "react-i18next";
import type { ComplaintQueueItem } from "@/shared/api/generated/model";
import { formatShortDate } from "@/shared/lib/format/format-date";
import { Button } from "@/shared/ui/button";

interface ReportActionsProps {
  report: ComplaintQueueItem;
  isResolving: boolean;
  onConfirm: (report: ComplaintQueueItem) => void;
  onReject: (report: ComplaintQueueItem) => void;
}

export function ReportActions({ report, isResolving, onConfirm, onReject }: ReportActionsProps) {
  const { t } = useTranslation();
  const handleConfirm = () => onConfirm(report);
  const handleReject = () => onReject(report);

  if (report.status !== "Pending") {
    return (
      <span className="text-xs text-muted-foreground">
        {report.resolved_at
          ? t("moderation.reports.reviewedOn", { date: formatShortDate(report.resolved_at) })
          : t("moderation.reports.reviewed")}
      </span>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <Button size="sm" variant="destructive" disabled={isResolving} onClick={handleConfirm}>
        {t("moderation.reports.confirmViolation")}
      </Button>
      <Button size="sm" variant="outline" disabled={isResolving} onClick={handleReject}>
        {t("moderation.reports.reject")}
      </Button>
    </div>
  );
}
