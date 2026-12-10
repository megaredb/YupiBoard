import { confirmEmailChangeApiV1AuthConfirmEmailChangePost } from "@/shared/api/generated/endpoints/auth/auth";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import { sessionTokenStore } from "@/features/auth/lib/session-storage";

export type ConfirmEmailChangeResult =
  | { status: "confirmed"; email: string }
  | { status: "missing-token" }
  | { status: "failed"; errorKey: TranslationKey };

/** Loader of `/confirm-email-change`: single-use token, clears local session on success. */
export async function confirmEmailChangeToken(
  token: string | undefined,
): Promise<ConfirmEmailChangeResult> {
  if (!token) return { status: "missing-token" };
  try {
    const user = await confirmEmailChangeApiV1AuthConfirmEmailChangePost({ token });
    await sessionTokenStore.clear();
    return { status: "confirmed", email: user.email };
  } catch (error) {
    return {
      status: "failed",
      errorKey: getApiErrorKey(error, "auth.confirmEmailChange.failed", {
        400: "auth.confirmEmailChange.invalidToken",
        409: "auth.confirmEmailChange.emailTaken",
      }),
    };
  }
}
