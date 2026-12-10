import { useTranslation } from "react-i18next";
import { useSubmitComplaintApiV1UsersMeComplaintsPost } from "@/shared/api/generated/endpoints/users/users";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import { showToast } from "@/shared/lib/toast/toast-store";

export function useReportEvent(eventId: string) {
  const { t } = useTranslation();
  const mutation = useSubmitComplaintApiV1UsersMeComplaintsPost({
    mutation: {
      onSuccess: () => {
        showToast(t("events.report.submitted"));
      },
      onError: (error) => {
        showToast(
          t(
            getApiErrorKey(error, "events.report.failed", {
              409: "events.report.alreadyReported",
              403: "events.report.notEligible",
            }),
          ),
          { tone: "error" },
        );
      },
    },
  });

  return {
    report: (reason: string) => mutation.mutate({ data: { event_id: eventId, reason } }),
    isPending: mutation.isPending,
  };
}
