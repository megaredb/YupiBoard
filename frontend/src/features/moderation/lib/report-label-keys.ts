import type { ComplaintStatus } from "@/shared/api/generated/model";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import type { ReportTab } from "@/features/moderation/schemas/reports-search.schema";

export const REPORT_TAB_LABEL_KEYS = {
  pending: "moderation.reports.tabs.pending",
  confirmed: "moderation.reports.tabs.violationConfirmed",
  rejected: "moderation.reports.tabs.rejected",
} as const satisfies Record<ReportTab, TranslationKey>;

export const REPORT_STATUS_LABEL_KEYS = {
  Pending: "moderation.reports.status.pending",
  Violation_Confirmed: "moderation.reports.status.violationConfirmed",
  Rejected: "moderation.reports.status.rejected",
} as const satisfies Record<ComplaintStatus, TranslationKey>;

export const REPORT_STATUS_BADGE_VARIANTS = {
  Pending: "warning",
  Violation_Confirmed: "success",
  Rejected: "muted",
} as const satisfies Record<ComplaintStatus, "warning" | "success" | "muted">;
