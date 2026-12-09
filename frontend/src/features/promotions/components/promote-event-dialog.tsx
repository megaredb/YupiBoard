import { Controller } from "react-hook-form";
import { useTranslation } from "react-i18next";
import type { EventRead } from "@/shared/api/generated/model";
import { FormField } from "@/shared/components/form-field";
import { useFieldError } from "@/shared/i18n/use-field-error";
import { getTodayIsoDate } from "@/shared/lib/date/iso-date";
import { Button } from "@/shared/ui/button";
import { DatePicker } from "@/shared/ui/date-picker";
import { Dialog } from "@/shared/ui/dialog";
import { TimePicker } from "@/shared/ui/time-picker";
import { PromotionQuoteSummary } from "@/features/promotions/components/promotion-quote-summary";
import { usePromoteEventForm } from "@/features/promotions/hooks/use-promote-event-form";
import { getEventStartDate } from "@/features/promotions/lib/promotion-period";

interface PromoteEventDialogProps {
  event: EventRead;
  onClose: () => void;
}

export function PromoteEventDialog({ event, onClose }: PromoteEventDialogProps) {
  const { t, i18n } = useTranslation();
  const fieldError = useFieldError();
  const { form, quote, isPending, canPay, submit } = usePromoteEventForm(event);
  const { control, formState } = form;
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
        <div className="grid gap-4 sm:grid-cols-2">
          <Controller
            control={control}
            name="date"
            rules={{ deps: "time" }}
            render={({ field }) => (
              <FormField
                label={t("promotions.dialog.endDate")}
                isRequired
                error={fieldError(formState.errors.date?.message)}
              >
                {(fieldControl) => (
                  <DatePicker
                    {...fieldControl}
                    locale={i18n.language}
                    value={field.value}
                    min={getTodayIsoDate()}
                    max={getEventStartDate(event.start_datetime)}
                    onChange={field.onChange}
                  />
                )}
              </FormField>
            )}
          />
          <Controller
            control={control}
            name="time"
            rules={{ deps: "date" }}
            render={({ field }) => (
              <FormField
                label={t("promotions.dialog.endTime")}
                isRequired
                error={fieldError(formState.errors.time?.message)}
              >
                {(fieldControl) => (
                  <TimePicker {...fieldControl} value={field.value} onChange={field.onChange} />
                )}
              </FormField>
            )}
          />
        </div>
        <PromotionQuoteSummary quote={quote} />
        <p className="text-xs text-muted-foreground">{t("promotions.dialog.paymentNote")}</p>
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
