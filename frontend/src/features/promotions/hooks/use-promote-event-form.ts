import { useWatch, type UseFormReturn } from "react-hook-form";
import type { EventRead } from "@/shared/api/generated/model";
import { useAppForm } from "@/shared/hooks/use-app-form";
import {
  usePromotionQuote,
  type QuoteState,
} from "@/features/promotions/hooks/use-promotion-quote";
import { useStartPromotion } from "@/features/promotions/hooks/use-start-promotion";
import {
  getDefaultPromotionEnd,
  toPromotedUntil,
} from "@/features/promotions/lib/promotion-period";
import {
  createPromoteEventSchema,
  type PromoteEventFormValues,
} from "@/features/promotions/schemas/promote-event.schema";

interface PromoteEventForm {
  form: UseFormReturn<PromoteEventFormValues>;
  quote: QuoteState;
  isPending: boolean;
  canPay: boolean;
  submit: () => void;
}

export function usePromoteEventForm(event: EventRead): PromoteEventForm {
  const schema = createPromoteEventSchema(event.start_datetime);
  const form = useAppForm(schema, {
    defaultValues: getDefaultPromotionEnd(event.start_datetime),
  });
  const values = useWatch({ control: form.control });
  const parsed = schema.safeParse(values);
  const promotedUntil = parsed.success ? toPromotedUntil(parsed.data) : null;
  const quote = usePromotionQuote(event.id, promotedUntil);
  const checkout = useStartPromotion(event.id);

  return {
    form,
    quote,
    isPending: checkout.isPending,
    canPay: quote.status === "success" && promotedUntil !== null,
    submit: () => {
      if (promotedUntil) checkout.start(promotedUntil);
    },
  };
}
