import { getRouteApi, useNavigate } from "@tanstack/react-router";
import type { PromotionReturn } from "@/features/promotions";

const route = getRouteApi("/events/$eventId");

interface PromotionReturnState {
  returned: PromotionReturn | undefined;
  transactionId: string | undefined;
  dismiss: () => void;
}

/** The payment provider redirects back to the event page with the result in the URL. */
export function usePromotionReturn(): PromotionReturnState {
  const { promotion, transaction_id: transactionId } = route.useSearch();
  const navigate = useNavigate({ from: route.id });

  return {
    returned: promotion,
    transactionId,
    dismiss: () =>
      void navigate({
        search: (previous) => ({
          ...previous,
          promotion: undefined,
          transaction_id: undefined,
        }),
        replace: true,
      }),
  };
}
