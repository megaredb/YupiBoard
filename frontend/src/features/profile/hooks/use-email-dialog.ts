import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useRequestEmailChangeApiV1UsersMeEmailChangePost } from "@/shared/api/generated/endpoints/users/users";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import { showToast } from "@/shared/lib/toast/toast-store";
import type { ChangeEmailFormValues } from "@/features/profile/schemas/change-email.schema";

export interface EmailDialog {
  isOpen: boolean;
  open: () => void;
  close: () => void;
  submit: (values: ChangeEmailFormValues) => void;
  isPending: boolean;
  errorKey: TranslationKey | null;
}

export function useEmailDialog(): EmailDialog {
  const { t } = useTranslation();
  const [isOpen, setOpen] = useState(false);

  const mutation = useRequestEmailChangeApiV1UsersMeEmailChangePost({
    mutation: {
      onSuccess: () => {
        setOpen(false);
        showToast(t("profile.emailDialog.sent"));
      },
    },
  });

  const errorKey = mutation.isError
    ? getApiErrorKey(mutation.error, "profile.emailDialog.failed", {
        400: "profile.emailDialog.invalidRequest",
        409: "profile.emailDialog.emailTaken",
      })
    : null;

  return {
    isOpen,
    open: () => {
      mutation.reset();
      setOpen(true);
    },
    close: () => setOpen(false),
    submit: (values) =>
      mutation.mutate({
        data: {
          new_email: values.newEmail.trim(),
          current_password: values.currentPassword || null,
        },
      }),
    isPending: mutation.isPending,
    errorKey,
  };
}
