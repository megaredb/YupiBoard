import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { getGetTermsConfigApiV1AuthTermsGetQueryOptions } from "@/shared/api/generated/endpoints/auth/auth";
import { useAcceptTermsApiV1UsersMeAcceptTermsPost } from "@/shared/api/generated/endpoints/users/users";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import { showToast } from "@/shared/lib/toast/toast-store";
import { currentUserQueryOptions } from "@/features/auth/api/current-user-query";
import { useCurrentUser } from "@/features/auth/hooks/use-current-user";

const TERMS_STALE_TIME_MS = 5 * 60_000;

export function useTermsGate(): {
  needsAcceptance: boolean;
  currentVersion: string | null;
  acceptTerms: () => void;
  isPending: boolean;
} {
  const { t } = useTranslation();
  const user = useCurrentUser();
  const queryClient = useQueryClient();

  const termsQuery = useQuery({
    ...getGetTermsConfigApiV1AuthTermsGetQueryOptions(),
    enabled: user !== null,
    staleTime: TERMS_STALE_TIME_MS,
  });

  const currentVersion = termsQuery.data?.current_terms_version ?? null;
  const needsAcceptance =
    user !== null && currentVersion !== null && user.terms_version !== currentVersion;

  const mutation = useAcceptTermsApiV1UsersMeAcceptTermsPost({
    mutation: {
      onSuccess: async (updatedUser) => {
        queryClient.setQueryData(currentUserQueryOptions().queryKey, updatedUser);
        await queryClient.invalidateQueries();
        showToast(t("auth.termsGate.accepted"));
      },
      onError: (error) =>
        showToast(t(getApiErrorKey(error, "auth.termsGate.failed")), { tone: "error" }),
    },
  });

  const acceptTerms = () => {
    if (!currentVersion) return;
    mutation.mutate({ data: { terms_version: currentVersion } });
  };

  return { needsAcceptance, currentVersion, acceptTerms, isPending: mutation.isPending };
}
