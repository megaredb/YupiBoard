import { usePromotionReturn } from "@/features/events/hooks/use-promotion-return";
import { PromotionResultDialog } from "@/features/promotions";

/** Shows the outcome of a promotion payment when the provider sends the organizer back here. */
export function PromotionReturnDialog() {
  const { returned, transactionId, dismiss } = usePromotionReturn();
  if (!returned) return null;

  return (
    <PromotionResultDialog returned={returned} transactionId={transactionId} onClose={dismiss} />
  );
}
