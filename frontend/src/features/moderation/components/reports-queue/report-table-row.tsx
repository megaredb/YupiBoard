import { useTranslation } from "react-i18next";
import type { ComplaintQueueItem } from "@/shared/api/generated/model";
import { formatShortDate } from "@/shared/lib/format/format-date";
import { ReportActions } from "@/features/moderation/components/reports-queue/report-actions";
import { ReportBadges } from "@/features/moderation/components/reports-queue/report-badges";
import { ReportOrganizerLinks } from "@/features/moderation/components/reports-queue/report-organizer-links";

interface ReportTableRowProps {
  report: ComplaintQueueItem;
  isResolving: boolean;
  onConfirm: (report: ComplaintQueueItem) => void;
  onReject: (report: ComplaintQueueItem) => void;
}

const CELL_CLASS = "px-3 py-3.5";

export function ReportTableRow({ report, isResolving, onConfirm, onReject }: ReportTableRowProps) {
  const { t } = useTranslation();

  return (
    <tr className="border-t border-border/70 align-middle">
      <td className={`${CELL_CLASS} text-sm font-medium text-foreground`}>
        {report.author_name ?? t("moderation.reports.unknownUser")}
      </td>
      <td className={CELL_CLASS}>
        <ReportOrganizerLinks report={report} />
      </td>
      <td className={CELL_CLASS}>
        <ReportBadges report={report} showStatus={false} />
      </td>
      <td className={`${CELL_CLASS} text-sm text-foreground`}>{report.reason}</td>
      <td className={`${CELL_CLASS} text-xs whitespace-nowrap text-muted-foreground`}>
        {formatShortDate(report.created_at)}
      </td>
      <td className={CELL_CLASS}>
        <ReportBadges report={report} showStrikes={false} />
      </td>
      <td className={CELL_CLASS}>
        <ReportActions
          report={report}
          isResolving={isResolving}
          onConfirm={onConfirm}
          onReject={onReject}
        />
      </td>
    </tr>
  );
}
