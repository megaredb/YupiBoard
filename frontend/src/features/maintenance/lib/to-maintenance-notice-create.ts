import type { MaintenanceNoticeCreate } from "@/shared/api/generated/model";
import type { MaintenanceNoticeFormValues } from "@/features/maintenance/schemas/maintenance-notice.schema";

/** datetime-local values are wall-clock times in the admin's own zone; the API wants UTC. */
export function toMaintenanceNoticeCreate(
  values: MaintenanceNoticeFormValues,
): MaintenanceNoticeCreate {
  return {
    title: values.title,
    message: values.message,
    starts_at: new Date(values.startsAt).toISOString(),
    ends_at: new Date(values.endsAt).toISOString(),
    is_active: true,
  };
}
