import { createFileRoute } from "@tanstack/react-router";
import { AdminToolsPage } from "@/features/moderation/pages/admin-tools-page";

export const Route = createFileRoute("/_authenticated/_admin/admin-tools")({
  staticData: { titleKey: "moderation.adminTools.pageTitle" },
  component: AdminToolsPage,
});
