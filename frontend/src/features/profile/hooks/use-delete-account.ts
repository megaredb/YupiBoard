import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { useDeleteCurrentUserApiV1UsersMeDelete } from "@/shared/api/generated/endpoints/users/users";
import type { DeleteAccountRequest } from "@/shared/api/generated/model";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import { showToast } from "@/shared/lib/toast/toast-store";
import { endSession } from "@/features/auth";

interface DeleteAccount {
  deleteAccount: (payload?: DeleteAccountRequest) => void;
  isPending: boolean;
}

export function useDeleteAccount(): DeleteAccount {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const mutation = useDeleteCurrentUserApiV1UsersMeDelete({
    mutation: {
      onSuccess: async () => {
        await endSession(queryClient);
        showToast(t("profile.deleteAccount.deleted"));
        await navigate({ to: "/events" });
      },
      onError: (error) =>
        showToast(
          t(
            // 409: refused during a started event and its 48h attendance period (SRS V1.4).
            getApiErrorKey(error, "profile.deleteAccount.failed", {
              400: "profile.deleteAccount.invalidPassword",
              409: "profile.deleteAccount.hasActiveEvents",
            }),
          ),
          { tone: "error" },
        ),
    },
  });

  return {
    deleteAccount: (payload) => mutation.mutate({ data: payload ?? null }),
    isPending: mutation.isPending,
  };
}
