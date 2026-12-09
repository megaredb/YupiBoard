import {
  getGetPromotionTransactionApiV1PromotionsTransactionIdGetQueryOptions,
  getQuotePromotionApiV1PromotionsEventsEventIdQuoteGetQueryOptions,
} from "@/shared/api/generated/endpoints/promotions/promotions";

export function promotionQuoteQueryOptions(eventId: string, promotedUntil: string) {
  return getQuotePromotionApiV1PromotionsEventsEventIdQuoteGetQueryOptions(eventId, {
    promoted_until: promotedUntil,
  });
}

const PAYMENT_POLL_INTERVAL_MS = 2_000;

/** The payment is settled by a provider webhook, so the status is polled until it leaves "Pending". */
export function promotionTransactionQueryOptions(transactionId: string) {
  return getGetPromotionTransactionApiV1PromotionsTransactionIdGetQueryOptions(transactionId, {
    query: {
      refetchInterval: (query) =>
        query.state.data?.status === "Pending" ? PAYMENT_POLL_INTERVAL_MS : false,
    },
  });
}
