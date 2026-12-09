import { useTranslation } from "react-i18next";
import { ToggleGroup } from "@/shared/ui/toggle-group";
import { REPORT_TAB_LABEL_KEYS } from "@/features/moderation/lib/report-label-keys";
import { REPORT_TABS, type ReportTab } from "@/features/moderation/schemas/reports-search.schema";

interface ReportsTabsProps {
  value: ReportTab;
  /** Shown next to "Pending" so the queue length is visible from the other tabs too. */
  pendingCount: number | null;
  onChange: (tab: ReportTab) => void;
}

function isReportTab(value: string | undefined): value is ReportTab {
  return REPORT_TABS.some((tab) => tab === value);
}

export function ReportsTabs({ value, pendingCount, onChange }: ReportsTabsProps) {
  const { t } = useTranslation();
  // Pressing the chosen tab again would clear the group; that is not a tab change.
  const handleChange = (next: string[]) => {
    if (isReportTab(next[0])) onChange(next[0]);
  };

  return (
    <ToggleGroup
      aria-label={t("moderation.reports.tabs.label")}
      value={[value]}
      onValueChange={handleChange}
      className="w-fit gap-1 rounded-xl bg-muted p-1"
    >
      {REPORT_TABS.map((tab) => (
        <ToggleGroup.Item
          key={tab}
          value={tab}
          className="h-8 rounded-lg border-transparent bg-transparent px-3 text-sm hover:bg-transparent data-pressed:border-transparent data-pressed:shadow-sm"
        >
          {tab === "pending" && pendingCount !== null
            ? t("moderation.reports.tabs.pendingCount", { count: pendingCount })
            : t(REPORT_TAB_LABEL_KEYS[tab])}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup>
  );
}
