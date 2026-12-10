import { MailWarning } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/shared/ui/button";
import { useCurrentUser } from "@/features/auth/hooks/use-current-user";
import { useResendVerification } from "@/features/auth/hooks/use-resend-verification";

/** Shown to signed-in users whose email is not yet verified, offering a one-click resend. */
export function EmailVerificationBanner() {
  const { t } = useTranslation();
  const user = useCurrentUser();
  const { resend, isPending } = useResendVerification();

  if (!user || user.is_verified) return null;

  return (
    <div className="border-b border-warning/30 bg-warning/10 px-4 py-2.5 text-sm text-foreground">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-2">
          <MailWarning className="size-4 shrink-0 text-warning" aria-hidden />
          <span>{t("auth.verifyEmail.bannerText")}</span>
        </span>
        <Button type="button" variant="outline" size="sm" isLoading={isPending} onClick={resend}>
          {t("auth.verifyEmail.resendAction")}
        </Button>
      </div>
    </div>
  );
}
