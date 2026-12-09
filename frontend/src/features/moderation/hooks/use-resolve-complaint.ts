import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  getListComplaintsApiV1ModerationComplaintsGetQueryKey,
  useResolveComplaintApiV1ModerationComplaintsComplaintIdResolvePost,
} from "@/shared/api/generated/endpoints/moderation/moderation";
import { showToast } from "@/shared/lib/toast/toast-store";

type ResolveDecision = "Violation_Confirmed" | "Rejected";

export function useResolveComplaint() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const mutation = useResolveComplaintApiV1ModerationComplaintsComplaintIdResolvePost({
    mutation: {
      onSuccess: (result, variables) => {
        void queryClient.invalidateQueries({
          queryKey: getListComplaintsApiV1ModerationComplaintsGetQueryKey(),
        });
        if (variables.data.status === "Rejected") {
          showToast(t("moderation.reports.rejectedToast"));
          return;
        }
        showToast(
          result.ban
            ? t("moderation.reports.violationAndBanToast")
            : t("moderation.reports.violationConfirmedToast"),
        );
      },
      onError: () => {
        showToast(t("moderation.reports.resolveFailed"), { tone: "error" });
      },
    },
  });

  return {
    resolve: (complaintId: string, status: ResolveDecision) =>
      mutation.mutate({ complaintId, data: { status } }),
    isPending: mutation.isPending,
  };
}
