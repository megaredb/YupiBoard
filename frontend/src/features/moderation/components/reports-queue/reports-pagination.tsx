import { useTranslation } from "react-i18next";
import { buildPaginationPages } from "@/shared/lib/pagination/build-pagination-pages";
import { getPageRange } from "@/shared/lib/pagination/get-page-range";
import { Pagination } from "@/shared/ui/pagination";
import { REPORTS_PAGE_SIZE } from "@/features/moderation/api/report-queries";

interface ReportsPaginationProps {
  page: number;
  total: number | null;
  totalPages: number;
  onPageChange: (page: number) => void;
}

export function ReportsPagination({
  page,
  total,
  totalPages,
  onPageChange,
}: ReportsPaginationProps) {
  const { t } = useTranslation();
  if (total === null || totalPages <= 1) return null;

  return (
    <Pagination
      pages={buildPaginationPages(page, totalPages)}
      currentPage={page}
      totalPages={totalPages}
      summary={t("moderation.reports.summary", {
        ...getPageRange(page, REPORTS_PAGE_SIZE, total),
        total,
      })}
      labels={{
        navigation: t("common.pagination.label"),
        previous: t("common.pagination.previous"),
        next: t("common.pagination.next"),
      }}
      onPageChange={onPageChange}
    />
  );
}
