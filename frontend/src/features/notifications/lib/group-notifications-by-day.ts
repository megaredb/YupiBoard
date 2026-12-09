import type { NotificationRead } from "@/shared/api/generated/model";

export type NotificationDayLabel = { kind: "today" } | { kind: "date"; iso: string };

export interface NotificationDayGroup {
  key: string;
  label: NotificationDayLabel;
  items: NotificationRead[];
}

function toDayKey(iso: string): string {
  const date = new Date(iso);
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
}

/** Splits an already newest-first list into runs of one calendar day (device time zone). */
export function groupNotificationsByDay(
  items: NotificationRead[],
  now: number = Date.now(),
): NotificationDayGroup[] {
  const todayKey = toDayKey(new Date(now).toISOString());
  const groups: NotificationDayGroup[] = [];
  for (const item of items) {
    const key = toDayKey(item.created_at);
    const last = groups.at(-1);
    if (last?.key === key) {
      last.items.push(item);
    } else {
      const label: NotificationDayLabel =
        key === todayKey ? { kind: "today" } : { kind: "date", iso: item.created_at };
      groups.push({ key, label, items: [item] });
    }
  }
  return groups;
}
