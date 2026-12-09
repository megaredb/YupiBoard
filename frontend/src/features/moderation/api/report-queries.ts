import { getListComplaintsApiV1ModerationComplaintsGetQueryOptions } from "@/shared/api/generated/endpoints/moderation/moderation";
import type {
  ComplaintStatus,
  ListComplaintsApiV1ModerationComplaintsGetParams,
} from "@/shared/api/generated/model";
import type { ReportsSearch, ReportTab } from "@/features/moderation/schemas/reports-search.schema";

export const REPORTS_PAGE_SIZE = 20;

const STATUS_BY_TAB = {
  pending: "Pending",
  confirmed: "Violation_Confirmed",
  rejected: "Rejected",
} as const satisfies Record<ReportTab, ComplaintStatus>;

export function reportsQueueQueryOptions({ tab, q, page }: ReportsSearch) {
  const params: ListComplaintsApiV1ModerationComplaintsGetParams = {
    status: STATUS_BY_TAB[tab],
    q,
    page,
    limit: REPORTS_PAGE_SIZE,
  };
  return getListComplaintsApiV1ModerationComplaintsGetQueryOptions(params);
}

/** Only `total` is read from this one, for the "Pending (4)" label. */
export function reportsPendingCountQueryOptions() {
  return getListComplaintsApiV1ModerationComplaintsGetQueryOptions({
    status: STATUS_BY_TAB.pending,
    page: 1,
    limit: 1,
  });
}
