import { useTranslation } from "react-i18next";
import { useResendVerificationEmailApiV1AuthResendVerificationPost } from "@/shared/api/generated/endpoints/auth/auth";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import { showToast } from "@/shared/lib/toast/toast-store";

export function useResendVerification(): { resend: () => void; isPending: boolean } {
  const { t } = useTranslation();
  const mutation = useResendVerificationEmailApiV1AuthResendVerificationPost({
    mutation: {
      onSuccess: () => showToast(t("auth.verifyEmail.resent")),
      onError: (error) =>
        showToast(t(getApiErrorKey(error, "auth.verifyEmail.resendFailed")), { tone: "error" }),
    },
  });
  return { resend: () => mutation.mutate(), isPending: mutation.isPending };
}
