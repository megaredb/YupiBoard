import { createFileRoute, stripSearchParams } from "@tanstack/react-router";
import {
  loadReportsQueue,
  REPORTS_SEARCH_DEFAULTS,
  ReportsQueuePage,
  reportsSearchSchema,
} from "@/features/moderation";

export const Route = createFileRoute("/_authenticated/_admin/reports")({
  validateSearch: reportsSearchSchema,
  search: { middlewares: [stripSearchParams(REPORTS_SEARCH_DEFAULTS)] },
  loaderDeps: ({ search }) => search,
  loader: ({ context, deps }) => loadReportsQueue(context.queryClient, deps),
  staticData: { titleKey: "moderation.reports.pageTitle" },
  component: ReportsQueuePage,
});
