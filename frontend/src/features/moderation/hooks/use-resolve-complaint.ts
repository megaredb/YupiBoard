import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  getListComplaintsApiV1ModerationComplaintsGetQueryKey,
  useResolveComplaintApiV1ModerationComplaintsComplaintIdResolvePost,
} from "@/shared/api/generated/endpoints/moderation/moderation";
import { showToast } from "@/shared/lib/toast/toast-store";

type ResolveDecision = "Violation_Confirmed" | "Rejected";

interface ResolveComplaint {
  resolve: (complaintId: string, decision: ResolveDecision) => void;
  isPending: boolean;
}

export function useResolveComplaint(): ResolveComplaint {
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
    resolve: (complaintId, decision) =>
      mutation.mutate({ complaintId, data: { status: decision } }),
    isPending: mutation.isPending,
  };
}
