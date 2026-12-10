import { getRouteApi, Link } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { StatusCard } from "@/shared/components/status-card";
import { BrandLogo } from "@/shared/layout/brand-logo";
import { buttonVariants } from "@/shared/ui/button-variants";

const route = getRouteApi("/confirm-email-change");

export function ConfirmEmailChangePage() {
  const { t } = useTranslation();
  const result = route.useLoaderData();

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-md flex-col items-center justify-center gap-6 p-4">
      <BrandLogo size="md" />
      {result.status === "confirmed" ? (
        <StatusCard
          tone="success"
          title={t("auth.confirmEmailChange.successTitle")}
          description={t("auth.confirmEmailChange.successMessage", { email: result.email })}
        >
          <Link to="/login" className={buttonVariants({ size: "xl", className: "w-full" })}>
            {t("auth.confirmEmailChange.toLogin")}
          </Link>
        </StatusCard>
      ) : (
        <StatusCard
          tone="error"
          title={t("auth.confirmEmailChange.errorTitle")}
          description={t(
            result.status === "missing-token"
              ? "auth.confirmEmailChange.missingToken"
              : result.errorKey,
          )}
        >
          <Link to="/login" className={buttonVariants({ size: "xl", className: "w-full" })}>
            {t("auth.confirmEmailChange.toLogin")}
          </Link>
        </StatusCard>
      )}
    </div>
  );
}
