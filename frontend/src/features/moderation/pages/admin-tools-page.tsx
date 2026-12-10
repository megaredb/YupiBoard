import { useTranslation } from "react-i18next";
import { PageContainer } from "@/shared/layout/page-container";
import { PageHeader } from "@/shared/layout/page-header";
import { MaintenanceAdminSection } from "@/features/maintenance";
import { AuditLogsSection } from "@/features/moderation/components/audit-logs-section";

export function AdminToolsPage() {
  const { t } = useTranslation();

  return (
    <PageContainer className="space-y-6 pb-12">
      <PageHeader
        title={t("moderation.adminTools.title")}
        description={t("moderation.adminTools.description")}
      />
      <MaintenanceAdminSection />
      <AuditLogsSection />
    </PageContainer>
  );
}
