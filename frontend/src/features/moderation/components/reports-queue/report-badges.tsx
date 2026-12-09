import { useTranslation } from "react-i18next";
import type { ComplaintQueueItem } from "@/shared/api/generated/model";
import { Badge } from "@/shared/ui/badge";
import {
  REPORT_STATUS_BADGE_VARIANTS,
  REPORT_STATUS_LABEL_KEYS,
} from "@/features/moderation/lib/report-label-keys";

/** From this many strikes the next confirmed violation bans the organizer. */
const STRIKES_WARNING_FROM = 2;

interface ReportBadgesProps {
  report: Pick<ComplaintQueueItem, "status" | "target_strikes">;
  showStrikes?: boolean;
  showStatus?: boolean;
}

export function ReportBadges({ report, showStrikes = true, showStatus = true }: ReportBadgesProps) {
  const { t } = useTranslation();
  const strikesVariant = report.target_strikes >= STRIKES_WARNING_FROM ? "warning" : "muted";

  return (
    <>
      {showStrikes && (
        <Badge variant={strikesVariant}>
          {t("moderation.reports.strikesBadge", { count: report.target_strikes })}
        </Badge>
      )}
      {showStatus && (
        <Badge variant={REPORT_STATUS_BADGE_VARIANTS[report.status]}>
          {t(REPORT_STATUS_LABEL_KEYS[report.status])}
        </Badge>
      )}
    </>
  );
}
