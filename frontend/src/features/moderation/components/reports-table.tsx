import { Flag, Search } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { ComplaintRead, ComplaintStatus, UserRead } from "@/shared/api/generated/model";
import { ToggleGroup } from "@/shared/ui/toggle-group";
import {
  ReportsMobileCard,
  ReportsTableRow,
} from "@/features/moderation/components/reports-table-row";
import { getDisplayName } from "@/features/users";

const REPORT_TABS: readonly ComplaintStatus[] = ["Pending", "Violation_Confirmed", "Rejected"];

function isReportTab(value: string | undefined): value is ComplaintStatus {
  return REPORT_TABS.some((tab) => tab === value);
}

export function ReportsFilterBar({
  activeTab,
  pendingTotal,
  search,
  onSelectTab,
  onSearchChange,
}: {
  activeTab: ComplaintStatus;
  pendingTotal: number;
  search: string;
  onSelectTab: (tab: ComplaintStatus) => void;
  onSearchChange: (value: string) => void;
}) {
  const { t } = useTranslation();
  const tabLabel = (tab: ComplaintStatus) => {
    if (tab === "Pending") return t("moderation.reports.tabs.pending", { count: pendingTotal });
    if (tab === "Violation_Confirmed") return t("moderation.reports.tabs.violationConfirmed");
    return t("moderation.reports.tabs.rejected");
  };

  return (
    <div className="flex flex-col gap-3 desktop:flex-row desktop:items-center desktop:justify-between">
      <ToggleGroup
        aria-label={t("moderation.tabs.label")}
        value={[activeTab]}
        onValueChange={(next) => {
          if (isReportTab(next[0])) onSelectTab(next[0]);
        }}
        className="w-fit gap-1 rounded-xl bg-muted p-1"
      >
        {REPORT_TABS.map((tab) => (
          <ToggleGroup.Item
            key={tab}
            value={tab}
            className="h-8 rounded-lg border-transparent bg-transparent px-3 text-sm hover:bg-transparent data-pressed:border-transparent data-pressed:shadow-sm"
          >
            {tabLabel(tab)}
          </ToggleGroup.Item>
        ))}
      </ToggleGroup>

      <div className="relative w-full desktop:max-w-sm">
        <Search
          aria-hidden
          className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
        />
        <input
          type="search"
          value={search}
          onChange={(event) => onSearchChange(event.target.value)}
          placeholder={t("moderation.reports.searchPlaceholder")}
          aria-label={t("moderation.reports.searchPlaceholder")}
          className="h-10 w-full rounded-xl border border-border bg-card pr-3 pl-9 text-sm text-foreground placeholder:text-muted-foreground focus:border-primary focus:outline-none"
        />
      </div>
    </div>
  );
}

function ReportsEmptyState() {
  const { t } = useTranslation();

  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-border bg-card px-6 py-14 text-center">
      <Flag aria-hidden className="size-8 text-muted-foreground" />
      <p className="mt-3 text-base font-semibold text-muted-foreground">
        {t("moderation.reports.emptyTitle")}
      </p>
      <p className="mt-1 text-sm text-muted-foreground">
        {t("moderation.reports.emptyDescription")}
      </p>
    </div>
  );
}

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

export function ReportsTable({
  items,
  isLoading,
  usersById,
  strikesByUser,
  isResolving,
  onSelectForConfirm,
  onReject,
}: {
  items: readonly ComplaintRead[];
  isLoading: boolean;
  usersById: Map<string, UserRead>;
  strikesByUser: Map<string, number>;
  isResolving: boolean;
  onSelectForConfirm: (complaint: ComplaintRead) => void;
  onReject: (complaintId: string) => void;
}) {
  const { t } = useTranslation();

  if (isLoading) {
    return <div className="h-48 animate-pulse rounded-2xl border border-border bg-muted/40" />;
  }
  if (items.length === 0) return <ReportsEmptyState />;

  const resolveName = (id: string) => {
    const user = usersById.get(id);
    return user ? getDisplayName(user) : t("moderation.reports.unknownUser");
  };

  const toRowProps = (complaint: ComplaintRead) => ({
    complaint,
    reporterName: resolveName(complaint.author_id),
    organizerName: resolveName(complaint.target_user_id),
    strikesCount: strikesByUser.get(complaint.target_user_id) ?? 0,
    isResolving,
    onConfirmClick: () => onSelectForConfirm(complaint),
    onRejectClick: () => onReject(complaint.id),
  });

  return (
    <>
      <div className="hidden overflow-hidden rounded-2xl border border-border bg-card shadow-xs desktop:block">
        <table className="w-full table-auto border-collapse text-left">
          <ReportsTableHead />
          <tbody>
            {items.map((complaint) => (
              <ReportsTableRow key={complaint.id} {...toRowProps(complaint)} />
            ))}
          </tbody>
        </table>
      </div>
      <ul className="space-y-3 desktop:hidden">
        {items.map((complaint) => (
          <ReportsMobileCard key={complaint.id} {...toRowProps(complaint)} />
        ))}
      </ul>
    </>
  );
}
