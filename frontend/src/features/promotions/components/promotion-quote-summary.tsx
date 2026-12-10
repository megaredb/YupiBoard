import { useTranslation } from "react-i18next";
import { formatShortDateTime } from "@/shared/lib/format/format-date";
import { formatPrice, parseDecimal } from "@/shared/lib/format/format-number";
import { keepOnOneLine } from "@/shared/lib/format/keep-on-one-line";
import { Skeleton } from "@/shared/ui/skeleton";
import type { QuoteState } from "@/features/promotions/hooks/use-promotion-quote";
import { MAX_PROMOTION_DAYS } from "@/features/promotions/lib/promotion-period";

interface PromotionQuoteSummaryProps {
  quote: QuoteState;
  eventStart: string;
}

export function PromotionQuoteSummary({ quote, eventStart }: PromotionQuoteSummaryProps) {
  const { t } = useTranslation();

  if (quote.status === "idle") {
    return <p className="text-sm text-muted-foreground">{t("promotions.dialog.pickDays")}</p>;
  }
  if (quote.status === "pending") return <Skeleton className="h-24 w-full rounded-xl" />;
  if (quote.status === "error") {
    return (
      <p role="alert" className="text-sm text-destructive">
        {t(quote.messageKey, { count: MAX_PROMOTION_DAYS })}
      </p>
    );
  }

  const {
    promoted_from: from,
    promoted_until: until,
    days,
    price_per_day,
    amount,
    currency,
  } = quote.quote;
  const endsAtStart = Date.parse(until) === Date.parse(eventStart);
  return (
    <div className="space-y-2">
      <dl className="space-y-2 rounded-xl bg-muted/50 p-4 text-sm">
        <div className="flex justify-between gap-3">
          <dt className="text-muted-foreground">{t("promotions.dialog.period")}</dt>
          <dd className="text-right font-medium">
            {/* Narrow phones may wrap the range only at the dash, never inside a date. */}
            {t("promotions.dialog.periodRange", {
              from: keepOnOneLine(formatShortDateTime(from)),
              until: keepOnOneLine(formatShortDateTime(until)),
            })}
          </dd>
        </div>

        <div className="flex justify-between gap-3">
          <dt className="text-muted-foreground">{t("promotions.dialog.days", { count: days })}</dt>
          <dd className="font-medium">
            {t("promotions.dialog.perDay", {
              price: formatPrice(parseDecimal(price_per_day), currency),
            })}
          </dd>
        </div>
        <div className="flex justify-between gap-3 border-t border-border pt-2 text-base">
          <dt className="font-semibold">{t("promotions.dialog.total")}</dt>
          <dd className="font-bold text-primary">{formatPrice(parseDecimal(amount), currency)}</dd>
        </div>
      </dl>
      {endsAtStart && (
        <p className="text-xs text-muted-foreground">{t("promotions.dialog.endsAtStart")}</p>
      )}
    </div>
  );
}
