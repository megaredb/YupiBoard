import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { ComplaintRead, ComplaintStatus } from "@/shared/api/generated/model";
import { PageContainer } from "@/shared/layout/page-container";
import { PageHeader } from "@/shared/layout/page-header";
import { Button } from "@/shared/ui/button";
import { ConfirmViolationDialog } from "@/features/moderation/components/confirm-violation-dialog";
import { ReportsFilterBar, ReportsTable } from "@/features/moderation/components/reports-table";
import { useReportsQueue } from "@/features/moderation/hooks/use-reports-queue";
import { useResolveComplaint } from "@/features/moderation/hooks/use-resolve-complaint";
import { getDisplayName } from "@/features/users";

function ReportsPagination({
  page,
  totalPages,
  onPageChange,
}: {
  page: number;
  totalPages: number;
  onPageChange: (next: number) => void;
}) {
  const { t } = useTranslation();
  if (totalPages <= 1) return null;

  return (
    <div className="flex items-center justify-end gap-2">
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={page <= 1}
        onClick={() => onPageChange(Math.max(1, page - 1))}
      >
        {t("moderation.reports.previous")}
      </Button>
      <span className="px-2 text-xs text-muted-foreground">{`${page} / ${totalPages}`}</span>
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={page >= totalPages}
        onClick={() => onPageChange(Math.min(totalPages, page + 1))}
      >
        {t("moderation.reports.next")}
      </Button>
    </div>
  );
}

export function ReportsQueuePage() {
  const { t } = useTranslation();
  const [activeTab, setActiveTab] = useState<ComplaintStatus>("Pending");
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [pendingConfirm, setPendingConfirm] = useState<ComplaintRead | null>(null);
  const queue = useReportsQueue(activeTab, page, search);
  const { resolve, isPending } = useResolveComplaint();

  const organizerUser = pendingConfirm ? queue.usersById.get(pendingConfirm.target_user_id) : null;
  const confirmOrganizerName = organizerUser
    ? getDisplayName(organizerUser)
    : t("moderation.reports.unknownUser");

  return (
    <PageContainer size="wide">
      <PageHeader
        title={t("moderation.reports.heading", { count: queue.pendingTotal })}
        description={t("moderation.reports.subtitle")}
      />

      <div className="mt-6 space-y-6">
        <ReportsFilterBar
          activeTab={activeTab}
          pendingTotal={queue.pendingTotal}
          search={search}
          onSelectTab={(tab) => {
            setActiveTab(tab);
            setPage(1);
          }}
          onSearchChange={setSearch}
        />

        <ReportsTable
          items={queue.items}
          isLoading={queue.isLoading}
          usersById={queue.usersById}
          strikesByUser={queue.strikesByUser}
          isResolving={isPending}
          onSelectForConfirm={setPendingConfirm}
          onReject={(id) => resolve(id, "Rejected")}
        />

        <ReportsPagination page={page} totalPages={queue.totalPages} onPageChange={setPage} />
      </div>

      {pendingConfirm && (
        <ConfirmViolationDialog
          organizerName={confirmOrganizerName}
          currentStrikes={queue.strikesByUser.get(pendingConfirm.target_user_id) ?? 0}
          isPending={isPending}
          onClose={() => setPendingConfirm(null)}
          onConfirm={() => {
            resolve(pendingConfirm.id, "Violation_Confirmed");
            setPendingConfirm(null);
          }}
        />
      )}
    </PageContainer>
  );
}
