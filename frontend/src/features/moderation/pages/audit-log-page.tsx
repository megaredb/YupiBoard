import { useTranslation } from "react-i18next";
import { PageContainer } from "@/shared/layout/page-container";
import { PageHeader } from "@/shared/layout/page-header";
import { AuditLogsSection } from "@/features/moderation/components/audit-logs-section";

export function AuditLogPage() {
  const { t } = useTranslation();

  return (
    <PageContainer className="space-y-6 pb-12">
      <PageHeader
        title={t("moderation.auditLogs.title")}
        description={t("moderation.auditLogs.description")}
      />
      <AuditLogsSection />
    </PageContainer>
  );
}
