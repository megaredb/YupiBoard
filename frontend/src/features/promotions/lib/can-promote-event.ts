import type { EventRead } from "@/shared/api/generated/model";

/** SRS 3.2.12: only a verified, published event that has not started can be promoted. */
export function canPromoteEvent(
  event: Pick<EventRead, "status" | "is_verified" | "start_datetime">,
  now: number = Date.now(),
): boolean {
  return (
    event.status === "Published" && event.is_verified && now < Date.parse(event.start_datetime)
  );
}
