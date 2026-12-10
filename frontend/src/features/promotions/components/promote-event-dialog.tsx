import { Controller } from "react-hook-form";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { FormAlert } from "@/shared/components/form-alert";
import { FormField } from "@/shared/components/form-field";
import { useFieldError } from "@/shared/i18n/use-field-error";
import { Button } from "@/shared/ui/button";
import { Dialog } from "@/shared/ui/dialog";
import { NumberStepper } from "@/shared/ui/number-stepper";
import { CurrentPromotionNote } from "@/features/promotions/components/current-promotion-note";
import { PromotionQuoteSummary } from "@/features/promotions/components/promotion-quote-summary";
import { usePromoteEventForm } from "@/features/promotions/hooks/use-promote-event-form";

interface PromoteEventDialogProps {
  event: EventRead;
  onClose: () => void;
}

export function PromoteEventDialog({ event, onClose }: PromoteEventDialogProps) {
  const { t } = useTranslation();
  const fieldError = useFieldError();
  const { form, maxDays, quote, isPending, canPay, submit } = usePromoteEventForm(event);
  const { control, formState } = form;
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
        {isAtMaxLimit ? (
          <FormAlert message={t("promotions.dialog.alreadyUntilStart")} />
        ) : (
          <>
            <FormField
              label={t("promotions.dialog.daysLabel")}
              hint={t("promotions.dialog.daysHint", { count: maxDays })}
              isRequired
              error={fieldError(formState.errors.days?.message)}
            >
              {(fieldControl) => (
                <Controller
                  control={control}
                  name="days"
                  render={({ field }) => (
                    <NumberStepper
                      {...fieldControl}
                      value={field.value}
                      onChange={field.onChange}
                      min={1}
                      max={maxDays}
                      decreaseLabel={t("promotions.dialog.daysDecrease")}
                      increaseLabel={t("promotions.dialog.daysIncrease")}
                    />
                  )}
                />
              )}
            </FormField>
            <PromotionQuoteSummary quote={quote} eventStart={event.start_datetime} />
            <p className="text-xs text-muted-foreground">{t("promotions.dialog.paymentNote")}</p>
          </>
        )}
        <Dialog.Footer>
          <Button variant="outline" size="xl" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          {!isAtMaxLimit && (
            <Button size="xl" disabled={!canPay} isLoading={isPending} onClick={submit}>
              {t("promotions.dialog.pay")}
            </Button>
          )}
        </Dialog.Footer>
      </Dialog.Content>
    </Dialog>
  );
}
