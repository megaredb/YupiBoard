import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { registerPushDeviceApiV1NotificationsPushDevicesPut } from "@/shared/api/generated/endpoints/notifications/notifications";
import { useActiveLanguage } from "@/shared/i18n/language";
import { ensurePushChannel, requestPushToken } from "@/shared/platform/push-notifications";
import { useCurrentUser } from "@/features/auth";

/**
 * Registers this Android install for push notifications of the signed-in user. The backend writes
 * pushes itself, so it is told the app language again whenever the user switches it.
 */
export function usePushRegistration(): void {
  const { t } = useTranslation();
  const language = useActiveLanguage();
  const userId = useCurrentUser()?.id ?? null;

  // ORG-9: subscribes to an external system (the device's push registration).
  useEffect(() => {
    if (!userId) return;
    const controller = new AbortController();

    const register = async () => {
      await ensurePushChannel(
        t("notifications.pushChannel.name"),
        t("notifications.pushChannel.description"),
      );
      const token = await requestPushToken();
      if (!token || controller.signal.aborted) return;
      await registerPushDeviceApiV1NotificationsPushDevicesPut(
        { token, language },
        undefined,
        controller.signal,
      );
    };
    register().catch(() => {
      // Push is best effort: the bell still updates over SSE, and the next launch retries.
    });

    return () => controller.abort();
  }, [language, userId, t]);
}
