import { useTranslation } from "react-i18next";
import { TextField } from "@/shared/components/text-field";
import { useAppForm } from "@/shared/hooks/use-app-form";
import { useFieldError } from "@/shared/i18n/use-field-error";
import { Button } from "@/shared/ui/button";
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

export function MaintenanceNoticeForm({ isCreating, onCreate }: MaintenanceNoticeFormProps) {
  const { t } = useTranslation();
  const fieldError = useFieldError();
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useAppForm(maintenanceNoticeSchema, { defaultValues: DEFAULT_VALUES });

  const handleCreateNotice = handleSubmit(async (values) => {
    if (await onCreate(values)) reset(DEFAULT_VALUES);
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
        {...register("title")}
      />
      <TextField
        label={t("moderation.maintenance.messageLabel")}
        maxLength={MAINTENANCE_NOTICE_LIMITS.messageMax}
        isRequired
        error={fieldError(errors.message?.message)}
        disabled={isCreating}
        {...register("message")}
      />
      <TextField
        label={t("moderation.maintenance.startsAtLabel")}
        type="datetime-local"
        isRequired
        error={fieldError(errors.startsAt?.message)}
        disabled={isCreating}
        {...register("startsAt")}
      />
      <TextField
        label={t("moderation.maintenance.endsAtLabel")}
        type="datetime-local"
        isRequired
        error={fieldError(errors.endsAt?.message)}
        disabled={isCreating}
        {...register("endsAt")}
      />
      <div className="sm:col-span-2">
        <Button type="submit" isLoading={isCreating}>
          {t("moderation.maintenance.createAction")}
        </Button>
      </div>
    </form>
  );
}
