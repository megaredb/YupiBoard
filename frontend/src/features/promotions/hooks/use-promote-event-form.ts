import { useWatch, type UseFormReturn } from "react-hook-form";
import type { EventRead } from "@/shared/api/generated/model";
import { useAppForm } from "@/shared/hooks/use-app-form";
import {
  usePromotionQuote,
  type QuoteState,
} from "@/features/promotions/hooks/use-promotion-quote";
import { useStartPromotion } from "@/features/promotions/hooks/use-start-promotion";
import { CANNOT_EXTEND_KEYS } from "@/features/promotions/lib/cannot-extend-keys";
import {
  DEFAULT_PROMOTION_DAYS,
  getPromotionWindow,
  type PromotionLimit,
} from "@/features/promotions/lib/promotion-period";
import {
  createPromoteEventSchema,
  type PromoteEventFormValues,
} from "@/features/promotions/schemas/promote-event.schema";

interface PromoteEventForm {
  form: UseFormReturn<PromoteEventFormValues>;
  maxDays: number;
  /** The bound the next purchase stops at; with `maxDays` 0 it is why nothing can be added. */
  limit: PromotionLimit;
  quote: QuoteState;
  isPending: boolean;
  canPay: boolean;
  submit: () => void;
}

export function usePromoteEventForm(event: EventRead): PromoteEventForm {
  const { maxDays, limit } = getPromotionWindow(event);
  const schema = createPromoteEventSchema(maxDays);
  const form = useAppForm(schema, {
    defaultValues: { days: Math.min(DEFAULT_PROMOTION_DAYS, maxDays) },
  });
  const values = useWatch({ control: form.control });
  const parsed = schema.safeParse(values);
  const days = parsed.success ? parsed.data.days : null;
  const quote = usePromotionQuote(event.id, days, CANNOT_EXTEND_KEYS[limit]);
  const checkout = useStartPromotion(event.id);

  return {
    form,
    maxDays,
    limit,
    quote,
    isPending: checkout.isPending,
    canPay: quote.status === "success" && days !== null,
    submit: () => {
      if (days !== null) checkout.start(days);
    },
  };
}
