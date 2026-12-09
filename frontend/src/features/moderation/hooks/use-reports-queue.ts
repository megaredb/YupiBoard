import { useMemo } from "react";
import { useListComplaintsApiV1ModerationComplaintsGet } from "@/shared/api/generated/endpoints/moderation/moderation";
import { useListUsersApiV1UsersGet } from "@/shared/api/generated/endpoints/users/users";
import type { ComplaintRead, ComplaintStatus, UserRead } from "@/shared/api/generated/model";
import { getDisplayName } from "@/features/users";

const NINETY_DAYS_MS = 90 * 24 * 60 * 60 * 1000;
const REPORTS_PAGE_SIZE = 20;

function countRecentStrikes(confirmed: readonly ComplaintRead[]): Map<string, number> {
  const cutoff = Date.now() - NINETY_DAYS_MS;
  const counts = new Map<string, number>();
  for (const item of confirmed) {
    if (item.ban_id) continue;
    const timestamp = new Date(item.resolved_at ?? item.created_at).getTime();
    if (Number.isNaN(timestamp) || timestamp < cutoff) continue;
    counts.set(item.target_user_id, (counts.get(item.target_user_id) ?? 0) + 1);
  }
  return counts;
}

function buildUsersMap(users: readonly UserRead[] | undefined): Map<string, UserRead> {
  const map = new Map<string, UserRead>();
  for (const user of users ?? []) {
    map.set(user.id, user);
  }
  return map;
}

export function useReportsQueue(status: ComplaintStatus, page: number, search: string) {
  const listQuery = useListComplaintsApiV1ModerationComplaintsGet({
    status,
    page,
    limit: REPORTS_PAGE_SIZE,
  });
  const pendingCountQuery = useListComplaintsApiV1ModerationComplaintsGet({
    status: "Pending",
    page: 1,
    limit: 1,
  });
  const confirmedQuery = useListComplaintsApiV1ModerationComplaintsGet({
    status: "Violation_Confirmed",
    page: 1,
    limit: 100,
  });
  const usersQuery = useListUsersApiV1UsersGet({ limit: 100 });

  const usersById = useMemo(() => buildUsersMap(usersQuery.data), [usersQuery.data]);
  const strikesByUser = useMemo(
    () => countRecentStrikes(confirmedQuery.data?.items ?? []),
    [confirmedQuery.data?.items],
  );

  const items = useMemo(() => {
    const raw = listQuery.data?.items ?? [];
    const term = search.trim().toLowerCase();
    if (!term) return raw;
    return raw.filter((complaint) => {
      const reporter = usersById.get(complaint.author_id);
      const organizer = usersById.get(complaint.target_user_id);
      const reporterName = reporter ? getDisplayName(reporter).toLowerCase() : "";
      const organizerName = organizer ? getDisplayName(organizer).toLowerCase() : "";
      return (
        reporterName.includes(term) ||
        organizerName.includes(term) ||
        complaint.reason.toLowerCase().includes(term)
      );
    });
  }, [listQuery.data?.items, search, usersById]);

  const total = listQuery.data?.total ?? 0;
  return {
    items,
    total,
    totalPages: Math.max(1, Math.ceil(total / REPORTS_PAGE_SIZE)),
    pendingTotal: pendingCountQuery.data?.total ?? 0,
    usersById,
    strikesByUser,
    isLoading: listQuery.isLoading,
    isError: listQuery.isError,
  };
}
