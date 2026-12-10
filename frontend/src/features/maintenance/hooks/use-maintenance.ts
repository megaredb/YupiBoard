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
import type { MaintenanceNoticeCreate, MaintenanceNoticeRead } from "@/shared/api/generated/model";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import { showToast } from "@/shared/lib/toast/toast-store";

const ACTIVE_STALE_TIME_MS = 60_000;

export function useActiveMaintenanceNotices(): readonly MaintenanceNoticeRead[] {
  const query = useQuery({
    ...getListActiveMaintenanceNoticesApiV1MaintenanceGetQueryOptions(),
    staleTime: ACTIVE_STALE_TIME_MS,
  });
  return query.data ?? [];
}

export function useAdminMaintenanceNotices() {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const invalidate = async () => {
    await queryClient.invalidateQueries({
      queryKey: getListActiveMaintenanceNoticesApiV1MaintenanceGetQueryKey(),
    });
    await queryClient.invalidateQueries({
      queryKey: getListAllMaintenanceNoticesApiV1MaintenanceAllGetQueryKey(),
    });
  };

  const listQuery = useQuery(getListAllMaintenanceNoticesApiV1MaintenanceAllGetQueryOptions());

  const createMutation = useCreateMaintenanceNoticeApiV1MaintenancePost({
    mutation: {
      onSuccess: async () => {
        await invalidate();
        showToast(t("moderation.maintenance.created"));
      },
      onError: (error) =>
        showToast(t(getApiErrorKey(error, "moderation.maintenance.createFailed")), {
          tone: "error",
        }),
    },
  });

  const updateMutation = useUpdateMaintenanceNoticeApiV1MaintenanceNoticeIdPatch({
    mutation: {
      onSuccess: async () => {
        await invalidate();
        showToast(t("moderation.maintenance.updated"));
      },
      onError: (error) =>
        showToast(t(getApiErrorKey(error, "moderation.maintenance.updateFailed")), {
          tone: "error",
        }),
    },
  });

  const deleteMutation = useDeleteMaintenanceNoticeApiV1MaintenanceNoticeIdDelete({
    mutation: {
      onSuccess: async () => {
        await invalidate();
        showToast(t("moderation.maintenance.deleted"));
      },
      onError: (error) =>
        showToast(t(getApiErrorKey(error, "moderation.maintenance.deleteFailed")), {
          tone: "error",
        }),
    },
  });

  return {
    notices: listQuery.data ?? [],
    isLoading: listQuery.isPending,
    createNotice: (data: MaintenanceNoticeCreate) => createMutation.mutate({ data }),
    isCreating: createMutation.isPending,
    toggleNotice: (noticeId: string, isActive: boolean) =>
      updateMutation.mutate({ noticeId, data: { is_active: isActive } }),
    deleteNotice: (noticeId: string) => deleteMutation.mutate({ noticeId }),
    isMutating: updateMutation.isPending || deleteMutation.isPending,
  };
}
