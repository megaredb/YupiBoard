import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import {
  getListActiveMaintenanceNoticesApiV1MaintenanceGetQueryKey,
  getListActiveMaintenanceNoticesApiV1MaintenanceGetQueryOptions,
  getListAllMaintenanceNoticesApiV1MaintenanceAllGetQueryKey,
  getListAllMaintenanceNoticesApiV1MaintenanceAllGetQueryOptions,
  useCreateMaintenanceNoticeApiV1MaintenancePost,
  useDeleteMaintenanceNoticeApiV1MaintenanceNoticeIdDelete,
  useUpdateMaintenanceNoticeApiV1MaintenanceNoticeIdPatch,
} from "@/shared/api/generated/endpoints/maintenance/maintenance";
import type { MaintenanceNoticeRead } from "@/shared/api/generated/model";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import { showToast } from "@/shared/lib/toast/toast-store";
import { toMaintenanceNoticeCreate } from "@/features/maintenance/lib/to-maintenance-notice-create";
import type { MaintenanceNoticeFormValues } from "@/features/maintenance/schemas/maintenance-notice.schema";

const ACTIVE_STALE_TIME_MS = 60_000;

export function useActiveMaintenanceNotices(): readonly MaintenanceNoticeRead[] {
  const query = useQuery({
    ...getListActiveMaintenanceNoticesApiV1MaintenanceGetQueryOptions(),
    staleTime: ACTIVE_STALE_TIME_MS,
  });
  return query.data ?? [];
}

/** Shared mutation callbacks: refresh both notice lists, then confirm or report. */
function useNoticeMutationCallbacks(successKey: TranslationKey, failedKey: TranslationKey) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  return {
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: getListActiveMaintenanceNoticesApiV1MaintenanceGetQueryKey(),
      });
      await queryClient.invalidateQueries({
        queryKey: getListAllMaintenanceNoticesApiV1MaintenanceAllGetQueryKey(),
      });
      showToast(t(successKey));
    },
    onError: (error: unknown) => showToast(t(getApiErrorKey(error, failedKey)), { tone: "error" }),
  };
}

export function useAdminMaintenanceNotices() {
  const listQuery = useQuery(getListAllMaintenanceNoticesApiV1MaintenanceAllGetQueryOptions());
  const createMutation = useCreateMaintenanceNoticeApiV1MaintenancePost({
    mutation: useNoticeMutationCallbacks(
      "moderation.maintenance.created",
      "moderation.maintenance.createFailed",
    ),
  });
  const updateMutation = useUpdateMaintenanceNoticeApiV1MaintenanceNoticeIdPatch({
    mutation: useNoticeMutationCallbacks(
      "moderation.maintenance.updated",
      "moderation.maintenance.updateFailed",
    ),
  });
  const deleteMutation = useDeleteMaintenanceNoticeApiV1MaintenanceNoticeIdDelete({
    mutation: useNoticeMutationCallbacks(
      "moderation.maintenance.deleted",
      "moderation.maintenance.deleteFailed",
    ),
  });

  return {
    notices: listQuery.data ?? [],
    isLoading: listQuery.isPending,
    isError: listQuery.isError,
    retry: () => void listQuery.refetch(),
    createNotice: async (values: MaintenanceNoticeFormValues): Promise<boolean> => {
      try {
        await createMutation.mutateAsync({ data: toMaintenanceNoticeCreate(values) });
        return true;
      } catch {
        // onError already showed the toast; the form keeps its values for another try.
        return false;
      }
    },
    isCreating: createMutation.isPending,
    toggleNotice: (noticeId: string, isActive: boolean) =>
      updateMutation.mutate({ noticeId, data: { is_active: isActive } }),
    deleteNotice: (noticeId: string) => deleteMutation.mutate({ noticeId }),
    isMutating: updateMutation.isPending || deleteMutation.isPending,
  };
}
