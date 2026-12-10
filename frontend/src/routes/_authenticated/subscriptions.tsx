import { createFileRoute, stripSearchParams } from "@tanstack/react-router";
import { loadQuery } from "@/shared/api/load-query";
import { PAGE_SEARCH_DEFAULTS, pageSearchSchema } from "@/features/events";
import { mySubscriptionsQueryOptions } from "@/features/profile";
import { SubscriptionsPage } from "@/features/profile/pages/subscriptions-page";

export const Route = createFileRoute("/_authenticated/subscriptions")({
  validateSearch: pageSearchSchema,
  search: { middlewares: [stripSearchParams(PAGE_SEARCH_DEFAULTS)] },
  loaderDeps: ({ search }) => ({ page: search.page }),
  loader: ({ context, deps }) =>
    loadQuery(context.queryClient, mySubscriptionsQueryOptions(deps.page)),
  staticData: { titleKey: "profile.subscriptions.title" },
  component: SubscriptionsPage,
});
