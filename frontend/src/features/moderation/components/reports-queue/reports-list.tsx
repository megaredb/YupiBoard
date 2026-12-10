import { Flag } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ComplaintQueueItem } from "@/shared/api/generated/model";
import { cn } from "@/shared/lib/cn";
import type { ListState } from "@/shared/lib/list-state";
import { Button } from "@/shared/ui/button";
import { Skeleton } from "@/shared/ui/skeleton";
import { StatusMessage } from "@/shared/ui/status-message";
import { MobileReportCard } from "@/features/moderation/components/reports-queue/mobile-report-card";
import { ReportTableRow } from "@/features/moderation/components/reports-queue/report-table-row";

interface ReportsListProps {
  state: ListState<ComplaintQueueItem>;
  isRefreshing: boolean;
  isResolving: boolean;
  onConfirm: (report: ComplaintQueueItem) => void;
  onReject: (report: ComplaintQueueItem) => void;
}

const SKELETON_COUNT = 4;

function ReportsTableHead() {
  const { t } = useTranslation();

  return (
    <thead className="bg-muted/40 text-xs font-semibold text-muted-foreground">
      <tr>
        <th className="px-3 py-3">{t("moderation.reports.columns.reporter")}</th>
        <th className="px-3 py-3">{t("moderation.reports.columns.organizer")}</th>
        <th className="px-3 py-3">{t("moderation.reports.columns.strikes")}</th>
        <th className="px-3 py-3">{t("moderation.reports.columns.reason")}</th>
        <th className="px-3 py-3">{t("moderation.reports.columns.date")}</th>
        <th className="px-3 py-3">{t("moderation.reports.columns.status")}</th>
        <th className="px-3 py-3">{t("moderation.reports.columns.actions")}</th>
      </tr>
    </thead>
  );
}

export function ReportsList({
  state,
  isRefreshing,
  isResolving,
  onConfirm,
  onReject,
}: ReportsListProps) {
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
            <Skeleton className="h-16 w-full rounded-xl" />
          </li>
        ))}
      </ul>
    );
  }

  if (state.items.length === 0) {
    return (
      <StatusMessage
        icon={<Flag aria-hidden className="size-12 stroke-[1.5]" />}
        title={t("moderation.reports.emptyTitle")}
        description={t("moderation.reports.emptyDescription")}
      />
    );
  }

  const rowProps = { isResolving, onConfirm, onReject };
  return (
    <div className={cn("transition-opacity", isRefreshing && "opacity-60")}>
      <div className="hidden overflow-hidden rounded-2xl border border-border bg-card shadow-xs desktop:block">
        <table className="w-full table-auto border-collapse text-left">
          <ReportsTableHead />
          <tbody>
            {state.items.map((report) => (
              <ReportTableRow key={report.id} report={report} {...rowProps} />
            ))}
          </tbody>
        </table>
      </div>
      <ul className="space-y-3 desktop:hidden">
        {state.items.map((report) => (
          <MobileReportCard key={report.id} report={report} {...rowProps} />
        ))}
      </ul>
    </div>
  );
}
