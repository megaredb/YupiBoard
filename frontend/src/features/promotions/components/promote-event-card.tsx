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

interface PromoteEventCardProps {
  event: EventRead;
}

function PromotePriceLine({ eventId }: { eventId: string }) {
  const { t } = useTranslation();
  const quote = usePromotionQuote(eventId, 1, "promotions.dialog.cannotExtendUntilStart");

  if (quote.status === "pending") {
    return <Skeleton className="h-9 w-28 rounded-lg" />;
  }
  if (quote.status !== "success") return null;

  return (
    <div className="flex items-baseline gap-1.5">
      <span className="text-3xl font-bold tracking-tight text-foreground">
        {formatPrice(parseDecimal(quote.quote.price_per_day), quote.quote.currency)}
      </span>
      <span className="text-xs text-muted-foreground">{t("promotions.card.perDaySuffix")}</span>
    </div>
  );
}

export function PromoteEventCard({ event }: PromoteEventCardProps) {
  const { t } = useTranslation();
  const [isOpen, setOpen] = useState(false);

  if (!canPromoteEvent(event)) return null;

  return (
    <>
      <Card size="lg">
        <Card.Content className="space-y-4">
          <div className="space-y-1">
            <h2 className="text-sm font-semibold text-foreground">{t("promotions.card.title")}</h2>
            <p className="text-xs leading-relaxed text-muted-foreground">
              {t("promotions.card.description")}
            </p>
          </div>
          <div className="space-y-1">
            <PromotePriceLine eventId={event.id} />
            <p className="text-xs text-muted-foreground">{t("promotions.card.note")}</p>
          </div>
          <Button
            type="button"
            variant="default"
            size="xl"
            className="w-full text-sm shadow-sm"
            onClick={() => setOpen(true)}
          >
            {t("promotions.card.action")}
          </Button>
        </Card.Content>
      </Card>
      {isOpen && <PromoteEventDialog event={event} onClose={() => setOpen(false)} />}
    </>
  );
}
