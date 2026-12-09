import { getRouteApi, useNavigate } from "@tanstack/react-router";
import type { ReportsSearch } from "@/features/moderation/schemas/reports-search.schema";

const route = getRouteApi("/_authenticated/_admin/reports");

interface ReportsSearchState {
  search: ReportsSearch;
  /** A new tab or query starts again from the first page. */
  applySearch: (next: Partial<Omit<ReportsSearch, "page">>) => void;
  goToPage: (page: number) => void;
}

export function useReportsSearch(): ReportsSearchState {
  const search = route.useSearch();
  const navigate = useNavigate();

  return {
    search,
    applySearch: (next) =>
      void navigate({ to: "/reports", search: { ...search, ...next, page: 1 } }),
    goToPage: (page) => void navigate({ to: "/reports", search: { ...search, page } }),
  };
}
