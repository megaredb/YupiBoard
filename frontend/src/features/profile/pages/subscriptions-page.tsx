import { getRouteApi, useNavigate } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { PageContainer } from "@/shared/layout/page-container";
import { PageHeader } from "@/shared/layout/page-header";
import { buildPaginationPages } from "@/shared/lib/pagination/build-pagination-pages";
import { getPageRange } from "@/shared/lib/pagination/get-page-range";
import { Pagination } from "@/shared/ui/pagination";
import { SUBSCRIPTIONS_PAGE_SIZE } from "@/features/profile/api/subscriptions-query";
import { SubscriptionList } from "@/features/profile/components/subscriptions/subscription-list";
import { useMySubscriptions } from "@/features/profile/hooks/use-my-subscriptions";

const route = getRouteApi("/_authenticated/subscriptions");

export function SubscriptionsPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { page } = route.useSearch();
  const subscriptions = useMySubscriptions(page);
  const { total, totalPages } = subscriptions;
  const handlePageChange = (next: number) =>
    void navigate({ to: "/subscriptions", search: { page: next } });

  return (
    <PageContainer size="narrow">
      <PageHeader
        title={t("profile.subscriptions.title")}
        description={t("profile.subscriptions.description")}
      />
      <div className="mt-6 space-y-6">
        <SubscriptionList state={subscriptions.list} isRefreshing={subscriptions.isRefreshing} />
        {total !== null && totalPages > 1 && (
          <Pagination
            pages={buildPaginationPages(page, totalPages)}
            currentPage={page}
            totalPages={totalPages}
            summary={t("profile.subscriptions.pageSummary", {
              ...getPageRange(page, SUBSCRIPTIONS_PAGE_SIZE, total),
              total,
            })}
            labels={{
              navigation: t("common.pagination.label"),
              previous: t("common.pagination.previous"),
              next: t("common.pagination.next"),
            }}
            onPageChange={handlePageChange}
          />
        )}
      </div>
    </PageContainer>
  );
}
