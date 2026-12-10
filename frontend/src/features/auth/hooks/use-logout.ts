import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { logoutApiV1AuthLogoutPost } from "@/shared/api/generated/endpoints/auth/auth";
import { unregisterPushDeviceApiV1NotificationsPushDevicesUnregisterPost } from "@/shared/api/generated/endpoints/notifications/notifications";
import { showToast } from "@/shared/lib/toast/toast-store";
import { getPushToken } from "@/shared/platform/push-notifications";
import { endSession } from "@/features/auth/api/session-lifecycle";
import { sessionTokenStore } from "@/features/auth/lib/session-storage";

/** Runs while the session is still valid: the next account on this phone must not get our pushes. */
async function unregisterPushDevice(): Promise<void> {
  const pushToken = getPushToken();
  if (!pushToken) return;
  try {
    await unregisterPushDeviceApiV1NotificationsPushDevicesUnregisterPost({ token: pushToken });
  } catch {
    // Server unreachable: logging out still works, and the next sign-in re-assigns the token.
  }
}

async function revokeRefreshToken(): Promise<void> {
  const refreshToken = sessionTokenStore.getRefreshToken();
  const pushToken = getPushToken();
  try {
    await logoutApiV1AuthLogoutPost({
      ...(refreshToken ? { refresh_token: refreshToken } : {}),
      ...(pushToken ? { push_token: pushToken } : {}),
    });
  } catch {
    // Server unreachable: the local session still ends.
  }
}

export function useLogout(): { logout: () => void; isPending: boolean } {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const mutation = useMutation({
    mutationFn: async () => {
      await unregisterPushDevice();
      await revokeRefreshToken();
      await endSession(queryClient);
    },
    onSuccess: () => {
      showToast(t("auth.session.loggedOut"));
      return navigate({ to: "/events" });
    },
  });
  return { logout: () => mutation.mutate(), isPending: mutation.isPending };
}
