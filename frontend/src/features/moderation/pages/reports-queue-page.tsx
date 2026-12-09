import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { ComplaintQueueItem } from "@/shared/api/generated/model";
import { SearchField } from "@/shared/components/search-field";
import { PageContainer } from "@/shared/layout/page-container";
import { PageHeader } from "@/shared/layout/page-header";
import { ConfirmViolationDialog } from "@/features/moderation/components/reports-queue/confirm-violation-dialog";
import { ReportsList } from "@/features/moderation/components/reports-queue/reports-list";
import { ReportsPagination } from "@/features/moderation/components/reports-queue/reports-pagination";
import { ReportsTabs } from "@/features/moderation/components/reports-queue/reports-tabs";
import { useReportsQueue } from "@/features/moderation/hooks/use-reports-queue";
import { useReportsSearch } from "@/features/moderation/hooks/use-reports-search";
import { useResolveComplaint } from "@/features/moderation/hooks/use-resolve-complaint";
import { MODERATION_QUERY_MAX_LENGTH } from "@/features/moderation/schemas/moderation-search.schema";
import type { ReportTab } from "@/features/moderation/schemas/reports-search.schema";

export function ReportsQueuePage() {
  const { t } = useTranslation();
  const { search, applySearch, goToPage } = useReportsSearch();
  const queue = useReportsQueue(search);
  const { resolve, isPending } = useResolveComplaint();
  const [confirming, setConfirming] = useState<ComplaintQueueItem | null>(null);

  const handleTabChange = (tab: ReportTab) => applySearch({ tab });
  const handleSearch = (q: string) => applySearch({ q: q || undefined });
  const handleReject = (report: ComplaintQueueItem) => resolve(report.id, "Rejected");
  const handleCloseConfirm = () => setConfirming(null);
  const handleConfirmViolation = () => {
    if (confirming) resolve(confirming.id, "Violation_Confirmed");
    setConfirming(null);
  };

  return (
    <PageContainer size="wide">
      <PageHeader
        title={t("moderation.reports.pageTitle")}
        description={t("moderation.reports.subtitle")}
      />
      <div className="mt-6 space-y-6">
        <div className="flex flex-col gap-3 desktop:flex-row desktop:items-center desktop:justify-between">
          <ReportsTabs
            value={search.tab}
            pendingCount={queue.pendingCount}
            onChange={handleTabChange}
          />
          <SearchField
            key={search.q ?? ""}
            label={t("moderation.reports.search.label")}
            placeholder={t("moderation.reports.search.placeholder")}
            submitLabel={t("moderation.reports.search.submit")}
            maxLength={MODERATION_QUERY_MAX_LENGTH}
            defaultValue={search.q ?? ""}
            onSearch={handleSearch}
            className="desktop:max-w-sm"
          />
        </div>
        <ReportsList
          state={queue.list}
          isRefreshing={queue.isRefreshing}
          isResolving={isPending}
          onConfirm={setConfirming}
          onReject={handleReject}
        />
        <ReportsPagination
          page={search.page}
          total={queue.total}
          totalPages={queue.totalPages}
          onPageChange={goToPage}
        />
      </div>
      {confirming && (
        <ConfirmViolationDialog
          organizerName={confirming.target_user_name ?? t("moderation.reports.unknownUser")}
          currentStrikes={confirming.target_strikes}
          isPending={isPending}
          onConfirm={handleConfirmViolation}
          onClose={handleCloseConfirm}
        />
      )}
    </PageContainer>
  );
}
