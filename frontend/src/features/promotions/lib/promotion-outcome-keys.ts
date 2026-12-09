import type { TranslationKey } from "@/shared/i18n/translation-key";
import type { PromotionOutcome } from "@/features/promotions/hooks/use-promotion-outcome";

export const PROMOTION_OUTCOME_KEYS = {
  abandoned: {
    title: "promotions.result.abandoned.title",
    description: "promotions.result.abandoned.description",
  },
  confirming: {
    title: "promotions.result.confirming.title",
    description: "promotions.result.confirming.description",
  },
  unknown: {
    title: "promotions.result.unknown.title",
    description: "promotions.result.unknown.description",
  },
  failed: {
    title: "promotions.result.failed.title",
    description: "promotions.result.failed.description",
  },
  refunded: {
    title: "promotions.result.refunded.title",
    description: "promotions.result.refunded.description",
  },
} as const satisfies Record<
  Exclude<PromotionOutcome["status"], "promoted">,
  { title: TranslationKey; description: TranslationKey }
>;
