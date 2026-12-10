import { useWatch, type UseFormReturn } from "react-hook-form";
import type { EventRead } from "@/shared/api/generated/model";
import { useAppForm } from "@/shared/hooks/use-app-form";
import {
  usePromotionQuote,
  type QuoteState,
} from "@/features/promotions/hooks/use-promotion-quote";
import { useStartPromotion } from "@/features/promotions/hooks/use-start-promotion";
import {
  DEFAULT_PROMOTION_DAYS,
  getMaxPromotionDays,
} from "@/features/promotions/lib/promotion-period";
import {
  createPromoteEventSchema,
  type PromoteEventFormValues,
} from "@/features/promotions/schemas/promote-event.schema";

interface PromoteEventForm {
  form: UseFormReturn<PromoteEventFormValues>;
  maxDays: number;
  quote: QuoteState;
  isPending: boolean;
  canPay: boolean;
  submit: () => void;
}

export function usePromoteEventForm(event: EventRead): PromoteEventForm {
  const maxDays = getMaxPromotionDays(event);
  const schema = createPromoteEventSchema(maxDays);
  const form = useAppForm(schema, {
    defaultValues: { days: Math.min(DEFAULT_PROMOTION_DAYS, maxDays) },
  });
  const values = useWatch({ control: form.control });
  const parsed = schema.safeParse(values);
  const days = parsed.success ? parsed.data.days : null;
  const quote = usePromotionQuote(event.id, days);
  const checkout = useStartPromotion(event.id);

  return {
    form,
    maxDays,
    quote,
    isPending: checkout.isPending,
    canPay: quote.status === "success" && days !== null,
    submit: () => {
      if (days !== null) checkout.start(days);
    },
  };
}
