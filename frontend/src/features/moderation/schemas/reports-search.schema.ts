import { z } from "zod";
import { pageSearchSchema } from "@/features/events";
import { MODERATION_QUERY_MAX_LENGTH } from "@/features/moderation/schemas/moderation-search.schema";

export const REPORT_TABS = ["pending", "confirmed", "rejected"] as const;

export type ReportTab = (typeof REPORT_TABS)[number];

const DEFAULT_TAB: ReportTab = "pending";

export const reportsSearchSchema = pageSearchSchema.extend({
  tab: z.enum(REPORT_TABS).default(DEFAULT_TAB).catch(DEFAULT_TAB),
  q: z
    .preprocess(
      (value) => (typeof value === "number" ? String(value) : value),
      z.string().trim().min(1).max(MODERATION_QUERY_MAX_LENGTH),
    )
    .optional()
    .catch(undefined),
});

export type ReportsSearch = z.infer<typeof reportsSearchSchema>;

export const REPORTS_SEARCH_DEFAULTS = {
  page: 1,
  tab: DEFAULT_TAB,
} as const;
