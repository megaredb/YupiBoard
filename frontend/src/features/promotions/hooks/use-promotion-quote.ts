import { useQuery } from "@tanstack/react-query";
import type { PromotionQuote } from "@/shared/api/generated/model";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import { promotionQuoteQueryOptions } from "@/features/promotions/api/promotion-queries";

export type QuoteState =
  | { status: "idle" }
  | { status: "pending" }
  | { status: "error"; messageKey: TranslationKey }
  | { status: "success"; quote: PromotionQuote };

/**
 * Prices the chosen number of days; stays idle while the form holds no valid number.
 * `conflictKey` explains a 409: the promotion already reaches its limit.
 */
export function usePromotionQuote(
  eventId: string,
  days: number | null,
  conflictKey: TranslationKey,
): QuoteState {
  const query = useQuery({
    ...promotionQuoteQueryOptions(eventId, days ?? 0),
    enabled: days !== null,
    retry: false,
  });

  if (days === null) return { status: "idle" };
  if (query.isError) {
    return {
      status: "error",
      messageKey: getApiErrorKey(query.error, "promotions.dialog.quoteFailed", {
        409: conflictKey,
        422: "promotions.dialog.invalidDays",
      }),
    };
  }
  if (!query.data) return { status: "pending" };
  return { status: "success", quote: query.data };
}
