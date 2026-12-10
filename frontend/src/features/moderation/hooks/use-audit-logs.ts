import { useQuery } from "@tanstack/react-query";
import { getListAuditLogsApiV1ModerationAuditLogsGetQueryOptions } from "@/shared/api/generated/endpoints/moderation/moderation";

const AUDIT_LOGS_PAGE_SIZE = 20;

export function useAuditLogs(page: number) {
  return useQuery(
    getListAuditLogsApiV1ModerationAuditLogsGetQueryOptions({ page, limit: AUDIT_LOGS_PAGE_SIZE }),
  );
}
