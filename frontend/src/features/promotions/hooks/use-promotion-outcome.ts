import { useQuery } from "@tanstack/react-query";
import type { PromotionTransactionRead } from "@/shared/api/generated/model";
import { promotionTransactionQueryOptions } from "@/features/promotions/api/promotion-queries";

export type PromotionOutcome =
  | { status: "abandoned" }
  | { status: "confirming" }
  | { status: "unknown" }
  | { status: "promoted"; until: string }
  | { status: "failed" }
  | { status: "refunded" };

export type PromotionReturn = "success" | "cancelled";

function fromTransaction(transaction: PromotionTransactionRead): PromotionOutcome {
  switch (transaction.status) {
    case "Success":
      return { status: "promoted", until: transaction.promoted_until };
    case "Failed":
      return { status: "failed" };
    case "Refunded":
      return { status: "refunded" };
    case "Pending":
      return { status: "confirming" };
  }
}

/** What the organizer sees after coming back from the payment page. */
export function usePromotionOutcome(
  returned: PromotionReturn,
  transactionId: string | undefined,
): PromotionOutcome {
  const query = useQuery({
    ...promotionTransactionQueryOptions(transactionId ?? ""),
    enabled: returned === "success" && Boolean(transactionId),
  });

  if (returned === "cancelled") return { status: "abandoned" };
  // A failed refetch keeps the last answer: a known result must not turn into "unknown".
  if (query.data) return fromTransaction(query.data);
  if (!transactionId || query.isError) return { status: "unknown" };
  return { status: "confirming" };
}
