import { useState } from "react";
import { useTranslation } from "react-i18next";
import { CheckboxField } from "@/shared/components/checkbox-field";
import { TermsConsentLabel } from "@/shared/components/terms-consent-label";
import { Button } from "@/shared/ui/button";
import { Dialog } from "@/shared/ui/dialog";
import { useLogout } from "@/features/auth/hooks/use-logout";
import { useTermsGate } from "@/features/auth/hooks/use-terms-gate";

/** Blocking modal requiring acceptance of an updated Terms version (SRS 3.2.1 / 3.9.1 / BR-23). */
export function TermsReacceptModal() {
  const { t } = useTranslation();
  const { needsAcceptance, currentVersion, acceptTerms, isPending } = useTermsGate();
  const { logout, isPending: isLoggingOut } = useLogout();
  const [isChecked, setChecked] = useState(false);

  if (!needsAcceptance || !currentVersion) return null;

  const handleOpenChange = () => {
    // Non-dismissible until the user accepts or logs out (SRS BR-23).
  };

  return (
    <Dialog open onOpenChange={handleOpenChange}>
      <Dialog.Content closeLabel={t("common.close")}>
        <Dialog.Header>
          <Dialog.Title>{t("auth.termsGate.title")}</Dialog.Title>
          <Dialog.Description>
            {t("auth.termsGate.description", { version: currentVersion })}
          </Dialog.Description>
        </Dialog.Header>
        <CheckboxField
          label={<TermsConsentLabel />}
          isChecked={isChecked}
          onCheckedChange={setChecked}
          isRequired
          isDisabled={isPending || isLoggingOut}
        />
        <Dialog.Footer className="pt-2">
          <Button
            type="button"
            variant="outline"
            onClick={logout}
            isLoading={isLoggingOut}
            disabled={isPending}
          >
            {t("auth.termsGate.logout")}
          </Button>
          <Button
            type="button"
            onClick={acceptTerms}
            disabled={!isChecked || isLoggingOut}
            isLoading={isPending}
          >
            {t("auth.termsGate.accept")}
          </Button>
        </Dialog.Footer>
      </Dialog.Content>
    </Dialog>
  );
}
