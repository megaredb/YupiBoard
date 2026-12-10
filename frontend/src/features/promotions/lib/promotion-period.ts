import type { EventRead } from "@/shared/api/generated/model";

const DAY_MS = 86_400_000;
/** Matches the backend horizon: a promotion never reaches further than this from now. */
export const MAX_PROMOTION_DAYS = 16;

export const DEFAULT_PROMOTION_DAYS = 1;

/**
 * Days that can still be bought, mirroring the backend: a new purchase continues the running
 * promotion, never reaches past the 16-day horizon from now (whole days only) and ends at the
 * event start, where a started (shorter) last day still counts as one. Zero: cannot be extended.
 */
export function getMaxPromotionDays(
  event: Pick<EventRead, "start_datetime" | "promoted_until">,
  now: number = Date.now(),
): number {
  const currentEnd = event.promoted_until ? Date.parse(event.promoted_until) : 0;
  const from = Math.max(now, currentEnd);
  const horizonDays = Math.max(Math.floor((now + MAX_PROMOTION_DAYS * DAY_MS - from) / DAY_MS), 0);
  const until = Math.min(Date.parse(event.start_datetime), from + horizonDays * DAY_MS);
  return Math.max(Math.ceil((until - from) / DAY_MS), 0);
}
