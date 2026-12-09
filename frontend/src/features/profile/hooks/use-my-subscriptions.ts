import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { SubscribedOrganizerRead } from "@/shared/api/generated/model";
import { toListState, type ListState } from "@/shared/lib/list-state";
import { mySubscriptionsQueryOptions } from "@/features/profile/api/subscriptions-query";

interface MySubscriptions {
  list: ListState<SubscribedOrganizerRead>;
  total: number | null;
  totalPages: number;
  isRefreshing: boolean;
}

export function useMySubscriptions(page: number): MySubscriptions {
  const query = useQuery({
    ...mySubscriptionsQueryOptions(page),
    placeholderData: keepPreviousData,
  });
  return {
    list: toListState(query, query.data?.items),
    total: query.data?.total ?? null,
    totalPages: query.data?.total_pages ?? 1,
    isRefreshing: query.isPlaceholderData,
  };
}
