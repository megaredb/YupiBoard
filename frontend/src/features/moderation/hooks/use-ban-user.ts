import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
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
      onError: (error) =>
        showToast(
          t(
            getApiErrorKey(error, "moderation.banDialog.failed", {
              403: "moderation.banDialog.cannotBanAdmin",
              404: "moderation.banDialog.userNotFound",
            }),
          ),
          { tone: "error" },
        ),
    },
  });

  return {
    banUser: (userId: string, reason: string) =>
      mutation.mutate({ userId, data: { reason: reason.trim() } }),
    isPending: mutation.isPending,
  };
}
