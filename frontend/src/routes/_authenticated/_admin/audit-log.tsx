import { createFileRoute } from "@tanstack/react-router";
import { AuditLogPage } from "@/features/moderation/pages/audit-log-page";

export const Route = createFileRoute("/_authenticated/_admin/audit-log")({
  staticData: { titleKey: "moderation.auditLogs.title" },
  component: AuditLogPage,
});
