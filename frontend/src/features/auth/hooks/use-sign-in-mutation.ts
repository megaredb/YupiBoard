import { useMutation, useQueryClient, type UseMutationResult } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { getAccountBannedUntil, isAccountBannedError } from "@/shared/api/errors";
import type { TokenResponse, UserRead } from "@/shared/api/generated/model";
import { AccountBannedError, startSession } from "@/features/auth/api/session-lifecycle";
import { getHomePath } from "@/features/auth/lib/home-path";
import { isProfileComplete } from "@/features/auth/lib/is-profile-complete";
import { toSafeRedirect } from "@/features/auth/lib/safe-redirect";

function isBannedSignInError(error: unknown): boolean {
  return error instanceof AccountBannedError || isAccountBannedError(error);
}

export function useSignInMutation<TVariables>(
  signIn: (variables: TVariables) => Promise<TokenResponse>,
  redirectTo: string | undefined,
): UseMutationResult<UserRead, unknown, TVariables> {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    mutationFn: async (variables: TVariables) => startSession(queryClient, await signIn(variables)),
    onSuccess: (user) => {
      if (!isProfileComplete(user)) return navigate({ to: "/profile/complete" });
      const target = toSafeRedirect(redirectTo);
      return target ? navigate({ href: target }) : navigate({ to: getHomePath(user) });
    },
    onError: (error) => {
      if (isBannedSignInError(error)) {
        const until = getAccountBannedUntil(error) ?? undefined;
        void navigate({ to: "/banned", search: { source: "login", until } });
      }
    },
  });
}
