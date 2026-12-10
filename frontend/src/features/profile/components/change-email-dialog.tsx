import { useTranslation } from "react-i18next";
import { FormAlert } from "@/shared/components/form-alert";
import { TextField } from "@/shared/components/text-field";
import { useAppForm } from "@/shared/hooks/use-app-form";
import { useFieldError } from "@/shared/i18n/use-field-error";
import { PASSWORD_LIMITS } from "@/shared/lib/validators/password";
import { Button } from "@/shared/ui/button";
import { Dialog } from "@/shared/ui/dialog";
import type { EmailDialog } from "@/features/profile/hooks/use-email-dialog";
import {
  createChangeEmailSchema,
  type ChangeEmailFormValues,
} from "@/features/profile/schemas/change-email.schema";

interface ChangeEmailDialogProps {
  hasPassword: boolean;
  dialog: EmailDialog;
}

const DEFAULT_VALUES: ChangeEmailFormValues = { newEmail: "", currentPassword: "" };

function ChangeEmailDialogForm({ hasPassword, dialog }: ChangeEmailDialogProps) {
  const { t } = useTranslation();
  const fieldError = useFieldError();
  const schema = createChangeEmailSchema(hasPassword);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useAppForm(schema, { defaultValues: DEFAULT_VALUES });

  return (
    <form noValidate className="space-y-4" onSubmit={handleSubmit(dialog.submit)}>
      <TextField
        label={t("profile.emailDialog.newEmail")}
        type="email"
        autoComplete="email"
        isRequired
        error={fieldError(errors.newEmail?.message)}
        disabled={dialog.isPending}
        {...register("newEmail")}
      />
      {hasPassword && (
        <TextField
          label={t("profile.emailDialog.currentPassword")}
          type="password"
          autoComplete="current-password"
          maxLength={PASSWORD_LIMITS.max}
          isRequired
          error={fieldError(errors.currentPassword?.message)}
          disabled={dialog.isPending}
          {...register("currentPassword")}
        />
      )}
      <Dialog.Footer className="pt-2">
        <Button type="button" variant="outline" onClick={dialog.close} disabled={dialog.isPending}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" isLoading={dialog.isPending}>
          {t("profile.emailDialog.submit")}
        </Button>
      </Dialog.Footer>
    </form>
  );
}

export function ChangeEmailDialog({ hasPassword, dialog }: ChangeEmailDialogProps) {
  const { t } = useTranslation();
  if (!dialog.isOpen) return null;
  const handleOpenChange = (open: boolean) => {
    if (!open) dialog.close();
  };

  return (
    <Dialog open onOpenChange={handleOpenChange}>
      <Dialog.Content closeLabel={t("common.close")}>
        <Dialog.Header>
          <Dialog.Title>{t("profile.emailDialog.title")}</Dialog.Title>
          <Dialog.Description>{t("profile.emailDialog.description")}</Dialog.Description>
        </Dialog.Header>
        {dialog.errorKey && <FormAlert message={t(dialog.errorKey)} />}
        <ChangeEmailDialogForm hasPassword={hasPassword} dialog={dialog} />
      </Dialog.Content>
    </Dialog>
  );
}
