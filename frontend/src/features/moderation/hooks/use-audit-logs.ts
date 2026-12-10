import { useQuery } from "@tanstack/react-query";
import { getListAuditLogsApiV1ModerationAuditLogsGetQueryOptions } from "@/shared/api/generated/endpoints/moderation/moderation";

export function useAuditLogs(page: number) {
  return useQuery(getListAuditLogsApiV1ModerationAuditLogsGetQueryOptions({ page, limit: 20 }));
}
