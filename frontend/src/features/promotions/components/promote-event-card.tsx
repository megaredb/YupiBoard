import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { formatPrice, parseDecimal } from "@/shared/lib/format/format-number";
import { Button } from "@/shared/ui/button";
import { Card } from "@/shared/ui/card";
import { Skeleton } from "@/shared/ui/skeleton";
import { PromoteEventDialog } from "@/features/promotions/components/promote-event-dialog";
import { usePromotionQuote } from "@/features/promotions/hooks/use-promotion-quote";
import { canPromoteEvent } from "@/features/promotions/lib/can-promote-event";
import { CANNOT_EXTEND_KEYS } from "@/features/promotions/lib/cannot-extend-keys";
import {
  DEFAULT_PROMOTION_DAYS,
  getPromotionWindow,
  MAX_PROMOTION_DAYS,
  type PromotionLimit,
} from "@/features/promotions/lib/promotion-period";

interface PromoteEventCardProps {
  event: EventRead;
}

function PromotePriceLine({ eventId, limit }: { eventId: string; limit: PromotionLimit }) {
  const { t } = useTranslation();
  const quote = usePromotionQuote(eventId, DEFAULT_PROMOTION_DAYS, CANNOT_EXTEND_KEYS[limit]);

  if (quote.status === "error") {
    return (
      <p role="alert" className="text-sm text-destructive">
        {t(quote.messageKey, { count: MAX_PROMOTION_DAYS })}
      </p>
    );
  }
  if (quote.status !== "success") return <Skeleton className="h-9 w-28 rounded-lg" />;

  return (
    <div className="flex items-baseline gap-1.5">
      <span className="text-3xl font-bold tracking-tight text-foreground">
        {formatPrice(parseDecimal(quote.quote.price_per_day), quote.quote.currency)}
      </span>
      <span className="text-xs text-muted-foreground">{t("promotions.card.perDaySuffix")}</span>
    </div>
  );
}

function PromoteOffer({ event, limit }: { event: EventRead; limit: PromotionLimit }) {
  const { t } = useTranslation();
  const [isOpen, setOpen] = useState(false);
  const handleOpen = () => setOpen(true);
  const handleClose = () => setOpen(false);

  return (
    <>
      <div className="space-y-1">
        <PromotePriceLine eventId={event.id} limit={limit} />
        <p className="text-xs text-muted-foreground">{t("promotions.card.note")}</p>
      </div>
      <Button type="button" size="xl" className="w-full text-sm shadow-sm" onClick={handleOpen}>
        {t("promotions.card.action")}
      </Button>
      {isOpen && <PromoteEventDialog event={event} onClose={handleClose} />}
    </>
  );
}

export function PromoteEventCard({ event }: PromoteEventCardProps) {
  const { t } = useTranslation();
  if (!canPromoteEvent(event)) return null;
  const { maxDays, limit } = getPromotionWindow(event);

  return (
    <Card size="lg">
      <Card.Content className="space-y-4">
        <div className="space-y-1">
          <h2 className="text-sm font-semibold text-foreground">{t("promotions.card.title")}</h2>
          <p className="text-xs leading-relaxed text-muted-foreground">
            {t("promotions.card.description")}
          </p>
        </div>
        {maxDays > 0 ? (
          <PromoteOffer event={event} limit={limit} />
        ) : (
          <p className="rounded-xl bg-primary/10 p-3 text-sm text-foreground">
            {t(CANNOT_EXTEND_KEYS[limit], { count: MAX_PROMOTION_DAYS })}
          </p>
        )}
      </Card.Content>
    </Card>
  );
}
