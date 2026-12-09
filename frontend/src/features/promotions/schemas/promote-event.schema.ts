import { z } from "zod";
import type { TranslationKey } from "@/shared/i18n/translation-key";

const INVALID_DAYS: TranslationKey = "promotions.dialog.invalidDays";

/** Whole days from today; the upper bound keeps the promotion within the event start. */
export function createPromoteEventSchema(maxDays: number) {
  return z.object({
    days: z.number().int().min(1, INVALID_DAYS).max(maxDays, INVALID_DAYS),
  });
}

export type PromoteEventFormValues = z.input<ReturnType<typeof createPromoteEventSchema>>;
