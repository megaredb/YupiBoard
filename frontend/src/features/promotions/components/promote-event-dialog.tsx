import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { FormAlert } from "@/shared/components/form-alert";
import { Button } from "@/shared/ui/button";
import { Dialog } from "@/shared/ui/dialog";
import { CurrentPromotionNote } from "@/features/promotions/components/current-promotion-note";
import { PromotionDaysField } from "@/features/promotions/components/promotion-days-field";
import { PromotionQuoteSummary } from "@/features/promotions/components/promotion-quote-summary";
import { usePromoteEventForm } from "@/features/promotions/hooks/use-promote-event-form";
import { CANNOT_EXTEND_KEYS } from "@/features/promotions/lib/cannot-extend-keys";
import { MAX_PROMOTION_DAYS } from "@/features/promotions/lib/promotion-period";

interface PromoteEventDialogProps {
  event: EventRead;
  onClose: () => void;
}

export function PromoteEventDialog({ event, onClose }: PromoteEventDialogProps) {
  const { t } = useTranslation();
  const { form, maxDays, limit, quote, isPending, canPay, submit } = usePromoteEventForm(event);
  const isAtMaxLimit = maxDays < 1;
  const handleOpenChange = (isOpen: boolean) => {
    if (!isOpen) onClose();
  };

  return (
    <Dialog open onOpenChange={handleOpenChange}>
      <Dialog.Content closeLabel={t("common.close")}>
        <Dialog.Header>
          <Dialog.Title className="pr-8">{t("promotions.dialog.title")}</Dialog.Title>
          <Dialog.Description>{t("promotions.dialog.description")}</Dialog.Description>
        </Dialog.Header>
        <CurrentPromotionNote promotedUntil={event.promoted_until} />
        <PromotionDaysField form={form} maxDays={maxDays} />
        {isAtMaxLimit ? (
          <FormAlert message={t(CANNOT_EXTEND_KEYS[limit], { count: MAX_PROMOTION_DAYS })} />
        ) : (
          <>
            <PromotionQuoteSummary quote={quote} eventStart={event.start_datetime} />
            <p className="text-xs text-muted-foreground">{t("promotions.dialog.paymentNote")}</p>
          </>
        )}
        <Dialog.Footer>
          <Button variant="outline" size="xl" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button size="xl" disabled={!canPay} isLoading={isPending} onClick={submit}>
            {t("promotions.dialog.pay")}
          </Button>
        </Dialog.Footer>
      </Dialog.Content>
    </Dialog>
  );
}
