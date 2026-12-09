import type { EventRead } from "@/shared/api/generated/model";

const SHAREABLE_STATUSES: readonly EventRead["status"][] = ["Published", "Ongoing", "Completed"];

/** Mirrors the backend's preview page: unpublished or cancelled events have no public link (SRS 3.2.13). */
export function isEventShareable({ status }: Pick<EventRead, "status">): boolean {
  return SHAREABLE_STATUSES.includes(status);
}
