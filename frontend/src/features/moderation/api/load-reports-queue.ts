import type { QueryClient } from "@tanstack/react-query";
import { loadQuery } from "@/shared/api/load-query";
import { reportsQueueQueryOptions } from "@/features/moderation/api/report-queries";
import type { ReportsSearch } from "@/features/moderation/schemas/reports-search.schema";

export async function loadReportsQueue(
  queryClient: QueryClient,
  search: ReportsSearch,
): Promise<void> {
  await loadQuery(queryClient, reportsQueueQueryOptions(search));
}
