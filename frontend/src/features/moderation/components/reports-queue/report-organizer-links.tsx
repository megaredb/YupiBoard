import { Link } from "@tanstack/react-router";
import { ArrowUpRight } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ComplaintQueueItem } from "@/shared/api/generated/model";

interface ReportOrganizerLinksProps {
  report: ComplaintQueueItem;
}

export function ReportOrganizerLinks({ report }: ReportOrganizerLinksProps) {
  const { t } = useTranslation();

  return (
    <div className="flex flex-col gap-0.5">
      <Link
        to="/users/$userId"
        params={{ userId: report.target_user_id }}
        className="text-sm font-medium text-primary hover:underline"
      >
        {report.target_user_name ?? t("moderation.reports.unknownUser")}
      </Link>
      {report.target_entity === "Event" && (
        <Link
          to="/events/$eventId"
          params={{ eventId: report.target_id }}
          className="inline-flex items-center gap-1 text-xs text-primary/80 hover:text-primary"
        >
          <span>{t("moderation.reports.viewEventPage")}</span>
          <ArrowUpRight aria-hidden className="size-3 shrink-0" />
        </Link>
      )}
    </div>
  );
}
