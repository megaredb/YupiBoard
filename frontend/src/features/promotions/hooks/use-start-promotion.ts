import { useTranslation } from "react-i18next";
import { useStartPromotionCheckoutApiV1PromotionsEventsEventIdPost } from "@/shared/api/generated/endpoints/promotions/promotions";
import { getApiErrorKey } from "@/shared/i18n/get-api-error-key";
import { showToast } from "@/shared/lib/toast/toast-store";
import { goToExternalPage } from "@/shared/platform/external-link";

interface StartPromotion {
  isPending: boolean;
  start: (promotedUntil: Date) => void;
}

/** Creates the payment and sends the organizer to the provider's secure checkout page. */
export function useStartPromotion(eventId: string): StartPromotion {
  const { t } = useTranslation();
  const mutation = useStartPromotionCheckoutApiV1PromotionsEventsEventIdPost({
    mutation: {
      onSuccess: ({ checkout_url: checkoutUrl }) => {
        if (checkoutUrl) goToExternalPage(checkoutUrl);
        else showToast(t("promotions.dialog.checkoutFailed"), { tone: "error" });
      },
      onError: (error) =>
        showToast(t(getApiErrorKey(error, "promotions.dialog.checkoutFailed")), { tone: "error" }),
    },
  });

  return {
    isPending: mutation.isPending,
    start: (promotedUntil) =>
      mutation.mutate({ eventId, data: { promoted_until: promotedUntil.toISOString() } }),
  };
}
