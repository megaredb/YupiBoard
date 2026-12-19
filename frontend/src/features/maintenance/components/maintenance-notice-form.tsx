import { Controller, type Control } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { FormField } from "@/shared/components/form-field";
import { TextField } from "@/shared/components/text-field";
import { useAppForm } from "@/shared/hooks/use-app-form";
import { useFieldError } from "@/shared/i18n/use-field-error";
import { getTodayIsoDate } from "@/shared/lib/date/iso-date";
import { Button } from "@/shared/ui/button";
import { DatePicker } from "@/shared/ui/date-picker";
import { TimePicker } from "@/shared/ui/time-picker";
import {
  MAINTENANCE_NOTICE_LIMITS,
  maintenanceNoticeSchema,
  type MaintenanceNoticeFormInput,
  type MaintenanceNoticeFormValues,
} from "@/features/maintenance/schemas/maintenance-notice.schema";

interface MaintenanceNoticeFormProps {
  isCreating: boolean;
  /** Resolves to whether the notice was saved, so the form clears only on success. */
  onCreate: (values: MaintenanceNoticeFormValues) => Promise<boolean>;
}

const DEFAULT_VALUES: MaintenanceNoticeFormInput = {
  title: "",
  message: "",
  startsAt: "",
  endsAt: "",
};

function splitDateTime(value: string): { date: string; time: string } {
  const [date = "", time = ""] = value.split("T");
  return { date, time: time.slice(0, 5) };
}

function MaintenanceDateTimeField({
  control,
  name,
  label,
  error,
  disabled,
  minDate,
  onAfterChange,
}: {
  control: Control<MaintenanceNoticeFormInput>;
  name: "startsAt" | "endsAt";
  label: string;
  error?: string;
  disabled: boolean;
  minDate?: string;
  onAfterChange: () => void;
}) {
  const { i18n } = useTranslation();

  return (
    <Controller
      control={control}
      name={name}
      render={({ field }) => {
        const { date, time } = splitDateTime(field.value);
        const update = (nextValue: string) => {
          field.onChange(nextValue);
          onAfterChange();
        };
        return (
          <FormField label={label} isRequired error={error}>
            {(fieldControl) => (
              <div className="grid grid-cols-[1fr_7.5rem] gap-2">
                <DatePicker
                  {...fieldControl}
                  locale={i18n.language}
                  value={date}
                  min={minDate}
                  disabled={disabled}
                  onChange={(nextDate) => update(nextDate ? `${nextDate}T${time || "00:00"}` : "")}
                />
                <TimePicker
                  aria-invalid={fieldControl["aria-invalid"]}
                  aria-describedby={fieldControl["aria-describedby"]}
                  value={time}
                  disabled={disabled}
                  onChange={(nextTime) => update(`${date || getTodayIsoDate()}T${nextTime}`)}
                />
              </div>
            )}
          </FormField>
        );
      }}
    />
  );
}

export function MaintenanceNoticeForm({ isCreating, onCreate }: MaintenanceNoticeFormProps) {
  const { t } = useTranslation();
  const fieldError = useFieldError();
  const form = useAppForm(maintenanceNoticeSchema, { defaultValues: DEFAULT_VALUES });
  const { errors } = form.formState;

  const startDate = splitDateTime(form.watch("startsAt")).date;
  const revalidateDateRange = () => {
    const { startsAt, endsAt } = form.getValues();
    if ((startsAt && endsAt) || errors.endsAt) void form.trigger("endsAt");
  };
  const handleCreateNotice = form.handleSubmit(async (values) => {
    if (await onCreate(values)) form.reset(DEFAULT_VALUES);
  });

  return (
    <form
      noValidate
      className="grid grid-cols-1 gap-4 sm:grid-cols-2"
      onSubmit={handleCreateNotice}
    >
      <TextField
        label={t("moderation.maintenance.titleLabel")}
        maxLength={MAINTENANCE_NOTICE_LIMITS.titleMax}
        isRequired
        error={fieldError(errors.title?.message)}
        disabled={isCreating}
        {...form.register("title")}
      />
      <TextField
        label={t("moderation.maintenance.messageLabel")}
        maxLength={MAINTENANCE_NOTICE_LIMITS.messageMax}
        isRequired
        error={fieldError(errors.message?.message)}
        disabled={isCreating}
        {...form.register("message")}
      />
      <MaintenanceDateTimeField
        control={form.control}
        name="startsAt"
        label={t("moderation.maintenance.startsAtLabel")}
        error={fieldError(errors.startsAt?.message)}
        disabled={isCreating}
        minDate={getTodayIsoDate()}
        onAfterChange={revalidateDateRange}
      />
      <MaintenanceDateTimeField
        control={form.control}
        name="endsAt"
        label={t("moderation.maintenance.endsAtLabel")}
        error={fieldError(errors.endsAt?.message)}
        disabled={isCreating}
        minDate={startDate || getTodayIsoDate()}
        onAfterChange={revalidateDateRange}
      />
      <div className="sm:col-span-2">
        <Button type="submit" isLoading={isCreating}>
          {t("moderation.maintenance.createAction")}
        </Button>
      </div>
    </form>
  );
}
