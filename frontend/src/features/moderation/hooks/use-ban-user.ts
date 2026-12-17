import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { isApiError } from "@/shared/api/errors";
import { useBanUserApiV1ModerationUsersUserIdBansPost } from "@/shared/api/generated/endpoints/moderation/moderation";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import { showToast } from "@/shared/lib/toast/toast-store";

export function useBanUser(onSuccess: () => void) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const mutation = useBanUserApiV1ModerationUsersUserIdBansPost({
    mutation: {
      onSuccess: async () => {
        await queryClient.invalidateQueries();
        showToast(t("moderation.banDialog.success"));
        onSuccess();
      },
      onError: (error) => {
        // Another admin banned the user meanwhile: refresh the page that still offers the action.
        if (isApiError(error) && error.status === 409) void queryClient.invalidateQueries();
        showToast(
          t(
            getApiErrorKey(error, "moderation.banDialog.failed", {
              403: "moderation.banDialog.cannotBanAdmin",
              404: "moderation.banDialog.userNotFound",
              409: "moderation.banDialog.cannotBanTwice",
            }),
          ),
          { tone: "error" },
        );
      },
    },
  });

  return {
    banUser: (userId: string, reason: string) =>
      mutation.mutate({ userId, data: { reason: reason.trim() } }),
    isPending: mutation.isPending,
  };
}
