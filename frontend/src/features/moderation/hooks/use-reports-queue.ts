import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { ComplaintQueueItem } from "@/shared/api/generated/model";
import { toListState, type ListState } from "@/shared/lib/list-state";
import {
  reportsPendingCountQueryOptions,
  reportsQueueQueryOptions,
} from "@/features/moderation/api/report-queries";
import type { ReportsSearch } from "@/features/moderation/schemas/reports-search.schema";

interface ReportsQueue {
  list: ListState<ComplaintQueueItem>;
  /** Reports matching the search; `null` until the tab has loaded. */
  total: number | null;
  totalPages: number;
  pendingCount: number | null;
  isRefreshing: boolean;
}

export function useReportsQueue(search: ReportsSearch): ReportsQueue {
  const query = useQuery({
    ...reportsQueueQueryOptions(search),
    placeholderData: keepPreviousData,
  });
  const pending = useQuery(reportsPendingCountQueryOptions());

  return {
    list: toListState(query, query.data?.items),
    total: query.data?.total ?? null,
    totalPages: query.data?.total_pages ?? 1,
    pendingCount: pending.data?.total ?? null,
    isRefreshing: query.isPlaceholderData,
  };
}
