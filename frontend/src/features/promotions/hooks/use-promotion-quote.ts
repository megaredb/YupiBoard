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

const INVALID_DATE_STATUSES = [400, 422] as const;

/** Prices the chosen end date; stays idle while the form holds no valid end date. */
export function usePromotionQuote(eventId: string, promotedUntil: Date | null): QuoteState {
  const query = useQuery({
    ...promotionQuoteQueryOptions(eventId, promotedUntil?.toISOString() ?? ""),
    enabled: promotedUntil !== null,
    retry: false,
  });

  if (promotedUntil === null) return { status: "idle" };
  if (query.isError) {
    const byStatus = Object.fromEntries(
      INVALID_DATE_STATUSES.map((status) => [status, "promotions.dialog.invalidDate" as const]),
    );
    return {
      status: "error",
      messageKey: getApiErrorKey(query.error, "promotions.dialog.quoteFailed", byStatus),
    };
  }
  if (!query.data) return { status: "pending" };
  return { status: "success", quote: query.data };
}
