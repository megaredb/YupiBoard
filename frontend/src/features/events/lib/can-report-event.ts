import type { EventRead } from "@/shared/api/generated/model";

const REPORT_WINDOW_MS = 14 * 24 * 60 * 60 * 1000;

const REPORTABLE_STATUSES: readonly EventRead["status"][] = ["Published", "Ongoing", "Completed"];

/**
 * Mirrors the backend rule (SRS complaints): a participant whose booking was not rejected may
 * report the organizer from the moment the event ends until 14 days later.
 */
export function canReportEvent(
  event: Pick<EventRead, "status" | "end_datetime" | "user_booking_status">,
  isHost: boolean,
  isModerating: boolean,
  now: number = Date.now(),
): boolean {
  if (isHost || isModerating || !REPORTABLE_STATUSES.includes(event.status)) return false;
  if (!event.user_booking_status || event.user_booking_status === "Rejected") return false;
  const endMs = Date.parse(event.end_datetime);
  return now >= endMs && now <= endMs + REPORT_WINDOW_MS;
}
