import { Calendar, User } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ComplaintQueueItem } from "@/shared/api/generated/model";
import { formatShortDate } from "@/shared/lib/format/format-date";
import { ReportActions } from "@/features/moderation/components/reports-queue/report-actions";
import { ReportBadges } from "@/features/moderation/components/reports-queue/report-badges";
import { ReportOrganizerLinks } from "@/features/moderation/components/reports-queue/report-organizer-links";

interface MobileReportCardProps {
  report: ComplaintQueueItem;
  isResolving: boolean;
  onConfirm: (report: ComplaintQueueItem) => void;
  onReject: (report: ComplaintQueueItem) => void;
}

export function MobileReportCard({
  report,
  isResolving,
  onConfirm,
  onReject,
}: MobileReportCardProps) {
  const { t } = useTranslation();
  const reporterName = report.author_name ?? t("moderation.reports.unknownUser");

  return (
    <li className="space-y-3 rounded-xl bg-card p-4 shadow-sm ring-1 ring-foreground/10">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <ReportOrganizerLinks report={report} />
        <div className="flex flex-wrap items-center gap-1.5">
          <ReportBadges report={report} />
        </div>
      </div>
      <p className="text-sm text-foreground">{report.reason}</p>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <User aria-hidden className="size-3.5" />
            {t("moderation.reports.reportedBy", { name: reporterName })}
          </span>
          <span className="inline-flex items-center gap-1">
            <Calendar aria-hidden className="size-3.5" />
            {formatShortDate(report.created_at)}
          </span>
        </div>
        <ReportActions
          report={report}
          isResolving={isResolving}
          onConfirm={onConfirm}
          onReject={onReject}
        />
      </div>
    </li>
  );
}
