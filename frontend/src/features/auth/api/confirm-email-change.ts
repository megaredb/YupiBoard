import type { QueryClient } from "@tanstack/react-query";
import { confirmEmailChangeApiV1AuthConfirmEmailChangePost } from "@/shared/api/generated/endpoints/auth/auth";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import { endSession } from "@/features/auth/api/session-lifecycle";

export type ConfirmEmailChangeResult =
  | { status: "confirmed"; email: string }
  | { status: "missing-token" }
  | { status: "failed"; errorKey: TranslationKey };

/**
 * Loader of `/confirm-email-change`: single-use token. The backend revokes every session on
 * success, so the local one ends too (tokens and the cached user), not just the tokens.
 */
export async function confirmEmailChangeToken(
  queryClient: QueryClient,
  token: string | undefined,
): Promise<ConfirmEmailChangeResult> {
  if (!token) return { status: "missing-token" };
  try {
    const user = await confirmEmailChangeApiV1AuthConfirmEmailChangePost({ token });
    await endSession(queryClient);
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
