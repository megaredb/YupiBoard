import type { EventRead } from "@/shared/api/generated/model";

const DAY_MS = 86_400_000;
/** Matches the backend cap on a single purchase. */
const MAX_PURCHASABLE_DAYS = 365;

export const DEFAULT_PROMOTION_DAYS = 1;

/**
 * Days that can still be bought: a new purchase continues the running promotion and the
 * backend ends it at the event start, so a started (shorter) last day still counts as one.
 */
export function getMaxPromotionDays(
  event: Pick<EventRead, "start_datetime" | "promoted_until">,
  now: number = Date.now(),
): number {
  const currentEnd = event.promoted_until ? Date.parse(event.promoted_until) : 0;
  const from = Math.max(now, currentEnd);
  const days = Math.ceil((Date.parse(event.start_datetime) - from) / DAY_MS);
  return Math.min(Math.max(days, 0), MAX_PURCHASABLE_DAYS);
}
