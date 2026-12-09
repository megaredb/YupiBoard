import { createFileRoute } from "@tanstack/react-router";
import { ReportsQueuePage } from "@/features/moderation";

export const Route = createFileRoute("/_authenticated/_admin/reports")({
  staticData: { titleKey: "moderation.reports.pageTitle" },
  component: ReportsQueuePage,
});
