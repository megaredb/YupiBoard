import { getRouteApi, useNavigate } from "@tanstack/react-router";
import type { NotificationsSearch } from "@/features/notifications/schemas/notifications-search.schema";

const route = getRouteApi("/_authenticated/notifications");

interface NotificationsSearchState {
  search: NotificationsSearch;
  /** A new tab or filter starts again from the first page. */
  applySearch: (next: Partial<Omit<NotificationsSearch, "page">>) => void;
  goToPage: (page: number) => void;
}

export function useNotificationsSearch(): NotificationsSearchState {
  const search = route.useSearch();
  const navigate = useNavigate();

  return {
    search,
    applySearch: (next) =>
      void navigate({ to: "/notifications", search: { ...search, ...next, page: 1 } }),
    goToPage: (page) => void navigate({ to: "/notifications", search: { ...search, page } }),
  };
}
