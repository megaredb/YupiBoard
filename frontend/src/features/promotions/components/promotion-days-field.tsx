import { Controller, type UseFormReturn } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { FormField } from "@/shared/components/form-field";
import { useFieldError } from "@/shared/i18n/use-field-error";
import { NumberStepper } from "@/shared/ui/number-stepper";
import { MAX_PROMOTION_DAYS } from "@/features/promotions/lib/promotion-period";
import type { PromoteEventFormValues } from "@/features/promotions/schemas/promote-event.schema";

interface PromotionDaysFieldProps {
  form: UseFormReturn<PromoteEventFormValues>;
  maxDays: number;
}

/** Day counter shown as `chosen/limit`; the limit is 0/0 once the event cannot be extended. */
export function PromotionDaysField({ form, maxDays }: PromotionDaysFieldProps) {
  const { t } = useTranslation();
  const fieldError = useFieldError();
  const hint = (
    <>
      <strong className="font-semibold text-foreground">
        {t("promotions.dialog.maxDays", { count: maxDays > 0 ? maxDays : MAX_PROMOTION_DAYS })}
      </strong>{" "}
      {t("promotions.dialog.daysHint")}
    </>
  );

  return (
    <FormField
      label={t("promotions.dialog.daysLabel")}
      hint={hint}
      isRequired
      error={fieldError(form.formState.errors.days?.message)}
    >
      {(fieldControl) => (
        <Controller
          control={form.control}
          name="days"
          render={({ field }) => (
            <NumberStepper
              {...fieldControl}
              value={field.value}
              onChange={field.onChange}
              min={Math.min(1, maxDays)}
              max={maxDays}
              showMax
              decreaseLabel={t("promotions.dialog.daysDecrease")}
              increaseLabel={t("promotions.dialog.daysIncrease")}
            />
          )}
        />
      )}
    </FormField>
  );
}
