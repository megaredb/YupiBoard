import { getListMySubscriptionsApiV1UsersMeSubscriptionsGetQueryOptions } from "@/shared/api/generated/endpoints/subscriptions/subscriptions";

export const SUBSCRIPTIONS_PAGE_SIZE = 20;

export function mySubscriptionsQueryOptions(page: number) {
  return getListMySubscriptionsApiV1UsersMeSubscriptionsGetQueryOptions({
    page,
    limit: SUBSCRIPTIONS_PAGE_SIZE,
  });
}
