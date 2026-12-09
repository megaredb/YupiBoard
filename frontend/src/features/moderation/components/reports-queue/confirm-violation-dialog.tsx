import { ShieldAlert, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { AlertDialog } from "@/shared/ui/alert-dialog";
import { Button } from "@/shared/ui/button";

/** Confirmed violations within 90 days that trigger the backend's automatic 30-day ban. */
const AUTO_BAN_STRIKES = 3;

interface ConfirmViolationDialogProps {
  organizerName: string;
  currentStrikes: number;
  isPending: boolean;
  onConfirm: () => void;
  onClose: () => void;
}

export function ConfirmViolationDialog({
  organizerName,
  currentStrikes,
  isPending,
  onConfirm,
  onClose,
}: ConfirmViolationDialogProps) {
  const { t } = useTranslation();
  const nextStrike = Math.min(currentStrikes + 1, AUTO_BAN_STRIKES);
  const triggersBan = currentStrikes + 1 >= AUTO_BAN_STRIKES;
  const handleOpenChange = (isOpen: boolean) => {
    if (!isOpen) onClose();
  };

  return (
    <AlertDialog open onOpenChange={handleOpenChange}>
      <AlertDialog.Content className="max-w-lg gap-4">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-destructive/10 text-destructive dark:bg-destructive/20">
              <ShieldAlert aria-hidden className="size-5" />
            </span>
            <AlertDialog.Title>
              {t("moderation.reports.confirmDialog.title", { name: organizerName })}
            </AlertDialog.Title>
          </div>
          <Button
            variant="ghost"
            size="icon"
            aria-label={t("common.close")}
            onClick={onClose}
            className="text-muted-foreground"
          >
            <X aria-hidden />
          </Button>
        </div>

        <div className="rounded-xl bg-muted/60 px-4 py-3 text-sm font-medium text-foreground">
          {triggersBan
            ? t("moderation.reports.confirmDialog.actionBan")
            : t("moderation.reports.confirmDialog.actionWarning", { strike: nextStrike })}
        </div>

        <AlertDialog.Description className="rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
          {triggersBan
            ? t("moderation.reports.confirmDialog.noteBan")
            : t("moderation.reports.confirmDialog.noteWarning")}
        </AlertDialog.Description>

        <div className="flex items-center justify-center gap-3 pt-2">
          <Button variant="outline" disabled={isPending} onClick={onClose} className="min-w-28">
            {t("common.cancel")}
          </Button>
          <Button
            variant="destructive"
            disabled={isPending}
            onClick={onConfirm}
            className="min-w-36"
          >
            {t("moderation.reports.confirmDialog.confirm")}
          </Button>
        </div>
      </AlertDialog.Content>
    </AlertDialog>
  );
}
