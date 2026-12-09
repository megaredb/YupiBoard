import { useTranslation } from "react-i18next";
import { useSubmitComplaintApiV1UsersMeComplaintsPost } from "@/shared/api/generated/endpoints/users/users";
import type { EventRead } from "@/shared/api/generated/model";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import { showToast } from "@/shared/lib/toast/toast-store";

const REPORT_WINDOW_MS = 14 * 24 * 60 * 60 * 1000;

const ELIGIBLE_BOOKING_STATUSES = new Set([
  "Pending",
  "Confirmed",
  "Waitlist",
  "Attended",
  "NoShow",
]);

export function canReportEvent(
  event: Pick<EventRead, "end_datetime" | "user_booking_status">,
  isHost: boolean,
  isModerating: boolean,
): boolean {
  if (isHost || isModerating) return false;
  if (!event.user_booking_status || !ELIGIBLE_BOOKING_STATUSES.has(event.user_booking_status)) {
    return false;
  }
  if (!event.end_datetime) return true;
  const endMs = new Date(event.end_datetime).getTime();
  return Number.isNaN(endMs) || Date.now() <= endMs + REPORT_WINDOW_MS;
}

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
