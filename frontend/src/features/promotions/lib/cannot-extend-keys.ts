import type { TranslationKey } from "@/shared/i18n/translation-key";
import type { PromotionLimit } from "@/features/promotions/lib/promotion-period";

/** Why no more days can be bought, by the bound the promotion already reaches. */
export const CANNOT_EXTEND_KEYS = {
  eventStart: "promotions.dialog.cannotExtendUntilStart",
  horizon: "promotions.dialog.cannotExtendHorizon",
} as const satisfies Record<PromotionLimit, TranslationKey>;
