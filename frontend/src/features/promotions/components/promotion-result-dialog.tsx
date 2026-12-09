import { CircleAlert, CircleCheck, LoaderCircle } from "lucide-react";
import { useTranslation } from "react-i18next";
import { formatLongDate, formatTime } from "@/shared/lib/format/format-date";
import { Button } from "@/shared/ui/button";
import { Dialog } from "@/shared/ui/dialog";
import {
  usePromotionOutcome,
  type PromotionOutcome,
  type PromotionReturn,
} from "@/features/promotions/hooks/use-promotion-outcome";
import { PROMOTION_OUTCOME_KEYS } from "@/features/promotions/lib/promotion-outcome-keys";

interface PromotionResultDialogProps {
  returned: PromotionReturn;
  transactionId: string | undefined;
  onClose: () => void;
}

const OUTCOME_ICONS = {
  promoted: CircleCheck,
  confirming: LoaderCircle,
  abandoned: CircleAlert,
  failed: CircleAlert,
  refunded: CircleAlert,
  unknown: CircleAlert,
} as const satisfies Record<PromotionOutcome["status"], unknown>;

export function PromotionResultDialog({
  returned,
  transactionId,
  onClose,
}: PromotionResultDialogProps) {
  const { t } = useTranslation();
  const outcome = usePromotionOutcome(returned, transactionId);
  const handleOpenChange = (isOpen: boolean) => {
    if (!isOpen) onClose();
  };

  const Icon = OUTCOME_ICONS[outcome.status];
  const copy =
    outcome.status === "promoted"
      ? {
          title: t("promotions.result.promoted.title"),
          description: t("promotions.result.promoted.description", {
            date: `${formatLongDate(outcome.until)}, ${formatTime(outcome.until)}`,
          }),
        }
      : {
          title: t(PROMOTION_OUTCOME_KEYS[outcome.status].title),
          description: t(PROMOTION_OUTCOME_KEYS[outcome.status].description),
        };

  return (
    <Dialog open onOpenChange={handleOpenChange}>
      <Dialog.Content closeLabel={t("common.close")} className="text-center">
        <div className="mx-auto flex size-14 items-center justify-center rounded-full bg-muted text-primary">
          <Icon
            aria-hidden
            className={outcome.status === "confirming" ? "size-7 animate-spin" : "size-7"}
          />
        </div>
        <Dialog.Header className="text-center">
          <Dialog.Title>{copy.title}</Dialog.Title>
          <Dialog.Description>{copy.description}</Dialog.Description>
        </Dialog.Header>
        <Button size="xl" onClick={onClose}>
          {t("common.close")}
        </Button>
      </Dialog.Content>
    </Dialog>
  );
}
