import { useTranslation } from "react-i18next";
import { PageContainer } from "@/shared/layout/page-container";
import { PageHeader } from "@/shared/layout/page-header";
import { MaintenanceAdminSection } from "@/features/maintenance/components/maintenance-admin-section";

export function MaintenancePage() {
  const { t } = useTranslation();

  return (
    <PageContainer className="space-y-6 pb-12">
      <PageHeader
        title={t("moderation.maintenance.title")}
        description={t("moderation.maintenance.description")}
      />
      <MaintenanceAdminSection />
    </PageContainer>
  );
}
