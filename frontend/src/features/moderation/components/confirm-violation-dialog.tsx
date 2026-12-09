import { ShieldAlert, X } from "lucide-react";
import { useTranslation } from "react-i18next";
import { AlertDialog } from "@/shared/ui/alert-dialog";
import { Button } from "@/shared/ui/button";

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
  const nextStrike = Math.min(currentStrikes + 1, 3);
  const triggersBan = currentStrikes + 1 >= 3;

  return (
    <AlertDialog open onOpenChange={(open) => !open && onClose()}>
      <AlertDialog.Content className="max-w-lg gap-4">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-red-500/15 text-red-600 dark:bg-red-500/20 dark:text-red-400">
              <ShieldAlert aria-hidden className="size-5" />
            </span>
            <AlertDialog.Title>
              {t("moderation.reports.confirmDialog.title", { name: organizerName })}
            </AlertDialog.Title>
          </div>
          <button
            type="button"
            aria-label={t("common.close")}
            onClick={onClose}
            className="inline-flex size-8 cursor-pointer items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
          >
            <X aria-hidden className="size-4" />
          </button>
        </div>

        <div className="rounded-xl bg-muted/60 px-4 py-3 text-sm font-medium text-foreground">
          {triggersBan
            ? t("moderation.reports.confirmDialog.actionBan")
            : t("moderation.reports.confirmDialog.actionWarning", { strike: nextStrike })}
        </div>

        <AlertDialog.Description className="rounded-xl border border-red-200 bg-red-50/70 px-4 py-3 text-sm text-red-700 dark:border-red-900/50 dark:bg-red-950/30 dark:text-red-300">
          {triggersBan
            ? t("moderation.reports.confirmDialog.noteBan")
            : t("moderation.reports.confirmDialog.noteWarning")}
        </AlertDialog.Description>

        <div className="flex items-center justify-center gap-3 pt-2">
          <Button
            type="button"
            variant="outline"
            disabled={isPending}
            onClick={onClose}
            className="min-w-28 rounded-xl"
          >
            {t("common.cancel")}
          </Button>
          <Button
            type="button"
            disabled={isPending}
            onClick={onConfirm}
            className="min-w-36 rounded-xl bg-red-500 text-white hover:bg-red-600"
          >
            {t("moderation.reports.confirmDialog.confirm")}
          </Button>
        </div>
      </AlertDialog.Content>
    </AlertDialog>
  );
}
