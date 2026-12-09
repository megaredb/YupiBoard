import { z } from "zod";
import type { TranslationKey } from "@/shared/i18n/translation-key";
import { toPromotedUntil } from "@/features/promotions/lib/promotion-period";

const MESSAGES = {
  dateRequired: "validation.dateRequired",
  timeRequired: "validation.timeRequired",
  invalidDate: "promotions.dialog.invalidDate",
} as const satisfies Record<string, TranslationKey>;

/** The end of the promotion must lie between now and the start of the event. */
export function createPromoteEventSchema(eventStart: string) {
  return z
    .object({
      date: z.string().min(1, MESSAGES.dateRequired),
      time: z.string().min(1, MESSAGES.timeRequired),
    })
    .refine(
      (values) => {
        if (!values.date || !values.time) return true;
        const until = toPromotedUntil(values).getTime();
        return until > Date.now() && until <= Date.parse(eventStart);
      },
      { path: ["date"], message: MESSAGES.invalidDate },
    );
}

export type PromoteEventFormValues = z.input<ReturnType<typeof createPromoteEventSchema>>;
